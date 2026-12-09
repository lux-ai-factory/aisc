# 0016. The two-column model: a component composes a source and a facet (a reader or a translator)

**Status:** accepted
**Invariant:** I3 — one implementation per concern; **no invariant waived**. Generalizes
[0015](0015-the-adapter-model.md) (which described the data composition only) and restates
[0009](0009-components-adapters-and-the-run-door.md), [0013](0013-data-component-origin-and-format-adapter.md)
and [0014](0014-source-is-an-adapter-kind.md) as one model. The code columns are unchanged; this is a
presentation + derivation rule on top of them.
**Owner:** AISC project owner
**Date:** 2026-12-07

## Context

The component form still makes the user pick a **component Type** (dataset / model / endpoint / …) and
then fill a form that *implies* a second choice: for a dataset/model a **source + reader**, for an
endpoint a **url + endpoint adapter**. So the same two-part composition is expressed two ways, the user
picks a type the platform could derive, and the endpoint case looks unrelated to the data case even
though it is the same shape (pick where it is reached, pick what turns it into something a plugin can
use).

ADR 0014/0015 already gave the data case a **source** (origin) + a **reader** (format). The endpoint
case is a source (a **live address**) + an **endpoint adapter** — the *same* two columns with a
different facet.

## Decision

A component composes **two columns**:

1. **Source** — how the resource is reached: an uploaded file, an HTTP(S) URL, a plugin's downloader
   (`upload`/`http`/`huggingface`), or a **custom address** string for a non-URL protocol. A source
   yields either **bytes** (→ a reader) or a **live address** (→ a translator); a plain URL/address
   source can feed **both**.
2. **Facet** — what turns the source into something a plugin can use:
   - a **reader** (the `data` adapter kind: `csv`/`tsv`/`parquet`/`onnx`/`arrow`/…) for **bytes**; or
   - a **translator** (the `endpoint` adapter kind: `openai`/`a2a`/`rest`/…) for a **live address**.

The **facet's kind decides the component's type**:

- **reader → a data component.** Its `produces` decides **dataset vs model** (a reader that produces a
  model value type such as `onnx-session` is a model; otherwise a dataset). The type is **derived** in
  the form — there is no legacy dataset/model pick.
- **translator → an endpoint.**

The **stored `component_type` is kept** (it is what `slot_fit`, the storage container and the worker
branch on); it is the *derived* value, written once at create/edit, not a user choice.

Other rules:

- **An adapter may fill one or both columns.** Most custom **readers** leave the source blank (the
  component's `upload`/`url` source feeds them); a custom **endpoint** usually defines both sides
  (a translator and the address it speaks to). A plugin may ship either or both.
- **The reader is chosen by the file format** (auto-picked; overridable when several readers match).
  **The translator is chosen by the target protocol.**
- The **predefined types** (LLM / Agent / REST / Dataset / Model file) become **shortcuts** that
  pre-fill both columns; they are a starting point, not a mode.

### Naming: "Translator" in the UI, `endpoint` in code

The user-facing name for the endpoint facet is **Translator** (a facet that translates a target's
protocol into the face a plugin speaks). The **code keeps the `endpoint` kind/role** — the ABI type
(`EndpointAdapter`), the plugin manifest (`kind: "endpoint"`), the `AIComponentType.ENDPOINT` column
value, the run door and many tests all say `endpoint`. Renaming the code would churn the plugin ABI
for no functional gain and break every shipped plugin manifest; the UI maps `endpoint → "Translator"`
in one place.

**Tradeoff:** a deliberate vocabulary split (users say *Translator*; developers and plugin authors say
`endpoint`). It is contained by `docs/adapter-model.md` and a single label map in the webapp; the
alternative — a cross-cutting rename of a published ABI — is not worth it.

## Consequences

- **Cost:** the component form becomes a two-column **source | facet** layout with a derived type; the
  presets become shortcuts over it. No new service, table or column — `source`/`source_config`/
  `format`/`adapter`/`url`/`protocol` still hold the same data.
- **Stored type:** `AIComponent.component_type` stays and is derived at create/edit (reader → data via
  `produces`; translator → endpoint). `slot_fit` is unchanged (it branches on the stored type, exactly
  as today).
- **Guard:** none new. Behaviour is covered by the webapp form tests and the existing slot-fit tests.
- **Cross-links:** [0009](0009-components-adapters-and-the-run-door.md) (ABI + run door),
  [0013](0013-data-component-origin-and-format-adapter.md) (origin + format),
  [0014](0014-source-is-an-adapter-kind.md) (a source is an adapter kind),
  [0015](0015-the-adapter-model.md) (one ABI, three roles), [`docs/adapter-model.md`](../adapter-model.md).
- **Removal condition:** revisit if a component genuinely needs a third column (a fourth facet role) or
  if the derived type proves insufficient for `slot_fit`.
