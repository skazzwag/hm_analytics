"""
dlt source for concise violence/gore summaries via the Mistral Conversations API.

For each attempted movie in ID-ordered rotating batches, starts a Mistral
conversation with the server-side ``web_search`` tool enabled and asks for a
concise violence and gore summary based on web research. The final assistant
message is stored together with tool-reference citations as provenance. Severity and
frequency classification is deliberately left to downstream warehouse
modeling; the prompt requests only descriptive summary text.

``web_search`` is only available on the Conversations/Agents API
(``/v1/conversations``), not in chat completions. ``scraped_at`` marks the
snapshot.

Rotation
--------
Each run attempts **at most** ``BATCH_SIZE`` (100) catalogue records — one
Mistral conversation per attempted record — selecting records after the
last attempted id from persistent dlt resource state. The first run starts
at the lowest id; consecutive runs process subsequent batches and the final
batch may contain fewer than 100 records. Caught ``requests.RequestException``
failures are logged and still count as attempts, so persistent API failures
cannot stall the rotation; unexpected exceptions during resource iteration
propagate before ``advance_rotation`` is called. Once every catalogue record has been
attempted the rotation is complete: later runs yield no rows and make no
Mistral requests until the rotation state is explicitly reset (there is no
automatic wrap-around). See ``ingestion/README.md`` for the operator reset
procedure and the catalogue-change and replace-disposition interactions.

Secrets
-------
Resolved from environment variables (loaded via ``.env``):

    SOURCES__MISTRAL__API_KEY
"""

# dlt config section: resolves [sources.mistral] config and
# SOURCES__MISTRAL__* env keys independently of the source rename.
__source_name__ = "mistral"

import logging
import time
from datetime import datetime, timezone
from typing import Iterator, TypedDict

import dlt
import requests

from ingestion.sources.api.omdb.main import (
    MovieCatalogueRecord,
    read_movie_catalogue,
)

REQUEST_DELAY = 0.5  # Delay between API requests to avoid rate limiting
DEFAULT_MODEL = "mistral-medium-latest"
CONVERSATIONS_PATH = "/conversations"
BATCH_SIZE = 100  # Maximum catalogue records attempted per run
ROTATION_STATE_KEY = "rotation"

logger = logging.getLogger(__name__)


class Citation(TypedDict):
    """One web-search citation extracted from a ``tool_reference`` chunk."""

    title: str | None
    url: str


class ContentChunk(TypedDict, total=False):
    """One typed chunk of a Mistral ``message.output`` content list."""

    type: str
    text: str
    title: str
    url: str


class ParsedSummary(TypedDict):
    """Result of splitting a Mistral message body into text and citations."""

    summary: str
    citations: list[Citation]


class SummaryResult(TypedDict):
    """One yielded ``violence_gore_summary`` row (ingestion schema)."""

    title: str
    release_date: str
    tmdb_id: int
    model: str
    summary: str
    citations: list[Citation]
    scraped_at: datetime


class RotationState(TypedDict, total=False):
    """Persistent rotation progress kept in the dlt resource state.

    ``last_attempted_id`` is the highest catalogue id attempted so far
    (absent before the first attempt); ``complete`` is set once every
    catalogue record visible to a run has been attempted.
    """

    last_attempted_id: int
    complete: bool


INSTRUCTIONS = (
    "You research movies using web search and answer with concise, "
    "factual content notes. When you cannot find pertinent information "
    "about a movie, say so plainly instead of guessing."
)

SUMMARY_PROMPT_TEMPLATE = """\
Web search the movie '{title}' released on {release_date} to summarize its \
violence and gore content based on information available through reviews, \
articles and comments of the movie. Match the film title and date in case \
there is more than one movie with the same title. If you cannot find any \
pertinent information on the movie then state that you are unable to find it.

Answer with a concise violence/gore summary (a few sentences) describing \
what violence and gore appears in the movie and how prominent it is. Do not \
assign rating labels or scores; describe the content factually in prose.
"""


def summarize_violence_gore(
    title: str,
    release_date: str,
    api_key: str,
    base_url: str,
    model: str = DEFAULT_MODEL,
) -> ParsedSummary:
    """
    Request a concise violence/gore summary for one movie from Mistral.

    Starts a fresh conversation with the ``web_search`` tool enabled,
    passing the model, instructions and tool inline rather than creating
    a stored agent — the Conversations API accepts them directly, which
    avoids accumulating server-side agents across runs.

    Parameters
    ----------
    title : str
        The title of the movie to analyze.
    release_date : str
        The release date of the movie in YYYY-MM-DD format.
    api_key : str
        Mistral API key sent as a bearer token.
    base_url : str
        Mistral API base URL (e.g. ``https://api.mistral.ai/v1``).
    model : str, optional
        Mistral model name. Default is ``mistral-medium-latest``.

    Returns
    -------
    ParsedSummary
        Keys ``summary`` (text of the final assistant message) and
        ``citations`` (list of ``Citation`` dicts, each with a
        non-empty ``url`` and a ``title`` that may be ``None``, from
        ``tool_reference`` chunks; empty when nothing was cited).

    Raises
    ------
    ValueError
        If the API key is missing or the response has no assistant
        message.
    requests.HTTPError
        If the API returns a non-2xx status code.
    """
    if not api_key:
        raise ValueError("SOURCES__MISTRAL__API_KEY environment variable is not set")

    payload = {
        "model": model,
        "instructions": INSTRUCTIONS,
        "tools": [{"type": "web_search"}],
        "store": False,
        "inputs": SUMMARY_PROMPT_TEMPLATE.format(
            title=title, release_date=release_date
        ),
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    response = requests.post(
        f"{base_url}{CONVERSATIONS_PATH}",
        json=payload,
        headers=headers,
        timeout=120,
    )
    response.raise_for_status()
    time.sleep(REQUEST_DELAY)

    outputs = response.json().get("outputs", [])
    message_outputs = [
        entry for entry in outputs if entry.get("type") == "message.output"
    ]
    if not message_outputs:
        raise ValueError("Unexpected API response structure: no 'message.output' entry")

    return parse_message_content(message_outputs[-1].get("content"))


def parse_message_content(content: str | list[ContentChunk]) -> ParsedSummary:
    """
    Split a conversation message body into summary text and citations.

    Message content is either a plain string or a list of typed chunks.
    ``text`` chunks carry the summary; ``tool_reference`` chunks carry
    web-search provenance (title and URL); everything else (thinking
    chunks, images, tool files) is ignored. ``tool_reference`` chunks
    without a URL are skipped: a citation with no URL is useless
    provenance and would violate the downstream ``not_null`` contract.

    Parameters
    ----------
    content : str or list[ContentChunk]
        The ``content`` field of a ``message.output`` entry.

    Returns
    -------
    ParsedSummary
        Keys ``summary`` (concatenated ``text`` chunks) and ``citations``
        (list of ``Citation`` dicts, each with a non-empty ``url`` and a
        ``title`` that may be ``None``).
    """
    if isinstance(content, str):
        return {"summary": content, "citations": []}

    summary_chunks: list[str] = []
    citations: list[Citation] = []
    for chunk in content:
        chunk_type = chunk.get("type")

        if chunk_type == "text":
            summary_chunks.append(chunk.get("text", ""))
        elif chunk_type == "tool_reference":
            url = chunk.get("url")
            if url:
                citations.append({"title": chunk.get("title"), "url": url})

    return {"summary": "".join(summary_chunks), "citations": citations}


def select_rotation_batch(
    movies: list[MovieCatalogueRecord],
    last_attempted_id: int | None,
) -> list[MovieCatalogueRecord]:
    """
    Select the next rotation batch from the catalogue.

    Records whose ``id`` is greater than ``last_attempted_id`` are taken in
    catalogue order (``id`` ascending, the ``read_movie_catalogue``
    contract), capped at ``BATCH_SIZE``. ``None`` selects from the lowest
    id.

    Parameters
    ----------
    movies : list[MovieCatalogueRecord]
        Catalogue records ordered by ``id`` ascending.
    last_attempted_id : int or None
        Highest catalogue ``id`` attempted by a previous run; ``None``
        before the first attempt.

    Returns
    -------
    list[MovieCatalogueRecord]
        The next batch of at most ``BATCH_SIZE`` records; empty when every
        catalogue record has already been attempted.
    """
    return [
        movie
        for movie in movies
        if last_attempted_id is None or movie["id"] > last_attempted_id
    ][:BATCH_SIZE]


def advance_rotation(
    rotation: RotationState,
    batch: list[MovieCatalogueRecord],
    movies: list[MovieCatalogueRecord],
) -> None:
    """
    Persist rotation progress after a fully attempted batch.

    Every record in ``batch`` counts as attempted — summaries and caught
    ``requests.RequestException`` failures alike — so persistent API
    failures cannot stall the rotation. ``complete`` is set when the batch
    reached the highest catalogue id, after which later runs yield nothing
    until the state is reset.

    Parameters
    ----------
    rotation : RotationState
        Writable rotation slot of the dlt resource state (mutated).
    batch : list[MovieCatalogueRecord]
        The batch just attempted, in catalogue order; must be non-empty.
    movies : list[MovieCatalogueRecord]
        The full catalogue for this run, ordered by ``id`` ascending.
    """
    rotation["last_attempted_id"] = batch[-1]["id"]
    rotation["complete"] = batch[-1]["id"] >= movies[-1]["id"]


@dlt.source(name="violence_gore_summary")
def violence_gore_summary_source(
    api_key: str = dlt.secrets.value,
    base_url: str = dlt.config.value,
    model: str = DEFAULT_MODEL,
) -> dlt.sources.DltSource:
    """
    Violence/gore summary source: rotating batches of Mistral conversations.

    Reads the movie catalogue from the pipeline destination and requests a
    concise violence/gore summary for at most ``BATCH_SIZE`` (100) not-yet-
    attempted records per run, using persistent dlt resource state
    (``rotation`` slot: ``last_attempted_id`` and ``complete``). The first
    run starts at the lowest catalogue id; once every record has been
    attempted the rotation is complete and later runs make no Mistral
    requests until the resource state is reset (no automatic wrap-around).

    Writes to table: ``violence_gore_summary`` (append-only) with a
    ``violence_gore_summary__citations`` child table for provenance.

    Interactions with dlt resource state and write dispositions:

    * Rotation progress is mutated only after the whole batch is attempted;
      extraction exceptions before that point leave it unchanged. dlt saves
      extract state before normalize/load, so recovery from later step
      failures and pending packages remains runtime-unverified.
    * The ``write_disposition="replace"`` shorthand (used by the
      ``violence_gore_summary_refresh_job``) resets resource state at
      extract time: every refresh run restarts the rotation at the lowest
      id instead of advancing it.
    * Catalogue changes mid-rotation: higher-id additions are picked up by
      later batches; additions with ids at or below ``last_attempted_id``
      are never attempted until a reset. An empty catalogue leaves the
      rotation untouched and never marks it complete.

    Parameters
    ----------
    api_key : str
        Mistral API key. Resolved from env var ``SOURCES__MISTRAL__API_KEY``.
    base_url : str
        Mistral API base URL. Resolved from ``.dlt/config.toml``.
    model : str, optional
        Mistral model name. Default is ``mistral-medium-latest``;
        overridable via a ``model`` entry in the ``[sources.mistral]``
        config section.

    Returns
    -------
    dlt.sources.DltSource
        The ``violence_gore_summary`` source with its resource of the
        same name.
    """

    @dlt.resource(name="violence_gore_summary", write_disposition="append")
    def violence_gore_summary() -> Iterator[SummaryResult]:
        """
        Yield summary rows for the next rotation batch of catalogue movies.

        Yields
        ------
        SummaryResult
            One row per successfully summarized movie in the batch
            (at most ``BATCH_SIZE``): movie identifiers, the model name,
            summary text, citations and the ``scraped_at`` snapshot
            timestamp. Yields nothing when the rotation is complete or the
            catalogue is empty. Annotation is a hint only; dlt does not
            enforce resource return annotations.
        """
        rotation: RotationState = dlt.current.resource_state().setdefault(
            ROTATION_STATE_KEY, {}
        )
        if rotation.get("complete"):
            logger.info(
                "violence_gore_summary rotation complete: yielding no rows "
                "and making no Mistral requests (reset required to re-run)"
            )
            return

        movies = read_movie_catalogue()
        if not movies:
            logger.warning("movie_catalogue is empty; rotation progress left unchanged")
            return

        batch = select_rotation_batch(movies, rotation.get("last_attempted_id"))
        if not batch:
            # Every currently visible catalogue record was already
            # attempted (e.g. the catalogue shrank below the cursor), so
            # the rotation is exhausted. An empty catalogue cannot reach
            # this branch because it returns above.
            logger.info(
                "No unattempted catalogue records after id %s; marking "
                "violence_gore_summary rotation complete",
                rotation.get("last_attempted_id"),
            )
            rotation["complete"] = True
            return

        scraped_at = datetime.now(timezone.utc)

        for movie in batch:
            title = movie.get("title") or movie.get("original_title", "")
            release_date = movie.get("release_date", "")
            try:
                result = summarize_violence_gore(
                    title=title,
                    release_date=release_date,
                    api_key=api_key,
                    base_url=base_url,
                    model=model,
                )
            except requests.RequestException as error:
                # Logged but still counted as an attempt by
                # advance_rotation below, so persistent failures cannot
                # stall the rotation.
                logger.error("Mistral request failed for %s: %s", title, error)
                continue

            yield {
                "title": title,
                "release_date": release_date,
                "tmdb_id": movie.get("id"),
                "model": model,
                "summary": result["summary"],
                "citations": result["citations"],
                "scraped_at": scraped_at,
            }

        # Reached only when the whole batch was attempted without an
        # unexpected exception. Post-extract recovery is dlt runtime behavior
        # not covered by these tests.
        advance_rotation(rotation, batch, movies)

    return violence_gore_summary
