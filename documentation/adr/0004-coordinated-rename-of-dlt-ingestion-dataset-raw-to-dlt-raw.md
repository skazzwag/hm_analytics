# ADR 0004: Coordinated rename of the dlt ingestion dataset from `raw` to `dlt_raw`

> **Role-name note (2026-12-19):** Historical role names in this ADR refer to the superseded specialist setup. For current work, Build handles quick approved edits; Engineer owns complex/tracked implementation and coordinates independent review.

- **Status:** Accepted (2026-12-19)
- **Date:** 2026-12-19
- **Owner:** data-architect
- **Implementation owner (when approved):** data-engineer (ingestion, Dagster, config); analytics-engineer (dbt source schema)
- **Supersedes (aspect only):** the `dataset_name = "raw"` decision of ADR 0001
  (Decision: "`dataset_name` remains `raw` for every load"), which ADR 0002 carried
  forward unchanged. Every other decision in ADR 0001 and ADR 0002 — single
  `movie_catalogue` owner, unique dlt source/pipeline names, purpose-based
  pipelines, append snapshots, analysis-stage finality — and all of ADR 0003
  (warehouse-native classification) stand unchanged.
- **Naming authority:** this ADR is the authority for the ingestion dataset name;
  ADR 0002 remains the authority for the purpose-based pipeline/source names cited
  in `ingestion/README.md`.

## Context

ADR 0001 deliberately kept `dataset_name="raw"` so that dbt sources, the runtime
catalogue reader, and hardcoded `raw.*` SQL stayed untouched while it fixed Dagster
load conflicts. ADR 0002 restructured the pipelines around purpose but did not
touch the dataset name. Since then the dataset was renamed to `dlt_raw` in a
coordinated change across ingestion, orchestration, config, and dbt, while
`ingestion/README.md` continued to cite ADR 0002 as naming authority — leaving the
ADR corpus (and ADR 0001's stated decision) describing `raw` as the current dlt
dataset after implementation had moved on (reviewer finding F4/R1). This ADR
records the implemented rename so the decision record matches reality.

Implemented state (recorded here, not newly decided):

- All three pipelines declare `dataset_name="dlt_raw"`
  (`ingestion/defs/tmdb/loads.py`, `ingestion/defs/omdb/loads.py`,
  `ingestion/defs/violence_gore_summary/loads.py`).
- Dagster asset keys and cross-pipeline dependencies use the `dlt_raw/` prefix
  (`ingestion/defs/omdb/defs.yaml`, `ingestion/defs/violence_gore_summary/defs.yaml`:
  `dlt_raw/box_office_snapshots` and `dlt_raw/violence_gore_summary` depend on
  `dlt_raw/movie_catalogue`).
- `.dlt/config.toml` sets the duckdb destination default
  `[destination.duckdb] dataset_name = "dlt_raw"`.
- The dbt source `horror_movies` declares `schema: dlt_raw`
  (`transformation/models/0_sources/source.yml`).
- Current READMEs document `dlt_raw` asset keys; the ingestion unit test asserts
  `dataset_names == {"dlt_raw"}` (`ingestion/tests/test_defs/test_dlt_loads.py`).

## Decision

1. The dlt ingestion dataset (DuckDB schema locally, MotherDuck schema in prod)
   is renamed **`raw` → `dlt_raw`**, and `dlt_raw` is the single authoritative
   dataset name for the horror-movies ingestion layer.
2. **Rationale:** the `dlt_` prefix explicitly marks the schema as dlt-managed
   ingestion data — mirroring dlt's own `_dlt_` metadata column convention — and
   disambiguates it from the generic `raw` name. The rename is coordinated so that
   exactly one dataset name exists across dlt pipelines, Dagster asset keys and
   dependencies, dlt config, dbt sources, and documentation; no hardcoded
   `raw` schema reference remains in repository code or config.
3. **Scope (what changed together):**
   - dlt pipelines: `dataset_name="dlt_raw"` in the three `loads.py` files;
   - Dagster: asset keys (`dlt_raw/*`) and the cross-pipeline dependency
     declarations in `defs.yaml`;
   - config: `.dlt/config.toml` duckdb destination default;
   - dbt: `source.yml` source `horror_movies` `schema: dlt_raw` only — staging
     and downstream models reference tables through the source, so no model SQL
     changed;
   - documentation: current READMEs.
4. **Runtime readers follow the active dlt dataset, not a hardcoded schema.**
   `read_movie_catalogue()` (`ingestion/sources/api/omdb/main.py`), shared by the
   `box_office` and `violence_gore_summary` pipelines, queries through the
   current pipeline's SQL client via `make_qualified_table_name("movie_catalogue")`,
   so the rename propagates to runtime reads automatically. No hardcoded
   `raw.*` SQL remains in any reader.
5. **No data migration and no deletion.** This source change creates no dataset
   and migrates nothing: existing `raw` tables are intentionally left in place as
   historical reference and are no longer written to or referenced by dbt.
   Whether `dlt_raw` already exists in the destination catalog was not checked
   (no live catalog inspection occurred); if absent, the first dlt load creates
   it.

## Consequences

### Positive

- One coordinated name across code, config, orchestration, dbt, and docs; the
  ADR record now matches the implemented warehouse layout (closes reviewer
  finding F4/R1 without rewriting ADR 0001/0002 history).
- The dlt-owned ingestion dataset is identifiable by prefix in the warehouse
  catalog.

### Trade-offs / operational rollout (first destination run)

- **New empty dataset on first load:** the first run of each pipeline creates
  `dlt_raw` if it is not already present (pre-existing catalog state was not
  checked) and starts from empty tables. Nothing is copied from `raw`.
- **Catalogue load first:** on the first run, `movie_catalogue` does not exist
  under `dlt_raw` until `tmdb_catalogue_ingestion_job` completes, and both
  downstream pipelines read it at runtime. The Dagster dependency
  (`dlt_raw/box_office_snapshots` and `dlt_raw/violence_gore_summary` depend on
  `dlt_raw/movie_catalogue`) declares cross-pipeline lineage in the asset graph,
  but each dependent job selects only its own group (`ingestion/defs/jobs.py`),
  so the catalogue asset is not part of those jobs and is not ordered by them.
  On a fresh warehouse the operator must manually run
  `tmdb_catalogue_ingestion_job` first; the README documents this catalogue-first
  order.
- **Dagster asset-key history changes:** asset keys move from `raw/*` to
  `dlt_raw/*`. Any past materializations remain under the old asset keys; the
  new keys start with no materialization history, so run/freshness history and
  backfills do not carry over in the Dagster UI.
- **Possible one-time dlt state dataset-name warning:** the pipelines were
  previously configured with `dataset_name="raw"`; if dlt state exists from
  prior runs, the first run under `dlt_raw` may emit a one-time warning about
  the dataset-name change relative to stored state. This is anticipated, not
  yet observed (see status below); confirm at first run.
- **dbt:** dbt must run against `dlt_raw` only once the dataset is populated;
  until then, downstream outputs may be empty or incomplete, and dbt's runtime
  behavior against an empty dataset is unverified (no dbt run or freshness
  configuration was inspected). The legacy `raw` tables remain in the
  destination but are no longer referenced by dbt.

### Status: implemented locally, not runtime-verified

The rename is implemented in the local source only (code, config, docs, and the
unit test asserting the dataset name). **No destination run, Dagster deployment,
or dbt build against `dlt_raw` has occurred.** The first-run behaviors above are
anticipated, not observed; deployed and runtime-verified status is unverified and
tracked separately from this decision record.

## Follow-ups and impact callouts

- **data-engineer:** first destination run in order — `tmdb_catalogue_ingestion_job`,
  then `box_office`, then `violence_gore_summary`; confirm `dlt_raw` dataset
  creation and record whether the one-time dlt state dataset-name warning
  appears. Do not migrate or delete the legacy `raw` tables (user decision pending
  if cleanup is ever wanted).
- **analytics-engineer:** first dbt run against `dlt_raw` once populated.
  **Guide impact:** if a Guide references the ingestion schema as `raw`, propose
  an evidence-backed update through product-owner; this ADR does not edit or
  publish Guides and invents no Guide IDs.
- **product-owner:** independent re-review of this documentation change does not
  happen automatically; route this ADR for re-review and track the
  runtime-verified status separately from acceptance.
