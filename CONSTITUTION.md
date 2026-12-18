# memondemand — Constitution

> The non-negotiable rules. Every RFC, spec and pull request is checked against this. If a
> change conflicts with it, stop and say so — amend it deliberately instead of working around it.
> Keep it short: a rule that cannot be checked is a wish.

**Version:** 1.1.0 · **Ratified:** 2026-12-17 · **Amended:** 2026-12-18

## Principles
1. Use evidence retrieval as the primary measure of quality.
2. Freeze inputs and settings when comparing one component. Record revisions and seeds so a run can be repeated.

## Guardrails (things that must never happen)
- Run queries with local CPU inference. Document indexing may run on a GPU; CPU indexing must remain supported for self-hosting. A run records its host, weights and environment. Use models with verified licenses that allow commercial use and redistribution of weights and outputs.
- Every retrieved evidence unit must identify its source, span, and version hash.

## Quality gates (what "done" means)
- Report measured quality and latency, estimated cost, and which pass criteria were verified for each measured stage.
- Verify that every returned citation resolves to the correct source span and version. Keep test questions separate from tuning.

## Amendments
- 1.1.0, 2026-12-18 (RFC-0006, Hemanth): document indexing may run on a GPU; queries stay on CPU, and CPU indexing must remain supported for self-hosting.
