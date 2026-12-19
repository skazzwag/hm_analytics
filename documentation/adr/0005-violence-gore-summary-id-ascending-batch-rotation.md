# ADR 0005: ID-ascending batch rotation for `violence_gore_summary`

> **Role-name note (2026-12-19):** Historical role names in this ADR refer to the superseded specialist setup. For current work, Build handles quick approved edits; Engineer owns complex/tracked implementation and coordinates independent review.

- **Status:** Accepted (2026-12-19)
- **Date:** 2026-12-19
- **Owner:** data-architect
- **Implementation owner (when approved):** data-engineer (ingestion rotation, Dagster, operator runbook); analytics-engineer consulted for dbt impact (none required)
- **Supersedes (aspect only):** ADR 0002's **full re-analysis per run** aspect for the
  `violence_gore_summary` pipeline (Decision table: "full re-analysis of all ~1,061
  films"; Consequences: "~1,061 billed searches for the full re-analysis"). ADR 0002's
  purpose-based pipeline structure, the Mistral Conversations/web-search swap, the
  append disposition and row schema, and analysis-stage finality stand unchanged.
  ADR 0003's warehouse-native classification stands unchanged — its
  latest-summary dedup is per `tmdb_id`, which is precisely why rotation needs no
  dbt change (see Consequences).

## Context

ADR 0002 designed `violence_gore_summary` to re-analyze the entire catalogue on
every run: one billed Mistral web-search conversation per film (~1,061 per run),
with cost scaling linearly with catalogue size on every manually triggered run.
The user approved replacing per-run full re-analysis with a persistent,
ID-ascending batch rotation (2026-12-19), and explicitly chose **stop after one
complete pass — no automatic wrap-around** (wrap-around was considered and
rejected). Reset requires explicit approval.

The implemented behavior (uncommitted coordinator work in
`ingestion/sources/api/violence_gore_summary/main.py`, tests in
`ingestion/tests/test_sources/test_api/test_violence_gore_summary_rotation.py`,
and the runbook in `ingestion/README.md`) is recorded here as the approved
decision; this ADR does not edit those files.

## Decision

1. **Rotation state** lives in the persistent dlt resource state slot
   `rotation` with two fields: `last_attempted_id` (highest catalogue id
   attempted so far; absent before the first attempt) and `complete`.
2. **Batch semantics:** each run **attempts at most 100** catalogue records
   (`BATCH_SIZE = 100`), one billed Mistral conversation per attempted record.
   The batch is the records with `id > last_attempted_id` in catalogue order
   (`read_movie_catalogue` contract: `ORDER BY id`), capped at 100. The initial
   batch starts at the lowest id; subsequent batches follow the cursor; the
   final batch may contain fewer than 100 records.
3. **Failure semantics:** caught `requests.RequestException` failures are
   logged and still count as attempts (the failed movie yields no row that
   batch), so persistent API failures cannot stall the rotation. Unexpected
   exceptions during resource iteration propagate **before**
   `advance_rotation` mutates the state, so rotation progress is left
   unchanged and that batch is re-attempted on the next run; progress advances
   only after a fully attempted batch. State persistence follows installed dlt
   1.32 semantics (direct inspection of `pipeline.py`): `extract()` saves
   state when extraction returns, before `run()` proceeds to normalize/load;
   recovery from a pending package after extract on a later-step failure
   exists in dlt but is runtime-unverified here.
4. **Completion and stop-after-one-pass:** once the batch reaches the highest
   catalogue id, the rotation is complete. Subsequent runs yield zero rows and
   make zero Mistral requests until the rotation state is explicitly reset.
   There is no automatic wrap-around (user decision, 2026-12-19).
5. **Empty catalogue:** yields nothing and never marks the rotation complete;
   rotation progress is left unchanged.
6. **Reset requires explicit approval** and restarts from the lowest id,
   re-billing the catalogue over subsequent runs (≤100 requests per run). The
   runbook (`ingestion/README.md`) documents the operator procedure: the
   installed dlt 1.32.0 marks `pipeline drop` as experimental, and even with
   `--state-only` it calls `sync_destination()` and writes new state/schema to
   the destination — it is not a local-only operation and requires an approved
   destination identity.
7. **Refresh-job interaction (installed dlt 1.32.0):** the
   `write_disposition="replace"` shorthand resets resource state at extract
   time. The existing `violence_gore_summary_refresh_job` therefore restarts
   the rotation at the lowest id and replaces the table with that single first
   batch (≤100 rows) on every refresh run; consecutive refresh runs re-analyze
   the same first batch rather than advancing, so repeating the refresh job
   does not achieve full re-analysis. This consequence is accepted and
   documented.
8. **Catalogue-change interactions:** additions with ids above the cursor join
   the in-progress rotation in later batches; additions at or below the cursor,
   and any additions after completion, are not analyzed until an approved
   reset. If the catalogue shrinks below the cursor, the next run marks the
   rotation complete (exhausted).
9. **Unchanged:** append write disposition and row schema (`summary`,
   citations child table, `scraped_at` snapshot key) per ADR 0002/ADR 0003.

## Consequences

### Positive

- Per-run Mistral cost is bounded at ≤100 billed conversations regardless of
  catalogue size, and total cost per catalogue pass is the same as one
  full-catalogue run under ADR 0002, spread across runs.
- Persistent API failures cannot stall the rotation: caught `RequestException`
  failures count as attempts and are skipped, not retried forever.
- An unexpected exception during resource iteration (before the batch
  completes) leaves rotation progress unchanged, so that batch is re-attempted
  on the next run. Failures after extract completes (normalize/load) are a
  different case: state is already saved and recovery relies on dlt's pending-
  package mechanism, which is runtime-unverified here — no blanket no-progress/
  no-loss claim is made for it.

### Trade-offs / negative

- **One pass only:** after completion there are no new summaries — and no
  freshness updates downstream — until an explicitly approved reset, which
  re-bills the whole catalogue.
- **Cursor-blind additions:** movies added at/below the cursor, or after
  completion, remain unanalyzed until a reset.
- **Refresh-job surprise:** `replace` resets rotation state, so every refresh
  run replaces the table with just the first batch (see Decision 7).
- **Downstream dbt impact (from analytics):** **no dbt SQL changes are
  required** — latest-snapshot dedup is per `tmdb_id`, so batch-appended
  summaries are handled by the existing dedup. During rotation, summary
  freshness is **per-film, not build-wide**: the fraction of films with a
  summary grows batch by batch, and mid-rotation builds must not assume
  catalogue-wide summary coverage. After completion, no freshness updates
  arrive without a reset. An optional transformation YAML freshness wording
  was proposed but **not approved** and is not part of this decision.
- **Guide impact:** the existing warehouse-overview Guide is only a stub, so no
  current Guide content is invalidated. A future durable-context note on
  rotation semantics may be proposed through product-owner; this ADR does not
  edit or publish Guides and invents no Guide IDs.

### Status: implemented, runtime-unverified for cross-run persistence

The rotation is implemented and unit-tested, but **no real destination run has
occurred**. Verification so far: mocked/injected-state unit tests plus a
real-state wiring smoke test (27 ingestion tests passing per the coordinator's
report; not independently re-run for this ADR). Cross-run destination
persistence of the rotation state, extract-time state saving, pending-package
recovery after a post-extract failure, and the first-run behaviors above are
anticipated from dlt 1.32 source semantics (direct inspection of
`pipeline.py`), not observed at runtime. Deployed and runtime-verified status
is tracked separately from this decision record.

## Follow-ups and impact callouts

- **data-engineer:** on the first destination runs, confirm unchanged state
  on a mid-iteration exception, extract-time state saving, pending-package
  recovery after a post-extract failure, completion stop behavior, and the
  refresh-job `replace` interaction; record the one-time observations.
- **analytics-engineer:** if dbt freshness wording is ever wanted, propose it
  separately — the optional YAML change was not approved and remains outside
  this ADR.
- **product-owner:** route this ADR for independent review (not automatic);
  keep runtime-verified status separate from acceptance.
