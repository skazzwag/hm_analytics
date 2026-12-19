"""Deterministic mocked tests for the violence/gore summary batch rotation.

Covers the approved ``violence_gore_summary`` rotating batch limit: at most
``BATCH_SIZE`` (100) catalogue records attempted per run, persistent rotation
progress, terminal completion without wrap-around, failure accounting and
reset behavior. Everything is mocked: ``read_movie_catalogue``,
``summarize_violence_gore`` and (for cross-run scenarios) the dlt resource
state accessor. No real Mistral API call, warehouse or destination pipeline
run is made.

Cross-run persistence of dlt resource state itself (the ``dlt.current
.resource_state`` wiring) is exercised by a wiring smoke test only; durable
state across real pipeline runs is runtime behavior that these tests do not
verify.
"""

from __future__ import annotations

from unittest import mock
from uuid import uuid4

import dlt
import pytest
import requests
from dlt.extract.exceptions import ResourceExtractionError

from ingestion.sources.api.omdb.main import MovieCatalogueRecord
from ingestion.sources.api.violence_gore_summary import main as vgs_main
from ingestion.sources.api.violence_gore_summary.main import (
    BATCH_SIZE,
    RotationState,
    SummaryResult,
    violence_gore_summary_source,
)


def make_catalogue(count: int, first_id: int = 1) -> list[MovieCatalogueRecord]:
    """Build a catalogue of ``count`` records with consecutive ascending ids."""

    return [
        {
            "id": first_id + index,
            "title": f"Movie {first_id + index}",
            "original_title": f"Original {first_id + index}",
            "release_date": "2000-01-01",
        }
        for index in range(count)
    ]


def make_summarize(
    fail_request_titles: frozenset[str] = frozenset(),
    raise_error_titles: frozenset[str] = frozenset(),
) -> mock.Mock:
    """Build a summarize mock simulating request and unexpected failures.

    Parameters
    ----------
    fail_request_titles : frozenset[str]
        Titles for which a caught ``requests.ConnectionError`` is raised.
    raise_error_titles : frozenset[str]
        Titles for which an unexpected ``ValueError`` is raised.

    Returns
    -------
    mock.Mock
        A ``summarize_violence_gore`` stand-in recording every call.
    """

    def summarize(
        title: str,
        release_date: str,
        api_key: str,
        base_url: str,
        model: str = vgs_main.DEFAULT_MODEL,
    ) -> vgs_main.ParsedSummary:
        """Return a canned summary or raise a simulated failure."""

        if title in raise_error_titles:
            raise ValueError("Unexpected API response structure")
        if title in fail_request_titles:
            raise requests.ConnectionError(f"connection failed for {title}")
        return {"summary": f"summary for {title}", "citations": []}

    return mock.Mock(side_effect=summarize)


def run_rotation(
    state: RotationState,
    movies: list[MovieCatalogueRecord],
    summarize: mock.Mock,
) -> list[SummaryResult]:
    """Run one resource iteration against an injected rotation state.

    The injected ``state`` dict stands in for the persistent dlt resource
    state slot: passing the same dict to consecutive ``run_rotation`` calls
    simulates consecutive runs with durable rotation progress.

    Parameters
    ----------
    state : RotationState
        Mutable rotation slot (``last_attempted_id`` / ``complete``);
        mutated in place exactly as the resource would mutate dlt state.
    movies : list[MovieCatalogueRecord]
        Catalogue returned by the stubbed ``read_movie_catalogue``.
    summarize : mock.Mock
        Stub replacing ``summarize_violence_gore``.

    Returns
    -------
    list[SummaryResult]
        The rows yielded by one run of the resource.
    """

    source = violence_gore_summary_source(
        api_key="test-key", base_url="https://api.mistral.invalid/v1"
    )
    with (
        mock.patch.object(
            dlt.current, "resource_state", return_value={"rotation": state}
        ),
        mock.patch.object(vgs_main, "read_movie_catalogue", return_value=movies),
        mock.patch.object(vgs_main, "summarize_violence_gore", summarize),
    ):
        return list(source.violence_gore_summary)


def test_first_batch_attempts_exactly_100_of_larger_catalogue() -> None:
    """First run starts at the lowest id and attempts exactly BATCH_SIZE."""

    state: RotationState = {}
    summarize = make_summarize()

    rows = run_rotation(state, make_catalogue(250), summarize)

    assert [row["tmdb_id"] for row in rows] == list(range(1, BATCH_SIZE + 1))
    assert summarize.call_count == BATCH_SIZE
    assert state == {"last_attempted_id": 100, "complete": False}


def test_next_batch_continues_after_last_attempted_id() -> None:
    """Second run attempts the following 100 records."""

    state: RotationState = {"last_attempted_id": 100, "complete": False}
    summarize = make_summarize()

    rows = run_rotation(state, make_catalogue(250), summarize)

    assert [row["tmdb_id"] for row in rows] == list(range(101, 201))
    assert summarize.call_count == BATCH_SIZE
    assert state == {"last_attempted_id": 200, "complete": False}


def test_final_partial_batch_marks_rotation_complete() -> None:
    """The last batch may be smaller than BATCH_SIZE and completes rotation."""

    state: RotationState = {"last_attempted_id": 200, "complete": False}
    summarize = make_summarize()

    rows = run_rotation(state, make_catalogue(250), summarize)

    assert [row["tmdb_id"] for row in rows] == list(range(201, 251))
    assert summarize.call_count == 50
    assert state == {"last_attempted_id": 250, "complete": True}


def test_batch_ending_on_highest_id_completes_immediately() -> None:
    """A full-size batch that reaches the highest id completes rotation."""

    state: RotationState = {}
    summarize = make_summarize()

    rows = run_rotation(state, make_catalogue(BATCH_SIZE), summarize)

    assert [row["tmdb_id"] for row in rows] == list(range(1, BATCH_SIZE + 1))
    assert state == {"last_attempted_id": BATCH_SIZE, "complete": True}


def test_completed_rotation_yields_nothing_and_requests_nothing() -> None:
    """After completion, runs yield zero rows and make zero Mistral requests."""

    state: RotationState = {"last_attempted_id": 250, "complete": True}
    summarize = make_summarize()

    rows = run_rotation(state, make_catalogue(250), summarize)

    assert rows == []
    assert summarize.call_count == 0
    assert state == {"last_attempted_id": 250, "complete": True}


def test_caught_request_failures_still_count_as_attempts() -> None:
    """Logged RequestException failures must not stall the rotation."""

    state: RotationState = {}
    summarize = make_summarize(fail_request_titles=frozenset({"Movie 3", "Movie 7"}))

    rows = run_rotation(state, make_catalogue(250), summarize)

    # Failed movies yield no rows but the batch still advances.
    yielded_ids = {row["tmdb_id"] for row in rows}
    assert yielded_ids == set(range(1, 101)) - {3, 7}
    assert summarize.call_count == BATCH_SIZE
    assert state == {"last_attempted_id": 100, "complete": False}


def test_caught_failures_on_whole_batch_still_advance() -> None:
    """A fully failing batch is still consumed from the rotation."""

    state: RotationState = {}
    summarize = make_summarize(
        fail_request_titles=frozenset(f"Movie {i}" for i in range(1, 251))
    )

    rows = run_rotation(state, make_catalogue(250), summarize)

    assert rows == []
    assert summarize.call_count == BATCH_SIZE
    assert state == {"last_attempted_id": 100, "complete": False}


def test_unexpected_exception_propagates_without_advancing() -> None:
    """An unexpected error fails the run and must not advance rotation.

    Under direct iteration dlt wraps the generator error in
    ``ResourceExtractionError``; the original ``ValueError`` is its cause.
    In a real pipeline run the same failure aborts extraction before dlt
    commits resource state, so the batch is re-attempted next run.
    """

    state: RotationState = {}
    summarize = make_summarize(raise_error_titles=frozenset({"Movie 5"}))

    with pytest.raises(ResourceExtractionError) as exc_info:
        run_rotation(state, make_catalogue(250), summarize)

    assert isinstance(exc_info.value.__cause__, ValueError)
    assert "Unexpected API response structure" in str(exc_info.value.__cause__)
    assert state == {}


def test_empty_catalogue_yields_nothing_and_stays_incomplete() -> None:
    """An empty catalogue never marks the rotation complete."""

    state: RotationState = {}
    summarize = make_summarize()

    rows = run_rotation(state, [], summarize)

    assert rows == []
    assert summarize.call_count == 0
    assert state == {}


def test_exhausted_cursor_marks_complete_without_requests() -> None:
    """A cursor beyond the catalogue (e.g. after shrink) completes quietly."""

    state: RotationState = {"last_attempted_id": 300, "complete": False}
    summarize = make_summarize()

    rows = run_rotation(state, make_catalogue(250), summarize)

    assert rows == []
    assert summarize.call_count == 0
    assert state == {"last_attempted_id": 300, "complete": True}


def test_reset_rotation_restarts_from_lowest_id() -> None:
    """Clearing the rotation slot (operator reset) restarts at the lowest id."""

    state: RotationState = {"last_attempted_id": 250, "complete": True}
    summarize = make_summarize()

    # Simulates the documented operator reset: wipe the resource state
    # (dlt pipeline ... drop violence_gore_summary --state-only).
    state.clear()

    rows = run_rotation(state, make_catalogue(250), summarize)

    assert [row["tmdb_id"] for row in rows] == list(range(1, BATCH_SIZE + 1))
    assert state == {"last_attempted_id": 100, "complete": False}


def test_resource_uses_real_dlt_resource_state() -> None:
    """The resource reads and writes the real dlt resource-state slot.

    Wiring-only smoke test: ``dlt.current.resource_state()`` must be
    reachable inside the resource during direct iteration. Durability
    across real pipeline runs is runtime behavior not covered here.
    """

    movies = make_catalogue(3)
    summarize = make_summarize()
    # A fresh uniquely-named pipeline pins a clean active dlt state for
    # direct iteration inside the isolated run context (see conftest).
    dlt.pipeline(
        pipeline_name=f"vgs_rotation_smoke_{uuid4().hex}",
        destination="duckdb",
        dataset_name="dlt_smoke",
    )
    source = violence_gore_summary_source(
        api_key="test-key", base_url="https://api.mistral.invalid/v1"
    )

    with (
        mock.patch.object(vgs_main, "read_movie_catalogue", return_value=movies),
        mock.patch.object(vgs_main, "summarize_violence_gore", summarize),
        mock.patch.object(
            vgs_main, "advance_rotation", wraps=vgs_main.advance_rotation
        ) as advance,
    ):
        rows = list(source.violence_gore_summary)

    assert [row["tmdb_id"] for row in rows] == [1, 2, 3]
    assert summarize.call_count == 3
    assert advance.call_count == 1
    assert advance.call_args.args[0] == {"last_attempted_id": 3, "complete": True}
