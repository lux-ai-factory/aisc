# 0014. A source is an adapter kind; a data component composes a source and a reader

**Status:** accepted
**Invariant:** I5 — an `AIComponent` column + migration; no invariant waived. Amends
[ADR 0013](0013-data-component-origin-and-format-adapter.md) (the origin was fixed at `{upload, url}`).
**Owner:** AISC project owner
**Date:** 2026-12-04

## Context

ADR 0013 gave a data component an **origin** (`upload`|`url`) and a **reader** (format adapter), and the
worker materialises the origin. But the origin was a fixed two-value choice, so a new origin (a
**Hugging Face** download via `huggingface_hub`, an S3/GCS object, …) had no extension point. A
separate "source plugin system" was rejected: the platform already has one adapter mechanism (kinds
`data` and `endpoint`), one catalogue, one discovery, one form mechanism (`AdapterInput`/`Adapter.inputs`).

## Decision

1. **A source is a third adapter kind.** `SourceAdapter` (in
   `aisc_plugin_interface.adapters.source`) has `id`/`label`, a pydantic `Config` (the descriptor), the
   `Inputs`/`inputs()` form (reusing `AdapterInput`/`InputWidget`/`InputTarget`, so the existing webapp
   widget registry renders it), and `fetch(descriptor, secret, *, context=None) -> bytes | Path`. It is
   discovered, catalogued and loaded exactly like a data/endpoint adapter — **no second adapter system**.
2. **Built-in sources:** `upload` (the platform-stored artifact; its bytes are dispatched, so the
   worker resolves it without `fetch`) and `http` (the old `url` origin: a download with an optional
   bearer token). A plugin may ship more (e.g. a sibling `huggingface` source using `hf_hub_download`).
3. **A data component composes a source and a reader.** `AIComponent.source` is a **source-adapter id**
   (default `upload`); `source_config` is its descriptor (JSON); `adapter` is the optional **reader**
   override; `format` is the real format; `secret_key` is the token. The **reader is auto-picked** from
   the installed data adapters by `format` (overridable) — the existing format→adapter rule. The webapp
   derives the format from the descriptor's filename/URL and auto-selects the reader; the manual Format
   and reader selects live under an **Advanced** disclosure (the ambiguous case).
4. **`SourceAdapter.url_for(descriptor, *, context=None) -> str | None`** is an optional, UI-only hook: the direct file
   URL when the source maps to one (`http` → its `url`; a plugin source → e.g. the Hub `resolve` URL),
   else `None` (`upload`). The backend endpoint `POST /projects/{pid}/sources/validate` resolves the
   source adapter (builtin, then shipped), calls `url_for`, and does an `httpx.head` with the token
   decrypted only there, returning `{exists, status, format, error}`. The webapp calls it on blur and
   shows a check/error. The token is never logged, returned, or stored (I2/I7); `url_for` never fetches.
   Both hooks take a keyword **`context: SourceContext | None`** (default `None`): the component's
   **Type** (`dataset`/`model`) and format, so a source that maps to a namespaced location (e.g. Hugging
   Face's `datasets/…`) builds the right target. The Type is context, never a source field; the built-in
   sources ignore it. The worker passes it in `references.materialise` (and the datashape path), the
   backend validate endpoint passes it to `url_for`.
5. **`get_evaluation_inputs`** passes the source id, `source_config`, the source adapter's
   module/class (for a plugin-shipped source) and the encrypted token; the worker's
   `references.materialise` resolves the source adapter (builtin first, then shipped), decrypts the
   token at the point of use, and calls `fetch`. The reader then runs unchanged.
6. **`slot_fit` / `compat.data_fits` / `resolve_data_adapter` are unchanged** (reader chosen by
   `format`; the source is orthogonal). `/adapters` exposes the source kind (the plugin-manager emits
   `kind="source"`).

Migration `aisc_backend/migrations/0049_source_adapter_kind.py` widens `source` to a `CharField` and
adds `source_config`; an existing `url` origin becomes `source="http"` with
`source_config={"url": …}`; an `upload` origin is unchanged.

**Versioning.** Adding a kind widens the adapter contract but changes no existing kind, so
`ADAPTER_ABI_VERSION` stays **`"2"`**; `aisc-plugin-interface` gets a **minor** (`0.7.0`) and
`aisc-plugin-manager` a minor (`0.5.0`) for source discovery/manifest emission.

## Consequences

- **Cost:** one plugin-interface base + two built-in sources; plugin-manager source discovery and
  manifest kind; a component column (`source_config`) + widened `source` + migration; the webapp source
  picker (reusing the declared-input renderer); a new ADR. Owner: AISC project owner.
- **Guard:** none added to `tests/architecture`. Behavioural tests cover the source manifest kind, the
  materialise path (`upload` + `http` with/without token, I2) and `source`/`source_config`.
- **I1/I2/I7 unchanged:** the worker fetches the assessed target (the run still ends with the platform
  down); the token is decrypted at the point of use, never stored in `source_config`, logged, or handed
  to the plugin; `source_config` holds no secret.
- **Removal condition:** revisit if a source needs to compose with another (that is adapter chaining);
  a single `fetch` per component is the contract.
