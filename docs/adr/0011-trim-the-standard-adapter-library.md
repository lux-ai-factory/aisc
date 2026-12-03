# 0011. Trim the standard adapter library

**Status:** accepted
**Invariant:** none changed. Amends [ADR 0009](0009-components-adapters-and-the-run-door.md) decision 2
(the standard adapter list) and [ADR 0010](0010-adapter-declared-inputs.md) decision 2 (the built-in
inputs). The adapter mechanism, the run door and I2/I7 are untouched.
**Owner:** AISC project owner (implementation owners per phase)
**Date:** 2026-12-03

## Context

ADR 0009 shipped a broad "standard library": data adapters `csv, tsv, parquet, jsonl, json, onnx,
file` and endpoint adapters `openai, oip, rest, a2a`. In use, the catalogue is the main source of UI
confusion: the Add-component form offers every adapter and protocol, so a standard task (reach an
OpenAI-compatible chat endpoint; upload a CSV) reads like a developer tool. Several entries are
near-duplicates for the common case (`json`/`jsonl` vs `csv`/`parquet`; `file` as a `*` catch-all;
`oip` for one protocol), and the plugin-shipped examples (`agent-poll`, `dev-targets-chat`,
`download-onnx`, `hf-onnx`, `long-csv`) blur "standard" and "example". The user asked for the
fewest options that still cover every dev-targets group, with complexity only in custom adapters.

## Decision

1. **The standard library is exactly:** data `csv, tsv, parquet, onnx`; endpoint `openai, a2a,
   rest`. Everything else is removed from `BUILTIN_DATA_ADAPTERS` / `BUILTIN_ENDPOINT_ADAPTERS`.
2. **`oip` is not deleted from the product.** It moves to the sibling `aisc-plugin-example` as a
   **custom** adapter, keeping the id `oip`, so stored components still resolve and the KServe/EP-04
   path is unchanged. `agent-poll` and `dev-targets-chat` are likewise custom examples in
   `aisc-plugin-example`; `download-onnx`, `hf-onnx`, `long-csv` are removed.
3. **A raw `file` slot is a core passthrough, not an adapter.** A data component whose format has no
   adapter fits a slot that accepts `file` with no adapter id, and the run hands the plugin the raw
   bytes (`apps/eval` `plugin_runtime`). A slot that does not accept `file` and whose format has no
   adapter fails with a clear, user-visible error at evaluation-create, not a silent raw fallback.
4. **No data migration for `oip`** (same id, now plugin-shipped). A migration clears the other removed
   ids so the format-driven auto rule applies (`long-csv` → `csv`); see
   `aisc_backend/migrations/0046_clear_removed_adapter_ids.py`.
5. **The `model-api` preset is removed** (it pointed at `oip`). `llm`, `agent`, `dataset` and
   `model-file` stay.
6. **No ABI-shape change:** `ADAPTER_ABI_VERSION` stays `"2"`. This is a catalogue change, so
   `aisc-plugin-interface` gets a minor release (`0.6.0`).

The removed protocols/formats stay **registered** (`registry.py`): a custom adapter may still speak
`oip-v2` or read `json`/`jsonl`. Only the shipped adapters are trimmed.

## Consequences

- **Cost:** a `aisc-plugin-interface` minor release and the removal of five built-in adapters; the
  sibling plugins repo gains the `oip` adapter and drops three; a backend data migration; the
  `model-api` preset and its webapp entry are removed; tests and the migration notes are updated.
  Owner: AISC project owner.
- **Guard:** none added to `tests/architecture` (no checker per concern). Behavioural tests cover the
  trimmed catalogue, the raw-`file` passthrough and the unknown-format error.
- **Removal condition:** revisit if a removed adapter is needed as a first-class standard again —
  re-add it as a **custom** adapter in a package first; promote to the standard library only with a
  new ADR. This is not a waiver.
