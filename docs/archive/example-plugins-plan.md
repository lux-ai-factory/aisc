# Example plugins for the component/adapter architecture — plan

> Status: **proposal** (nothing implemented). Companion to
> [`component-adapter-plan.md`](component-adapter-plan.md) (D-* decisions) and
> [`SCRATCH-platform-adapters/07-development-plan.md`](../SCRATCH-platform-adapters/07-development-plan.md)
> (the UC1–UC8 coverage matrix + mock kit).

## 1. Why change the examples

`aisc-plugin-example` currently ships two plugins that show off **project config**:

- `ProjectConfigExample` — a generic REST call (`jsonplaceholder/todos`) driven by project
  **Secrets + Variables** (`api_key`, `base_url`, `timeout_seconds`, `debug`, `retry_policy`).
- `ProjectConfigReuseExample` — the same shared settings reused by a second plugin.

Those predate ADR 0009. "A REST target + an API key" is now an **endpoint component** (URL +
protocol + adapter + a secret it references), and "a file/format" is a **dataset/model component
+ a data adapter**. The examples should teach the *current* model, not the retired one.

The examples exist to **show every feature of the stack and to test how a plugin should work**,
so they should cover the whole component × adapter matrix, and — first — prove the leading pilot
case: **a chatbot reachable only through a website URL, assessed with an unmodified LLM plugin
(langbite)**.

## 2. What the architecture gives a plugin (the vocabulary the examples teach)

**Component types** (`AIComponent.component_type`): `dataset`, `model`, `datashape`, `resource`,
`endpoint` (with presets `llm` / `agent` / `model-api` / custom `endpoint`).

**Data adapters** (`DataAdapter`: `reads` → `produces`): a file format → the value a slot accepts.
Built-ins: `csv`, `tsv`, `parquet`, `jsonl`, `json`, `onnx`, `file`. A bespoke format is a
**plugin-shipped `DataAdapter`**.

**Endpoint adapters** (`EndpointAdapter`: `speaks` → `serves`): a target's protocol → the *face* a
plugin speaks. Built-ins: `openai` (`openai-chat`→`openai-chat`), `oip` (`oip-v2`→`openai-chat`),
`rest` (`rest`→`openai-chat`/`agent`, a template-driven REST adapter), `a2a` (`agent`→`openai-chat`).
A bespoke target is a **plugin-shipped `EndpointAdapter`** that `serves=("openai-chat",)`.

**Slots**: `@evaluation_input(name=…, input_type=…, role=…, accepts=[…], adapter=…)`.

**The door** (`apps/eval/aisc_eval/door.py`): the worker runs a per-run loopback HTTP server that
speaks the slot's face; the plugin is an ordinary HTTP client (env vars point it at the loopback),
and the adapter converts each call. **One adapter instance lives for the whole run**
(`DoorRuntime.__init__` builds it once), so it can hold session state across turns.

## 3. The case to be convinced of: chatbot website URL → langbite

**The situation (pilot).** The assessed system is a chatbot you can only reach through its
**website** — no public API, maybe a JS app behind a login. You want to assess it with **langbite**
(and the other LLM evaluators), unmodified.

**How the current architecture handles it, end to end:**

1. **Component**: a `resource` component whose `json_value` is the site URL (plus an optional
   secret it references for the login). A resource is "a generic reference" — exactly "the URL you
   were given".
2. **Adapter**: a plugin-shipped `EndpointAdapter` (`id="website-chat"`, `speaks="website"`,
   `serves=("openai-chat",)`). It **drives the website** — an HTTP session, or a headless browser —
   inside `build_request`/`parse_response`, and presents `openai-chat` to the door. Its instance is
   built once per run, so it can carry the cookie/session/conversation-id between calls.
3. **Plugin**: langbite is an ordinary OpenAI-chat caller (`get_llm_config("target")` →
   `base_url`/`secret_key`/`model`, then `client.chat.completions.create`). **It does not change.**
4. **Run**: bind the resource component to langbite's `target` slot; the worker resolves the
   adapter (slot default or per-component), starts the door, and points the plugin at
   `http://127.0.0.1:<port>`. The plugin never sees the target; the adapter does the bespoke
   translation. The real key/login never enters the plugin process (I2).

```
langbite ──OpenAI JSON──▶ door (loopback) ──core turn──▶ website-chat adapter ──HTTP/browser──▶ website
         ◀──OpenAI JSON───                ◀──Answer────
```

**Why this is not a hack** (the answer to "convince me"):

- It is **the same facade the pilot already used** (platform door → adapters → target), moved into
  the worker beside the plugin (ADR 0009). We are not inventing a path; we are relocating the one
  the pilot proved, and keeping the plugin contract identical.
- It satisfies the invariants: **I2** (the plugin gets a door + a run token, never the target's
  key), **I1** (the run is self-contained; the door and adapter live with the run), **I3** (one
  component model, one adapter mechanism).
- It is **testable without the target**: the adapter is pure (build a request, read a response), so
  a mock target proves "the adapter drove the target, not just that the run passed".

**The honest gap.** langbite/strongreject are *single-prompt* evaluators: they send one completion
with a **fixed** history, not a real multi-turn conversation (see
[`SCRATCH-platform-adapters/04-plugin-calls-and-execution.md`](../SCRATCH-platform-adapters/04-plugin-calls-and-execution.md) §4).
So "test a chatbot with a real multi-turn dialogue" is only partly served **by the shipped
evaluators**, independent of the adapter mechanism. The adapter *can* hold the session; what's
missing is an evaluator that drives multiple turns. That is exactly what the **agent** example
(UC3) is for, and worth saying out loud so nobody expects langbite alone to be a conversation
harness.

## 4. Proposed examples

Split into **runner plugins** (demonstrate an input/target combination) and **shipped adapters**
(demonstrate a bespoke format/protocol). All live in `aisc-plugin-example`, named `*Example`, so the
whole matrix is visible in one install.

### 4.1 LLM / endpoint / resource

| example | UC | input(s) | adapter | target | shows |
|---|---|---|---|---|---|
| `LlmExample` (keep) | 1 | `target` (LLM) | none (`openai` built-in) | native OpenAI-compatible | the door + built-in client; model selection |
| `WebsiteChatExample` (new) | 2 | `target` (LLM) + optional `resource` | shipped `website-chat` | bespoke website (no API) | a bespoke endpoint adapter behind the door; a **stateful** adapter (session across turns) |
| `AgentPollExample` (new) | 3 | `target` (LLM) | shipped `agent-poll` (`speaks=agent`) | submit → poll → collect | an agent target; capability `history`; the multi-turn driver the pilot lacked |
| `ResourceContextExample` (new) | — | `resource` + `target` (LLM) | none | native OpenAI-compatible | the `resource` component type (a generic reference, e.g. a policy URL/document) folded into the prompt |

### 4.2 ML / file / data adapters

| example | UC | input(s) | adapter | target | shows |
|---|---|---|---|---|---|
| `TableRowsExample` (new) | 4 | `dataset` (`accepts=["records"]`) | built-in `csv` | — | a data adapter (file → records) and a per-row metric |
| `OnnxModelExample` (new, minimal) | 5 | `model` (`accepts=["onnx-session"]`) + `dataset` (`["table"]`) | built-in `onnx`/`csv` | local | a model input; a plugin-shipped step kept minimal |
| `DatashapeRolesExample` (new) | 6 | `datashape` | — | native OpenAI-compatible | the datashape input + `role`/`semantic_type`; a **rest** target |
| `RowsThroughTargetExample` (new) | 7 | `dataset` (`["records"]`) + `target` (LLM) | built-in `csv` | native OpenAI-compatible | data + endpoint together (per-row call to the target) |
| `AllInputsExample` (new) | 8 | `dataset` + `datashape` + `target` (LLM) | built-in `csv` + shipped `website-chat` | bespoke website | all four at once |
| `BikeCommutePredictionExample` (keep) | 5/6 | `dataset`/`model`/`datashape` | built-in | local ONNX | the full ML flow (already migrated) |

### 4.3 Shipped adapters (the point of the feature)

- **Data adapter example**: `WideCsvAdapter` — a bespoke CSV shape → `table` (next to `llm-eval`'s
  `PredictionsDataAdapter`, which already demonstrates a plugin-shipped data adapter).
- **Endpoint adapter examples**: `WebsiteChatAdapter` (`serves=("openai-chat",)`, drives an HTTP
  session/website, stateful) and `AgentPollAdapter` (`speaks="agent"`, submit→poll). These are the
  concrete answer to "how do we test a bespoke chatbot / agent".

### 4.4 Mock kit (so the examples are runnable + testable without real targets)

From the plan's §10.3, as a tiny fixture package + a compose profile:

- **mock targets**: `mock-openai` (OpenAI-shaped), `mock-rest` (native REST), `mock-website`
  (deliberately **not** OpenAI-shaped — forces the adapter), `mock-agent` (submit→poll). Each
  records requests so tests assert *what the adapter sent*.
- The shipped `website-chat`/`agent-poll` adapters point at `mock-website`/`mock-agent` in dev, so
  UC2/UC3 are clickable end to end and e2e-assertable with the same fixture.

### 4.5 Retire / keep

- **Retire** `ProjectConfigExample` and `ProjectConfigReuseExample` — replaced by the endpoint /
  resource examples above.
- **Keep one slim project-config example** (`ProjectVariablesExample`) to keep showing the *still
  distinct* mechanism: project **Variables + Secrets** for values that are not a component (e.g. a
  judge key, a timeout, a feature flag) — one secret + a few variables, no REST call.
- **Keep** `LlmExample`, `BikeCommutePredictionExample`, `HuggingFaceExample`, `LongRunningExample`,
  `MeasureDimensionsExample`, `VisualizationExamples`, `ArtifactGenerationExample` (they cover other
  features: HF resources, long-running/progress, dimensions, charts, artifacts).

## 5. Coverage check

Every axis the architecture has an example: component `dataset`/`model`/`datashape`/`resource`/
`endpoint`; adapter kinds none/data/endpoint + one shipped of each; targets none/native-openai/native-
rest/bespoke/agent; plugin roles ML and LLM; and the four-valued combination (UC8). The pilot case
(UC2) and the agent gap (UC3) are front and centre.

## 6. Decisions (agreed) and implementation

1. **Bespoke adapters are real**, including a **headless-browser** variant of `website-chat`. The
   HTTP-session path is the default (httpx); the browser path (Playwright) is an optional module
   selected by adapter config, so the common case needs no browser.
2. **Mock targets are a compose profile service** in the parent repo, reachable from the running
   stack, so UC2/UC3 are clickable end to end.
3. **Implement all of UC1–UC8** in this pass, plus both shipped adapters.
4. **Everything lives in `aisc-plugin-example`** (one install shows the whole matrix).

### 6.1 Mock-target contract (`mock-targets` service, parent repo)

A tiny stdlib/ASGI app on a compose profile, recording every request at `GET /_requests` (so an e2e
test asserts *what the adapter sent*):

| target | endpoints |
|---|---|
| `mock-openai` | `GET /v1/models`; `POST /v1/chat/completions` (OpenAI shape) |
| `mock-rest` | `POST /rest/echo` (a template-driven body) |
| `mock-website` | `POST /website/chat` `{message, session}` → `{reply, session}` — deliberately **not** OpenAI-shaped, forcing the adapter |
| `mock-agent` | `POST /agent/submit` → `202 {job_id}`; `GET /agent/jobs/{job_id}` → `{status: running\|done, result}` |

Each returns a deterministic, identifiable answer; each records `{method, path, body, headers}`.

### 6.2 Implementation breakdown (files)

- **Parent**: `docker-compose.mock-targets.yml` (profile `mock-targets`) + a small service under
  `scripts/mock-targets/` (or `e2e/mock-targets/`), plus its tests.
- **`aisc-plugin-example`**: new runner modules (`website_chat_example.py`, `agent_poll_example.py`,
  `resource_context_example.py`, `table_rows_example.py`, `onnx_model_example.py`,
  `datashape_roles_example.py`, `rows_through_target_example.py`, `all_inputs_example.py`,
  `project_variables_example.py`); shipped adapters (`website_chat_adapter.py`,
  `agent_poll_adapter.py`, `wide_csv_adapter.py`) exported from `__init__.py` so the loader finds
  them; retire `project_config.py`/`project_config_reuse.py`; document each in its `description`.
- **Tests**: adapter contract unit tests; compatibility (slot ↔ adapter); e2e against the mocks
  asserting the recorded request.

### 6.3 Wiring the bespoke endpoint end to end (required for the pilot case)

The compatibility rule already exists (`aisc_plugin_interface.adapters.compat.endpoint_fits`): a
component's `protocol` must equal the adapter's `speaks`; the adapter's `serves` must intersect the
slot's `accepts`. So a bespoke target is an **endpoint** component with `protocol="website"`,
`adapter="website-chat"`, `url=<site>` — and an LLM slot (`accepts` includes `openai-chat`) fits it
because `website-chat` `serves=("openai-chat",)`. But two places don't yet follow that rule:

1. **Start Evaluation form** — `componentOptions`/`matchesSlot` hardcodes `protocol === "openai-chat"`
   (or empty). It must instead use the adapter compatibility (`endpoint_fits`) so a bespoke-protocol
   endpoint that has a fitting adapter is offered. (Backend: expose, per plugin slot, the component
   candidates, or expose `accepts` + the adapter catalogue so the form can compute it.)
2. **Component editor** — choosing an endpoint adapter must set the component's `protocol` to that
   adapter's `speaks` (today it's a free-text `protocol` field), so a `website-chat` component is
   stored with `protocol="website"`.

Without these, the example plugins and the pilot case can't be *bound* through the UI even though the
run-time door handles them. This wiring is part of the work.
