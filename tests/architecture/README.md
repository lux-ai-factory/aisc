# Architectural regression checks

**Architecture is primarily agent instructions and human review.** These small pytest checks catch
concrete repeatable mistakes; a green result does not prove the architecture is correct. There is no
requirement for one script per invariant or an up-front import-linter project.

Read [`AGENTS.md`](../../AGENTS.md), [`ARCHITECTURE.md`](../../ARCHITECTURE.md), and the ADRs that record
the exceptions in [`docs/adr/`](../../docs/adr/).

```bash
uv run --no-project --with pytest python -m pytest tests/architecture -q -rxX
```

## What the suite checks

- Required Python source trees exist, so missing submodules do not silently pass.
- The plugin interface and eval worker do not import backend internals.
- Named backend-fetch calls in worker task functions.
- Deployment-contract files and duplicate project-DB modules.
- A heuristic for full domain stacks (frontend + API + migrations).
- Step-container names in top-level compose files.

### Candidates

Two adapter-model rules (I12, I13 — see [ADR 0020](../../docs/adr/0020-the-adapter-model-as-binding-invariants.md))
are recorded as **candidate** checks, not required checkers:

- **I12** — no second adapter registry/mechanism appears.
- **I13** — no component with two sources or two facets, and no facet paired with a source that does not
  yield its consumed kind.

## Baselines, not blanket expected failures

Each check lists its known findings as an itemised baseline. **New findings fail before existing findings
are allowed.** A cleared baseline passes automatically; remove retired entries as its work lands. Baselines
cannot grow without a reviewed decision.

The helpers do not detect arbitrary renamed networking, dynamic imports, semantic duplication or all
domain layouts. For example, a partial-stack domain module does not match the layout heuristic. Review
still covers these. The suite intentionally does not count Redis instances: Superset's isolated cache is
required by the current trust boundary.

## Behavioural evidence

Add checks with the feature that owns them: upgrade and clean install; ORM tenant read/write,
related-object and download isolation; the same app graph across flags; immutable published versions and
reopen/history behaviour; one audit writer; core evaluation with the optional domains absent; reporting
with real PDF/Word outputs and version/evidence provenance. PostgreSQL RLS is not required.

Keep real execution smoke tests for functional parity. Backend-down completion, run-local doors, plugin
environment/credential isolation and worker-crash recovery are open work (ADR 0003). Worker-wide secrets
in plugin children are a closed gate: the child environment uses a narrow allowlist. Outbound paths
require scrub checks. Do not assert lossless audit delivery: the immudb writer is best-effort.

Run the small suite in CI. Use appropriate frontend tools/review for TypeScript dependencies; Python
import checks do not cover them.
