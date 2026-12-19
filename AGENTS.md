# Fido data platform

Stack: dlt ingestion, dbt Core, DuckDB/MotherDuck, Dagster, Partner API reverse ETL. Existing repository descriptions are context, not proof of current warehouse semantics.

## Path responsibilities

| Area | Paths | Workflow |
|---|---|---|
| Ingestion, ingestion DQ, Dagster, reverse ETL, CI (when present) | ingestion/, partner_api/, .github/ | Build for quick approved edits; Engineer for complex/tracked work |
| dbt, transformation DQ, deterministic SQL/column lineage | transformation/ | Build for quick approved edits; Engineer for complex/tracked work |
| Canonical Guide content/metadata | transformation/guides/ | Engineer within approved scope; publication requires verified project CI |
| Guide deploy scripts / workflow (when present) | transformation/guides/*.sh, .github/workflows/ | Engineer only when explicitly tasked; security review triggered |
| Personal exploratory marimo/Altair workspace | root analysis/ | Build quick path; fully Git-ignored and never staged |
| ADRs and cross-cutting design | documentation/ | Engineer with independent review for complex decisions |
| Independent source review + approved dev verification | current revision and isolated evidence | Engineer coordinates the three named reviewers |

No new top-level pipelines/ tree. Root `analysis/` is a **fully Git-ignored personal workspace**, not a tracked product or dbt's `transformation/analysis/` SQL folder. Do not stage, commit or force-add its contents. `.analysis/` separately holds generated engineering evidence. Git ignore is not a data-security control or backup.

## Agents and permission boundaries

- **Build** (`mistral/mistral-5-nano`) is the default quick primary agent. It can read applicable instructions and load any needed rule or skill, but cannot launch subagents and does not trigger automatic independent review.
- **Engineer** (`mistral/mistral-5-flash`) handles complex or tracked work with the same standard implementation permissions as Build, plus permission to launch `review-glm`, `review-deepseek` and `security-reviewer-mistral-large-4`.
- **Plan** is read-only for project/source files: it permits read-only Git commands and writes only under `~/.opencode/plan/**`. **Ask** is read-only Q&A with edit, shell, execute and subagent actions denied. General and Explore are disabled. Agent choice is a workflow convention, not a security boundary; mandatory review must be enforced through PR/CI controls.
- A user request authorizes only its stated scope. No agent approves work on your behalf, and separately gated query, runtime, notebook, export, deployment and configuration actions still require explicit user approval.
- Production credentials exist only in protected CI. The user provisions a separate dev identity with writes limited to its own dev databases and read-only approved prod shares. Different tokens for the same prod identity do not provide this separation.
- Direct dbt, dbt MCP, altimate-dbt and indirect orchestration/Python execution are denied. Build, Engineer, `review-glm` and `review-deepseek` may request `python .opencode/tools/dbt/run.py ...` only with explicit command approval after the user verifies and enables the dev boundary. Build and Engineer use the implementer actor; those two correctness reviewers use the reviewer actor and separate sessions. `security-reviewer-mistral-large-4` is static-only. A wrapper is not a security sandbox. Never self-enable policy or retrieve prod secrets.
- Altimate remains an on-demand deterministic dependency, not a second agent. Missing native compatibility/artifacts means inconclusive, never invented lineage.
- MotherDuck is the only configured MCP. Use skills plus approved CLIs for dlt/Dagster/dbt/Altimate; do not add other MCP services. Ingestion state is in local dlt working directories or Azure Blob filesystem destination, not MotherDuck system tables. For Azure Container Apps execution use approved Azure CLI logs.
- Before warehouse SQL read relevant Guides and confirm live catalog objects. Metadata reads are allowed; MCP read queries need approval. No MCP warehouse or Guide writes. Separate approved notebook runtime and dev dbt runner are narrow exceptions, not alternate routes for denied actions.
- Guides are Git-authored under transformation/guides/ when present. Publication requires a verified project PR/CI implementation; this checkout has no verified Guide CI, so publication is blocked until you supply and verify it. No agent publishes, deletes, changes remote Guide access, runs guides-push or sync.sh. Never invent Guide UUIDs or alter the supplied source/version convention.
- Outside-project reads and edits require approval through `external_directory: ask`, except for explicitly approved global OpenCode config, agent, command, rule, skill, docs and tools paths. Other external paths, including `service.json`, still require approval or are explicitly denied. Credential files and archives have explicit read denies. These rules do not replace OS isolation.
- No force push, production deployment, secret reads or broad credential access. Read restrictions and shell patterns are not OS isolation. Do not use another agent or tool route to bypass these rules.
- See `.opencode/docs/safety-boundaries.md` for the user/admin actions required beyond configuration.

## Development conventions

Python: NumPy docstrings and type hints, typed collections, functions over classes, `uv` and pytest; no leading `_` on ordinary functions. Canonical generated marimo cell wrappers are excepted; read full Python rules before editing Python.

SQL: 4 spaces; YAML: 2 spaces. No one-letter aliases, no `USING`, qualify join columns, last CTE `final`. No `SELECT *` except staging/mart copies. Model YAML owns column docs and `data_tests:`; `datadictionary.yml` is not canonical.

Layers: `0_sources` YAML -> `1_staging` (`stg_{source}__{entity}`) -> `2_intermediate` (`int_`) -> `3_domain` (`dmn_`) -> `4_presentation` (`prs_`) -> `5_activation` (`act_`) -> `6_access`. Presentation is the reuse layer; activation does not repeat joins.

## Workflow and context

Choose the least-heavy path: quick investigations, local edits and marimo scratch work use Build with concise findings and no automatic review. Complex or tracked work uses Plan as needed, then Engineer implementation and independent review. Promotion from ignored analysis to tracked work explicitly uses the Engineer path. Build results must state when independent review did not run.

For Engineer reviews, launch GLM and DeepSeek in parallel with identical revision-bound briefs and add Mistral Large for security triggers. Do not share findings between reviewers. Record source revision/digest, dataset/target, Guide UUID/external_id where available, evidence paths and blockers. Keep source prepared, static checked, dev-runtime verified, final revision reviewed, deployed and Guide published as separate statuses. Dev success is not prod deployment; source changes invalidate earlier review and targeted follow-up needs approval.

After modeling/DQ work, Engineer checks Guide impact or states no durable context change. Build records evidence-backed candidates for later Engineer review. Preserve the source README's root topic, share URL references, committed IDs and Git SHA external_id; do not introduce per-Guide review.json/evidence.md or private publication defaults.

## Progressive context

Read only applicable files under `.opencode/rules/`: python-style, sql-style, dbt-standards, repo-structure, dlt-workflows, dagster, data-quality, data-access, dbt-execution, altimate-analysis, warehouse-guides, context-handoff, notebooks and data-protection. Load matching skills on demand; do not preload full catalogs or every Guide.

For dbt, read `.opencode/rules/dbt-standards.md` and load one relevant `dbt-*` Altimate skill; preserve the project-specific layers, macros, tests and styles in the rule file. Use ingestion quality skills for ingestion tasks, transformation-quality for transformation tasks, and motherduck-explore-data/marimo-build-notebook for analysis. Reviewers receive evidence pointers, not full catalogs or transcripts. Use marimo for substantive analysis and Altair for every chart with the duckdb python API as the data wrangling tool.

The seven Altimate dbt skills, marimo-pair and the **complete** Dagster `dagster-expert` (173 supporting references) are bundled in `.opencode/skills/`. `dagster-repo-structure` remains the project-specific guidance. Do not use Dagster MCP mentioned by generic upstream documents; MotherDuck is the only MCP, and execution requires the documented approvals. Skills are tool instructions, not permission to execute; all production/dbt/notebook/Guide safety restrictions apply. Use `python .opencode/tools/skills/install_official.py --status` to verify availability.
