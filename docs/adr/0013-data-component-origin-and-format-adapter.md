# 0013. A data component has an origin and a format adapter (no adapter chaining)

**Status:** accepted
**Invariant:** I5 — an `AIComponent` column + migration (the domain is the model layer); no invariant
waived. Amends [ADR 0012](0012-drop-resource-component-type.md) decision 2 (a remote reference is a
**data adapter**) and [ADR 0011](0011-trim-the-standard-adapter-library.md) (the standard data library
is the **format** adapters only).
**Owner:** AISC project owner
**Date:** 2026-12-04

## Context

ADR 0012 modelled a remote model/dataset as a plugin-shipped `remote` data adapter that both fetched
the bytes and delegated to a format adapter (`csv`/`onnx`/…). That conflates two independent facts —
*where the bytes come from* (**origin**) and *how the bytes are read* (**format**) — and produces
adapter chaining: two adapters for one input, a bespoke descriptor shape (`json_value`/`token_env`)
and a duplicated UI form. Endpoints already model the same "fetch bytes from a URL with a key"
concern with `url` + `secret_key` (the component's key in the project secret store).

## Decision

1. **`AIComponent` gains `source`** (`upload` | `url`). An `upload` keeps its stored artifact
   (`data`); a `url` origin carries `url`, an optional `secret_key` (the bearer token in the project
   secret store) and `format`. The origin is independent of the format adapter. This unifies a data
   component's remote origin with an endpoint's `url` + `secret_key`.
2. **The plugin-shipped `remote` adapter is removed.** The worker **materialises** the origin: an
   upload carries its dispatched bytes; a `url` origin is downloaded to the input file (named
   `<name>.<format>`) with an optional bearer token, decrypted at the point of use. The **one**
   format adapter then reads the file. The plugin only ever sees a file.
3. **`format` is a real format** (`csv`/`tsv`/`parquet`/`onnx`/`arrow`/…), never `hf`/`url`. The
   `adapter` column is the optional **format-adapter override**, never `"remote"`.
4. **`slot_fit` / `compat.data_fits` / `resolve_data_adapter` are unchanged**: they resolve from
   `format` (+ optional `adapter`) and ignore origin.
5. **Datashape derivation uses the same materialise + format-adapter path** on the worker, so a
   `url` data shape works for any format.
6. **The UI** offers an origin toggle on the ordinary Dataset/Model entries, a URL field + optional
   token, a Format select (defaulted from the URL extension) and an optional Hugging Face URL helper
   (a resolve URL, not a separate origin).

Migration `aisc_backend/migrations/0048_add_component_source.py` adds the column and converts
existing references: `source=url`, the descriptor's URL moved into `url` (a HF `repo_id` + `filename`
becomes the resolve URL), `secret_key` from `token_env`, `format` from the filename/URL extension,
`adapter`/`adapter_config`/`json_value` cleared.

## Consequences

- **Cost:** one backend column + migration; a worker materialise helper; `remote_adapter.py` removed
  from `aisc-plugin-example` (a custom **format** adapter, e.g. `arrow`, shows origin-independence);
  the webapp origin form. Owner: AISC project owner.
- **Guard:** none added to `tests/architecture` (no checker per concern). Behavioural tests cover the
  materialise step (with/without token, I2), the migration and datashape-from-url.
- **No invariant changes beyond the I5 model addition.** I1 holds (the worker fetches the assessed
  target; the run still ends with the platform down); I2/I7 hold (the token is decrypted at the point
  of use, never written to the input file, logged, or handed to the plugin); ADAPTER_ABI_VERSION stays
  `"2"` (the adapter ABI has no notion of origin).
- **Removal condition:** revisit if a source needs a transform before the format adapter — model that
  as a distinct, documented step; it is still not adapter chaining.
