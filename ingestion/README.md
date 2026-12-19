# Data ingestion

This project uses [dlt](https://dlthub.com/) to define pipelines and
[Dagster](https://dagster.io/) to orchestrate them.

## Layout

- `definitions.py` — Dagster loads components from `defs/`
- `defs/` — Dagster components (dlt loads, dbt project, manual-trigger jobs)
- `sources/` — dlt source implementations (`api`, `sql_schema`, `blob_storage`, …)
- `dockerfiles/` — user-code and webserver images

## Pipelines

Pipelines are purpose-based (ADR 0002), not split by static/temporal cadence:

| Source module | dlt source | dlt pipeline | Table(s) written | Write disposition |
| --- | --- | --- | --- | --- |
| `api/tmdb` | `tmdb_catalogue_source` | `tmdb_catalogue` | `movie_catalogue` | merge |
| `api/omdb` | `box_office_source` | `box_office` | `box_office_snapshots` | append (pk `imdb_id` + `scraped_at`) |
| `api/violence_gore_summary` | `violence_gore_summary_source` | `violence_gore_summary` | `violence_gore_summary` (+ `violence_gore_summary__citations` child) | append (rotating batches) |

- `tmdb_catalogue` fetches the horror catalogue from the TMDB discover
  endpoint and merges static fields into `movie_catalogue` (the join spine).
- `box_office` appends a full-catalogue OMDb snapshot per run — IMDb rating,
  Rotten Tomatoes, Metacritic and box-office values stamped with `scraped_at`.
  There is no completion or cursor logic; "latest snapshot per film" is
  derived downstream in dbt.
- `violence_gore_summary` starts one Mistral Conversations API conversation
  (`web_search` tool) per attempted catalogue movie and appends a concise
  violence/gore summary with `tool_reference` citations stored in the
  `__citations` child table.

### `violence_gore_summary` batch rotation

Cost control: each run attempts **at most 100** catalogue records (one
billed Mistral request per attempt), not the full catalogue.

- Catalogue order is deterministic (`movie_catalogue` read `ORDER BY id`).
- Rotation progress (`last_attempted_id`, `complete`) is kept in dlt
  resource state and mutated only after the whole batch is attempted.
  Extraction exceptions before that point leave progress unchanged. dlt saves
  extract state before normalize/load; recovery from later step failures and
  pending packages remains runtime-unverified.
- The first run starts at the lowest id; consecutive runs process the next
  batches; the final batch may contain fewer than 100 records.
- Caught `requests.RequestException` failures are logged and still count as
  attempts, so persistent API failures cannot stall the rotation (failed
  movies simply yield no row in that batch).
- Once every catalogue record has been attempted the rotation is
  **complete**: later runs yield zero rows and make zero Mistral requests.
  There is no automatic wrap-around.
- An empty `movie_catalogue` yields nothing and never marks the rotation
  complete.

Catalogue-change interactions:

- Movies added with higher ids while the rotation is in progress are picked
  up by later batches.
- Movies added with ids at or below the cursor are never attempted until a
  reset.
- If the catalogue shrinks below the cursor, the next run marks the rotation
  complete.
- Catalogue additions after completion require a reset (below) to be
  analyzed; a reset re-attempts the whole catalogue from the lowest id and
  re-bills it over subsequent runs.

`write_disposition` / refresh-job interaction (verified against installed dlt
1.32.0): the `violence_gore_summary_refresh_job` runs the resource with the
`write_disposition="replace"` shorthand, which **resets the resource state**
at extract time. Every refresh run therefore restarts the rotation at the
lowest id and replaces the table with that single first batch — consecutive
refresh runs re-analyze the same ≤100 movies rather than advancing. Full
re-analysis via `replace` is not achievable by repeating the refresh job.

#### Operator reset (rotation runbook)

A reset requires explicit approval for **both** the resource-state reset and
destination state writes. The installed dlt 1.32.0 marks `pipeline drop` as
experimental. Even with `--state-only`, it calls `sync_destination()` and writes
new state/schema through normalize/load; it is not a local-only operation. Never
run it as a side effect of testing.

1. Confirm pipeline `violence_gore_summary`, dataset `dlt_raw`, and resource
   `violence_gore_summary`. Run in the same project/runtime context as the
   pipeline (the Dagster user-code container for deployed runs) so the intended
   local state and approved destination identity are used.
2. An approved operator may run this **interactive** command (not an agent
   command; do not add `--non-interactive`, whose default-No confirmation
   aborts):

   ```bash
   uv run dlt pipeline violence_gore_summary drop violence_gore_summary --state-only
   ```

   Review the preview and confirmation carefully. This resets the entire
   `violence_gore_summary` resource state, including `rotation`, without
   dropping the loaded tables.
3. The next run restarts from the lowest catalogue id and re-bills the
   catalogue over subsequent runs (≤100 requests per run).

`movie_catalogue` is owned solely by the `tmdb_catalogue` load (ADR 0002).
Both `box_office` and `violence_gore_summary` read `movie_catalogue` from the
destination at runtime.

### Run order on a fresh warehouse

`box_office` and `violence_gore_summary` read `movie_catalogue` from the
destination at runtime, so the `tmdb_catalogue` load must run first. In
Dagster this ordering is enforced by asset dependencies (`dlt_raw/box_office_snapshots`
and `dlt_raw/violence_gore_summary` depend on `dlt_raw/movie_catalogue`), which also
orders the assets within `box_office_ingestion_job` and
`violence_gore_summary_ingestion_job`; trigger
`tmdb_catalogue_ingestion_job` first when loading a fresh warehouse.

## Dagster jobs

Jobs in `defs/jobs.py` are manual-trigger only (no schedules): one job per
pipeline (`tmdb_catalogue_ingestion_job`, `box_office_ingestion_job`,
`violence_gore_summary_ingestion_job`) plus `dbt_job`. Each ingestion area
also has a `*_refresh_job` that runs the same assets with
`write_disposition="replace"` via the `RefreshableDltLoadCollectionComponent`
in `ingestion/components.py`.

## Local testing

- Start local Dagster stack: `make serve`
- Tear down: `make teardown`
- Lightweight local process (no Docker): `make dev`
- Validate defs/YAML: `PYTHONPATH=. uv run dg check yaml` (the project is not
  an installed package, so dg CLI needs the repo root on `PYTHONPATH` to
  resolve the project-local component type)

## Adding a source

Put extract logic in `ingestion/sources/<kind>/<name>/` and a Dagster
`DltLoadCollectionComponent` under `ingestion/defs/<name>/`. Keep credentials
in environment variables (see `.env.example`); never commit secrets.
