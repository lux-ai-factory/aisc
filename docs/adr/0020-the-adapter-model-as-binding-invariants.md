# 0020. The adapter model as binding invariants (I12, I13)

**Status:** accepted
**Invariant:** adds **I12** and **I13** (no existing invariant waived). Consolidates
[0009](0009-components-adapters-and-the-run-door.md)–[0019](0019-generic-source-and-facet-composition.md)
into two numbered rules.
**Owner:** AISC project owner
**Date:** 2026-12-09

## Context

ADRs 0009–0019 converged on one extension point — the **adapter ABI** — and one composition rule: a
component is a **source plus a facet**, and a facet fits a source by the kind it consumes. That model
lived only in the sequence of ADRs and in [`docs/adapter-model.md`](../adapter-model.md); it was not a
numbered invariant in [`ARCHITECTURE.md`](../../ARCHITECTURE.md), so nothing in the binding list said
"one extension point" or "no adapter chaining".

This matters because the failure it guards against is a **second path** to the same job: a plugin that
reaches a target through its own client instead of declaring an adapter, or a component that chains two
sources or two facets. Each is a second model to keep in step (I3) and a second place to fix the same
bug.

## Decision

Promote the model to two binding invariants, recorded in full in
[`ARCHITECTURE.md`](../../ARCHITECTURE.md):

1. **I12 — One extension point: the adapter ABI; adapters are not plugins.** The adapter ABI is the one
   pluggable mechanism for reaching an origin, a format or a live service, with three roles: a **source**
   (fetches bytes or holds a live address), a **reader** (the `data` kind — parses bytes for a file
   format), and a **translator** (shown to users as an **endpoint** — talks to a live service). New
   integration work MUST be a new adapter, or a new role on an existing adapter — never a parallel path.
   An evaluation plugin MAY ship adapters, but a plugin is not itself an integration point.
2. **I13 — A component is a source plus a facet, and a facet fits a source by kind.** A component MUST
   compose exactly one source and one facet — a reader (bytes → a value) or a translator (a live address
   → an endpoint) — with no adapter chaining. A facet consumes a kind; a source declares what it yields;
   a facet fits a source iff the source yields the kind the facet consumes. The component's type derives
   from the facet's produced kind; the stored `component_type` is kept only for slot-fit. Origin and
   format are orthogonal; the `url` source yields both, so it feeds a reader or a translator, and the
   reachability/kind check (ADR 0019) guards a file/live-service mismatch.

## Consequences

- **Cost:** none new. The invariants describe the model the code already implements; they add a review
  checkpoint, not a moving part.
- **Guard:** none new and none mandatory. [I12/I13 are listed as **candidate** checks in
  ARCHITECTURE.md and `tests/architecture/README.md](../tests/architecture/README.md)] — no second
  adapter registry (I12); no component with two sources or two facets, and no facet paired with a source
  that does not yield its consumed kind (I13). They are not required checkers.
- **Cross-links:** [0009](0009-components-adapters-and-the-run-door.md),
  [0015](0015-the-adapter-model.md), [0016](0016-two-columns-source-and-facet.md),
  [0017](0017-an-endpoint-is-an-address-source-and-a-translator.md),
  [0018](0018-one-url-source.md), [0019](0019-generic-source-and-facet-composition.md).
- **Removal condition:** revisit if a future ABI change makes a second extension point necessary; that
  change would itself require an ADR superseding this one.
