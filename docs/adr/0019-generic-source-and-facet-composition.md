# 0019. Generic source + facet composition (the compatibility model)

**Status:** accepted
**Invariant:** I3 — one implementation per concern; **no invariant waived**. Completes
[0016](0016-two-columns-source-and-facet.md) and [0018](0018-one-url-source.md) in the UI.
**Owner:** AISC project owner
**Date:** 2026-12-08

## Context

ADR 0016 made a component a **source + a facet** and ADR 0018 gave a source a set of **yields**
(`"bytes"` and/or `"address"`). The webapp, however, still split the form by a **shortcut**: a data
shortcut picked a reader on the right, an endpoint shortcut a translator, and "Custom adapter…" was
translator-only — so a **custom data reader** could only be reached through "Dataset" + a file whose
format it reads. The two columns' relationship (what a source produces, what a facet consumes) was
invisible, and a single-source endpoint still showed a one-item dropdown.

## Decision

1. **A facet consumes a kind, derived from its role.** A **reader** consumes `"bytes"`; a
   **translator** consumes `"address"`. This is derived from the role, not a new field: it needs no
   ABI change.
2. **A facet is compatible with a source iff `source.yields` contains the facet's consumed kind.**
   A bytes source feeds readers; an address source feeds translators; the `url` source (which yields
   **both**) feeds either.
3. **Generic composition is the "Custom adapter…" shortcut only.** This shortcut composes **any**
   source + any compatible facet: the left column is the source (the compatible sources); the right
   column offers the **compatible facets** and the **component type is derived from the chosen facet**
   (a reader → dataset/model by `produces`; a translator → endpoint); when the source feeds both, a
   small **Reader/Translator** toggle picks the facet. The **standard shortcuts stay restricted
   presets** that fill and fix both columns: **Dataset/Model** → the fixed `upload` source + the
   format's readers (the existing override); **LLM/Agent/REST** → the read-only `url` source + their
   **fixed** translator. They show **no** source pick, **no** toggle and **no** "any reader/translator"
   freedom.
4. **One compatible source is shown read-only.** When only one source fits the facet (the endpoint's
   `url`, or a shortcut's fixed source), it is rendered as text, not a one-item dropdown.
5. **The generic reader select lists every reader** — a custom (plugin-shipped) reader is reachable
   from the one form; a standard shortcut's reader select lists only the format's readers.
6. **The produced/consumed kinds are surfaced.** The source shows "Yields: …"; the facet shows
   "Consumes: …".

## Consequences

- **Cost:** webapp-only. The source and translator share one **source draft** (the endpoint's url/key
  move from the translator draft to the source draft), so the endpoint payload reads the address/key
  from the source. No ABI, backend, or migration change.
- **Back-compat:** the Edit form keeps the stored component's facet (endpoint → translator, else
  reader); a source that is not in the catalogue stays selectable.
- **Guard:** none new. Covered by the webapp tests (the generic toggle only on Custom; standard
  shortcuts restricted — a fixed source, no toggle, no Adapter picker; the endpoint source read-only;
  Yields/Consumes labels; a custom reader reachable from Custom).
- **Cross-links:** [0014](0014-source-is-an-adapter-kind.md),
  [0016](0016-two-columns-source-and-facet.md), [0018](0018-one-url-source.md).
- **Removal condition:** revisit if a facet ever consumes **both** kinds (then the compatibility test
  becomes a set intersection rather than membership — it already is one on the source side).

## Addendum (2026-12-09) — one URL reachability test + guardrails

`/projects/{pid}/sources/validate` now answers a neutral **reachability** question (plus a derived
`kind`: `file` | `endpoint` | `unknown`, and an optional `content_type`) so the UI need not guess. In
the form:

- The check runs for **both** facets, gated on a URL source (skipped for `upload`), with an explicit
  **Test** button next to the URL field (one path, one result) — "Reachable" / "Not reachable", with
  the file wording kept for a reader.
- **Guardrails:** a file address (kind `file` / a path format) with a **translator**, or a live
  endpoint (kind `endpoint`) with an explicit format **reader**, is a **definite mismatch** (blocks
  Add/Save); with no explicit reader it is a **warning**. An unreachable address is a warning (it does
  not block on its own). A basic `http(s)://` shape check catches a typo. The guardrail is inert for
  `upload` and before the check has run.
- The `Save as secret` button saves the draft it is **next to** (a reader/translator secret like
  `kaggle`'s is saved from its own draft, not the source's).

