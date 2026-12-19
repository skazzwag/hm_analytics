# Guide workflow and verification status

The supplied README in `reference/motherduck-guides-readme.md` is design context, not proof of a live implementation. It does not overwrite real `transformation/guides/` files, the Makefile or CI workflows.

## Canonical layout and versions

When present, use `transformation/guides/warehouse-overview/` for the empty-topic root Guide and `transformation/guides/<database>/<slug>/` for domain Guides. Each canonical Guide normally has `guide.md` and `guide.metadata.json`. Topics use hyphens, catalog references use the README's `md:_share/...` URL form, and new domain Guides use organization access when supported. Preserve IDs and existing metadata shape; do not invent a parallel version or approval-file format.

## Current checkout evidence (2026-12-19)

Inspection found only `transformation/guides/warehouse-overview/guide.md` and `.gitkeep`, no `.github/` directory, and no Guide targets in the Makefile. Guide validation, publication and reconciliation are therefore **unverified and blocked** until you supply and inspect the actual implementation. Do not claim that PR validation or main-branch publication exists in this checkout.

## Workflow responsibilities

Build records evidence-backed candidates in Git-ignored `analysis/context-candidates/`; those files are not PR or CI input. Engineer evaluates candidates and edits canonical content only within approved scope, or reports no durable context change. `review-glm` and `review-deepseek` check factual/source/deployment consistency; `security-reviewer-mistral-large-4` checks access, sharing and personal-data risk. No agent calls remote create/update/delete, `make guides-push` or `sync.sh`. `/guide-publish` only reports a handoff and performs no publication.

## Operational gates for you to verify

1. Inspect actual metadata, Makefile targets, `validate.sh`, `sync.sh` and workflow files against the supplied README.
2. Determine how first-publish UUIDs return to committed Git metadata before another publish; never fabricate IDs or assume an ephemeral runner writes back.
3. Inventory existing organization Guides on managed topics before reconciliation and inspect exact topic matching in the real sync code.
4. Ensure Guide wording cannot describe a model fix as live before the dbt production deployment.
5. Pin and review CLI behavior and test validation/deletion/reconciliation with an approved test identity before production use.

## Historical migration note

Earlier provisional `documentation/warehouse-guides/` and `tools/guides/` examples should be removed only after reviewing local edits and preserving real content. Historical removal instructions do not describe the current Build/Engineer setup.
