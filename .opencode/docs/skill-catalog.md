# Skill catalog

Skills are stored under `.opencode/skills/` and load on demand. They are instructions, not MCP servers or execution permission. Build, Engineer, Plan and Ask can all load applicable skills; independent reviewers load the skills needed to assess evidence. Do not preload the catalog.

## Task-based selection

| Task | Start with | Then load as needed |
|---|---|---|
| Find a dlt source | `dlt-toolkit-dispatch`, `dlt-find-source` | Matching filesystem, REST API or SQL database creation skill |
| Change ingestion | Relevant dlt creation/adjustment skill | `dlt-debug-pipeline`, `dlt-validate-data`, `dlt-view-data` |
| Ingestion quality | `dlt-setup-data-quality` | `dlt-define-data-quality-checks`, `dlt-run-data-quality`, `dlt-review-data-quality` |
| Dagster repository work | `dagster-repo-structure` | `dagster-expert` and only its relevant references |
| Create or change dbt | One relevant `dbt-*` skill | `.opencode/rules/dbt-standards.md`, SQL style and `transformation-quality` |
| Debug dbt | `dbt-debugging-dbt-errors` | `dbt-execution.md` and approved development evidence |
| SQL checks or lineage | `altimate-sql-analysis` | Current compiled SQL, matching catalog and freshness evidence |
| Warehouse investigation | `motherduck-guides`, `motherduck-explore-data` | `marimo-build-notebook`; `marimo-pair` only for an approved live session |
| Canonical Guides | `motherduck-guides` | Existing project validation and Engineer review workflow |
| Independent review | `opencode-review` | Relevant style, DQ, security, Guide and notebook rules |
| Architecture toolkit | `dlt-annotate-sources` | `dlt-create-ontology`, then `dlt-generate-cdm`, only when explicitly requested |

## Bundled upstream specialist skills

- Seven Altimate dbt workflows: creation, debugging, testing, documentation, migration, refactoring and incremental models.
- `marimo-pair` for explicitly approved live notebook pairing.
- Complete `dagster-expert` with its bundled reference tree.

Generic upstream documents may mention other MCP services or agent roles. Repository instructions and the consolidated Build/Engineer workflow take precedence. MotherDuck remains the only configured MCP.

Use `python .opencode/tools/skills/install_official.py --status` to verify bundled skill presence and `python .opencode/tools/config/list-skills.py` to list local skills. Installer availability does not authorize installation, execution or credential access.
