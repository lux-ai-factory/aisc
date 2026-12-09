# Architecture decision records (ADRs)

An ADR records a **decision that changes or waives an invariant** in [`../../ARCHITECTURE.md`](../../ARCHITECTURE.md).
Ordinary code changes do not need one; a change that moves a boundary, adds a service/database/datastore,
or breaks an invariant does.

- One file per decision: `NNNN-short-title.md` (next number, zero-padded).
- Copy [`0000-template.md`](0000-template.md).
- Once **accepted**, an ADR is not edited. To change it, write a new ADR and mark the old one
  `superseded by NNNN`.
- An ADR that waives an invariant names the **guard allowlist entry** it corresponds to and the condition
  under which the waiver is removed.
- Link the ADR from the PR: *"breaks I<n>; see ADR NNNN."*

## Accepted decisions

- [0001 — Mainline-first consolidation](0001-mainline-first-consolidation.md): one best-effort immudb
  audit writer, mainline-only upgrades and an isolated Superset cache.
- [0002 — Unified-app-first feature port](0002-unified-app-first-feature-port.md): **superseded by 0003**;
  the earlier rationale for deferring self-contained dispatch and the run-local door.
- [0003 — Frozen unified-app integration](0003-frozen-unified-app-port-and-worker-boundary.md):
  selective mainline integration, rewrite of unshipped migrations, the immediate plugin environment
  boundary, deny-by-default ORM access and pragmatic UI review. Supersedes 0002, not 0001's audit
  decision.
- [0004 — Reporting renderer](0004-reporting-renderer-dependencies.md): **superseded by 0005**; its
  in-process `reportlab` choice is withdrawn.
- [0005 — Report renderer](0005-report-renderer-weasyprint-and-plugin-abi.md): **superseded by 0008**; the
  WeasyPrint/Jinja renderer, CSS and cairosvg logos, and the `aisc_report_plugin_interface` ABI. The I8
  decision for the reporting dependencies.
- [0007 — Results bridge and the dashboard's own Redis](0007-results-dashboard-bridge-and-cache.md):
  signed, scoped dashboard links; the bridge API's fail-closed token rule; the Superset cache as an
  opt-in `analytics` profile (implements ADR 0001's isolated-cache decision); charts read through the
  visualizer's own repository.
- [0009 — Components, adapters and the run door](0009-components-adapters-and-the-run-door.md): one
  component model (`Connection`/`Helper`/`RunBinding` fold into `AIComponent`), one adapter mechanism in
  `aisc_plugin_interface.adapters`, and the I2 run door for endpoint inputs.
- [0010 — Adapter-declared input forms and face run-time options](0010-adapter-declared-inputs.md): an
  adapter declares its own form (`Adapter.inputs()` / `AdapterInput`, inferred from `Config` by default);
  a face declares its run-time parameters (`Face.parameters`); `url`/`secret` stay the component column /
  secret store (ADR 0009 decision 1 preserved) and presets retire to adapter aliases.
- [0011 — Trim the standard adapter library](0011-trim-the-standard-adapter-library.md): the standard
  library is data `csv/tsv/parquet/onnx` + endpoint `openai/a2a/rest`; `oip`, `agent-poll` and
  `dev-targets-chat` are custom examples in `aisc-plugin-example`; a raw `file` slot is a core
  passthrough; the `model-api` preset is removed. Amends ADR 0009 decision 2 and ADR 0010 decision 2.
- [0012 — Drop the `resource` component type](0012-drop-resource-component-type.md): `resource` is
  removed from `AIComponentType`; a remote model/dataset reference is a data-adapter concern (the
  plugin-shipped `remote` adapter reads `hf`/`url`). The plugin `InputType.RESOURCE` value type stays.
- [0013 — A data component has an origin and a format adapter](0013-data-component-origin-and-format-adapter.md):
  `AIComponent.source` (`upload`|`url`) unifies a data component's remote origin with an endpoint's
  `url`+`secret_key`; the worker **materialises** the origin and the **one** format adapter reads the
  file. Amends ADR 0012 decision 2 and ADR 0011 (no adapter chaining; the `remote` adapter is removed).
- [0014 — A source is an adapter kind](0014-source-is-an-adapter-kind.md): a data component composes a
  **source** (origin: `upload`/`url`/plugin-shipped, an adapter kind) and a **reader** (format
  adapter); the worker materialises the source then the reader runs. Amends ADR 0013's fixed
  `{upload, url}`; no second adapter system.
- [0015 — The adapter model](0015-the-adapter-model.md): one ABI, three roles (`source`/`reader`/
  `endpoint`); a data component is a **source + reader** (orthogonal: reader by format, source by
  origin); an upload is just an origin; component context is passed, not a source field; no chaining;
  adapters are not plugins; secrets stay at the point of use. Consolidates ADRs 0009/0011/0012/0013/0014
  as a reference ([`docs/adapter-model.md`](../adapter-model.md)); no invariant waived.
- [0016 — The two-column model](0016-two-columns-source-and-facet.md): a component composes a **source
  + a facet**; the facet is a **reader** (bytes → data) or a **translator** (a live address → endpoint);
  the facet kind **derives** the component type (reader `produces` → dataset/model; translator →
  endpoint), while the stored `component_type` is kept for slot-fit. The endpoint facet is shown to
  users as **Translator** while the code kind stays `endpoint`. Generalizes ADR 0015; no invariant
  waived.
- [0017 — An endpoint is an address source + a translator](0017-an-endpoint-is-an-address-source-and-a-translator.md):
  a source `yields` **bytes** (a reader) or an **address** (a translator); the built-in **`url`**
  address source declares the target url/secret; the endpoint adapters **drop** their `url`/`secret`
  inputs (amending ADR 0010) and keep only protocol/config. The endpoint's address is stored on the
  source (`source="url"`, `source_config={"url": …}`; `url` mirrored). Makes the two columns symmetric
  with data. No invariant waived.
- [0018 — One URL source](0018-one-url-source.md): the `http` and `url` sources are the same ("a URL +
  optional credential"), so they merge into the single **`url`** source; `SourceAdapter.yields`
  becomes a set of what a source **can** produce (`upload` = bytes; `url` = bytes **and** address) and
  the **consumer** interprets it (a reader fetches the bytes; a translator connects to the address).
  Amends ADR 0017; migrates a stored `source="http"` to `"url"`. No invariant waived.
- [0019 — Generic source + facet composition](0019-generic-source-and-facet-composition.md): a facet
  **consumes** a kind derived from its role (reader → bytes, translator → address); a facet fits a
  source when the source `yields` that kind. The **Custom adapter…** shortcut composes **any** source +
  compatible facet (a Reader/Translator toggle when the source yields both), derives the component type
  from the facet, lists every reader (a custom reader is reachable) and shows Yields/Consumes labels;
  the **standard shortcuts stay restricted presets** (Dataset/Model → fixed upload + the format's
  readers; LLM/Agent/REST → read-only url + their fixed translator; no toggle). A single compatible
  source is read-only. Completes ADRs 0016/0018; no invariant waived.
- [0020 — The adapter model as binding invariants](0020-the-adapter-model-as-binding-invariants.md):
  promotes the adapter model (ADRs 0009–0019) to two numbered invariants — **I12** (one extension
  point: the adapter ABI; adapters are not plugins) and **I13** (a component is a source plus a facet,
  and a facet fits a source by kind). Records the model as binding; no invariant waived.

The point is to make "someone ran ahead" into "the team decided", with a cost and an exit — cheaply.
