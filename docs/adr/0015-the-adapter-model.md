# 0015. The adapter model: one ABI, three roles; a data component composes a source and a reader

**Status:** accepted
**Invariant:** I3 — one implementation per concern; **no invariant waived**. This ADR states the model
the adapter decisions have converged on; it consolidates [0009](0009-components-adapters-and-the-run-door.md),
[0011](0011-trim-the-standard-adapter-library.md), [0012](0012-drop-resource-component-type.md),
[0013](0013-data-component-origin-and-format-adapter.md) and [0014](0014-source-is-an-adapter-kind.md)
and is descriptive of the code, not a change to it.
**Owner:** AISC project owner
**Date:** 2026-12-07

## Context

The adapter mechanism grew across several decisions: one adapter contract
(`aisc_plugin_interface.adapters`, ADR 0009), adapter-declared input forms (ADR 0010), a trimmed
standard library (ADR 0011), the removal of `resource` (ADR 0012), a data component with an origin and
a format adapter (ADR 0013), and the origin itself as an adapter kind — a **source** (ADR 0014). Each
decision is locally clear, but the *shape* they add up to is not stated in one place, so it is easy to
re-introduce a second mechanism (a "source plugin system", adapter chaining, a format the user picks
by hand, a source that needs to know if the component is a model — as a form field).

This ADR states the model once, as a small set of rules. It is the reference for reviews of anything
that touches adapters, sources, readers or the component form.

## Decision

We adopt **one adapter ABI with three roles** and a **source + reader composition** for data
components. The model rules:

1. **One extension point.** The adapter ABI is the *only* pluggable mechanism, with roles
   **`source`** (fetches bytes), **`reader`** (the `data` kind: parses bytes) and **`endpoint`**
   (talks to a live service). There is **no separate source plugin system**; a source is discovered,
   catalogued and rendered exactly like a data/endpoint adapter (ADR 0014).
2. **A data component composes a source + a reader.** The **source** is its origin (where bytes come
   from); the **reader** is its format (how bytes are read). **Origin and format are orthogonal**: a
   source never parses and a reader never fetches.
3. **The reader is chosen by the file format** — auto-picked from the installed readers, and
   overridable when several readers read the same format. The **source is chosen by the component's
   origin**.
4. **An uploaded file is just another origin.** The worker always **materialises** bytes (an upload
   from object storage, an HTTP(S) download, a plugin's own downloader), then runs the reader; a plugin
   only ever sees a file or bytes, never an origin.
5. **A source may need component context.** The component's **Type** (`dataset`/`model`) is passed to
   the source as **context** (e.g. Hugging Face's `datasets/…` vs a model repo) — derived from the
   component, never a user-entered source field, and never a reason to add a second origin column.
6. **No adapter chaining.** A source does **not** call a reader; the *component* composes them. One
   source and one reader per data component is the contract.
7. **Evaluation plugins are a separate concept.** A plugin is evaluation logic; it may *ship* adapters,
   but an adapter is not a plugin and a plugin is not an adapter.
8. **Endpoints are live; data is materialised once.** An endpoint talks to its target during the run,
   behind the run door (ADR 0009); a data source is materialised once, before the run, and the reader
   runs on those bytes.
9. **Secrets stay at the point of use.** A source's token lives in the project secret store and is
   decrypted only at the point of use; it is never stored in the descriptor, returned by the API, or
   handed to a plugin (I2/I7).

`docs/adapter-model.md` states these crisply for contributors. They are **model-level** rules, not new
numbered `I<n>` invariants; `ARCHITECTURE.md` carries a scoped section that points at this ADR.

## Consequences

- **Cost:** none structural — this records the mechanism that already exists. It is a reference to link
  from reviews and from the adapter UI, and the place to reject the next "second mechanism" proposal.
- **Guard:** no new `tests/architecture/` check. The adapter-catalogue and composition behaviour is
  covered by the plugin-interface, plugin-manager, backend, eval and webapp tests (ADRs 0009–0014).
  I3 already covers the "one implementation per concern" part.
- **Cross-links:** [0009](0009-components-adapters-and-the-run-door.md) (the ABI and the run door),
  [0011](0011-trim-the-standard-adapter-library.md) (the standard library),
  [0012](0012-drop-resource-component-type.md) (no `resource` component),
  [0013](0013-data-component-origin-and-format-adapter.md) (origin + format),
  [0014](0014-source-is-an-adapter-kind.md) (a source is an adapter kind).
- **Removal condition:** revisit only if an adapter must compose with another adapter (that is
  chaining, rule 6) or if a source genuinely cannot be expressed as "fetch bytes, then read them".
