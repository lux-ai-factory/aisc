# 0010. Adapter-declared input forms, and face-declared run-time options

**Status:** accepted
**Invariant:** none changed — extends [ADR 0009](0009-components-adapters-and-the-run-door.md) decision 1
(the endpoint component's fields are fixed: a URL, a secret in the store, a protocol, an adapter
id/version, and the adapter's config as JSON). The adapter **declares** `url`/`secret`/`model`; they
stay the component column / the project secret store. I7 is preserved: a secret is never stored in
`adapter_config`.
**Owner:** AISC project owner (implementation owners per phase)
**Date:** 2026-12-03

## Context

The endpoint component form hard-codes an **Endpoint URL**, an **API key** picker and a **Default
model** control for every endpoint, then renders the rest of `adapter_config` as a generic JSON/RJSF
form from `config_schema`. The knowledge "this adapter needs a url + a secret + a model" lives in a
static `PRESETS` table (`aisc_plugin_interface.adapters.presets`) and in the webapp
(`AISystemSettings.tsx::EndpointFields`), **not in the adapter**. As a result:

- a custom adapter cannot define its own form, and the generic url/secret/model controls stay even
  when the adapter does not use them;
- the built-in adapters (openai/oip/rest/a2a) do not behave like custom ones — the same concept has
  two implementations (the preset and the webapp's hard-coded fields);
- the model dropdown was even duplicated when an adapter's `config_schema` declared `model`.

The eval-plugin side already has the right shape: a plugin declares typed input slots
(`@evaluation_input` → `InputDefinition`) and the webapp renders them. Adapters should work the same
way. Separately, **run-time** options (the model a run uses) are a property of the *face* a plugin
speaks, not of the adapter's stored configuration.

## Decision

1. **One typed declaration on the adapter.** `Adapter.inputs()` returns
   `tuple[AdapterInput, ...]`. `AdapterInput(key, label, target, widget, required, secret, default,
   help, options, config_key)`:
   - `target` ∈ `url | secret | config` — a **storage-routing hint** matching `PresetField.target`:
     `url` → the component's `url` column; `secret` → the component's key in the project secret store
     (never `adapter_config`, never echoed); `config` → `adapter_config[config_key]`, which must be a
     real `Config` field so `validate_config` still passes.
   - `widget` ∈ `text | textarea | number | boolean | select | json | url | secret | model` — the
     semantic control the webapp renders.
   - **Inference keeps every existing adapter unchanged.** An adapter that declares no `Inputs` gets
     its `Config`'s JSON schema inferred into inputs (`string→text`, `integer/number→number`,
     `boolean→boolean`, `object/array→json`, `enum→select`; a field named `model→model`, a
     url-like name/`format: uri→url`, a secret-like name → `secret`). An explicit `Inputs` tuple is
     authoritative and any `Config` field it does not cover is appended by inference, so a partial
     declaration never silently drops a field. `config_schema()` is unchanged (it remains the
     validator and the runtime contract).
2. **Built-in adapters declare their inputs explicitly**, exactly like custom ones:
   openai → `url`, `secret`, `model`; rest adds `path`, `method`, `body_template`,
   `response_path`; a2a adds `path`, `protocol_version`. There is one mechanism for both (I3).
   *Amended by [ADR 0011](0011-trim-the-standard-adapter-library.md): the standard library is
   trimmed to data `csv/tsv/parquet/onnx` + endpoint `openai/a2a/rest`; `oip` is now a custom
   adapter in `aisc-plugin-example`.*
3. **Run-time options are declared by the face, not the adapter.** A `Face` (in
   `aisc_plugin_interface.adapters.faces`) declares `Face.parameters` — the per-run options its
   protocol carries (`openai-chat` → `model`; `agent` → `message_id`). The Start Evaluation page
   renders a bound slot's face parameters; the adapter's **component config** supplies the default
   (a config field named like a face parameter seeds it). Secrets and url are component-only, never
   run-time. `FACES` maps an id to a `Face` that is still iterable as
   `(parse_request, render_response)`, so the run door is unchanged. The webapp reads the face
   catalogue from a new `GET /faces` (the face counterpart of `GET /adapters`); a slot's face is the
   accepted protocol it declares (`accepts`, e.g. `openai-chat`).
4. **Presets retire to adapter aliases.** `llm` → adapter `openai`, `agent` → `a2a`,
   `model-api` → `oip`; the preset remains a starting point (ADR 0009 D-10), not a mode. The
   `llm/agent/model-api` component kinds collapse to "endpoint + a preset adapter choice": the
   webapp keeps the shortcut, selects the alias adapter, and submits the endpoint payload plus the
   `preset` id, so `apply_preset` still translates it to the adapter's inputs and existing components
   keep their stored preset.
5. **plugin-manager exposes `inputs` in the adapter manifest** beside `config_schema`, for builtin
   and plugin-shipped adapters alike, so the webapp (a later phase) generates the form from the
   declaration and falls back to `config_schema` when `inputs` is absent.
6. **`ADAPTER_ABI_VERSION` is bumped to `"2"`** and `aisc-plugin-interface` gets a minor release.

No invariant changes. `url`/`secret` stay the component column / the project secret store; the
adapter only declares them. The run door keeps receiving `url`, `secret` and `adapter_config`
unchanged.

## Consequences

- **Cost:** an `aisc-plugin-interface` minor release (`AdapterInput`, `InputTarget`/`InputWidget`,
   `Face`/`FaceParameter`, `Adapter.inputs()`) plus an `aisc-plugin-manager` minor (`inputs` in the
   manifest); the standard and example adapters declare their inputs; the webapp renders the form
   from the declaration and drops the hard-coded url/secret/model controls. No new service, database
   or store; no migration — `adapter_config` rows stay valid. Owner: AISC project owner.
- **Guard:** none added to `tests/architecture` (no checker per concern). Behavioural tests in
  `shared/plugin-interface` (inference for the built-ins and a no-declaration adapter; face
  parameters) and `shared/plugin-manager` (the manifest carries `inputs`) replace one.
- **Removal condition:** revisit if a target cannot be expressed as a widget — extend the widget
  vocabulary; do not add a parallel model. This is not a waiver.
