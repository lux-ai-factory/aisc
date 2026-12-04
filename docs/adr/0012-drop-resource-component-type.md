# 0012. Drop the `resource` component type; remote references are a data adapter

**Status:** accepted
**Invariant:** I5 — the domain is the model layer (an `AIComponent` model/migration change); no
invariant is waived.
**Owner:** AISC project owner
**Date:** 2026-12-04

## Context

ADR 0009 gave `AIComponent` a `resource` kind: a "generic reference" that carried an opaque
`json_value` value and, at run time, was handed to the plugin as parsed JSON (`slot_fit` returned
`"resource" in accepts`; the worker wrote the value as a JSON input). In practice it is a second way
to say "a value a plugin consumes" that overlaps the data-adapter mechanism: a plugin slot declares
the value types it accepts, and a **data adapter** produces one of them from a source. A `resource`
component had no adapter, no file and no fetch step — it was just a typed blob.

At the same time, a reference model/dataset (`format` `hf`/`url`, the descriptor in `json_value`) was
left without an adapter when ADR 0011 removed the plugin examples `hf-onnx`/`download-onnx`, so the
"Model from a URL / Hugging Face" option created a component that could not be bound. The fix belongs
in the same place as every other source-to-value conversion: a data adapter.

## Decision

1. **Remove the `resource` component type.** `AIComponentType.RESOURCE` is deleted; the choices are
   `dataset`, `model`, `datashape`, `endpoint`. The `slot_fit` resource special-case, the eval
   worker's `resource` `input_kinds` handling and the webapp's Resource option/field are removed.
   `datashape` is kept (it carries a derived document and is a real component kind).
   A migration (`aisc_backend/migrations/0047_remove_component_resource.py`) alters the choices and
   deletes any `resource` rows (and the PROTECTed evaluation inputs that reference them); mainline
   installations have none.
2. **A remote model/dataset reference is a data-adapter concern.** The `format` (`hf`/`url`) and the
   descriptor in `json_value` are unchanged; a plugin-shipped **`remote`** data adapter
   (`reads = ("hf", "url")`, `produces = ("onnx-session", "table", "records")`, an optional
   `token_env`) reads the descriptor and produces the value the slot accepts. `slot_fit` /
   `resolve_data_adapter` already resolve a plugin-shipped adapter by its `reads`, so no core change
   is needed beyond the type removal; the sibling `aisc-plugin-example` ships the adapter.
3. **The plugin input vocabulary is unchanged.** `InputType.RESOURCE` stays a value type a slot may
   accept; with no `resource` component, such a slot is filled by a data adapter that produces
   `resource` (or not at all). Removing the component kind does not remove the value type.

## Consequences

- **Cost:** one backend model/migration change, the `slot_fit` and eval branches removed, the webapp
  option/field removed, and tests/migration notes updated. Owner: AISC project owner.
- **Guard:** none added to `tests/architecture` (no checker per concern). Behavioural tests cover the
  removed choices and the reference-adapter resolution.
- **Removal condition:** revisit if a plugin needs to pass an opaque value that no adapter can
  produce and no file/endpoint can carry — model it as a data adapter (a `reads`/`produces` pair)
  first; re-add a component kind only with a new ADR.
