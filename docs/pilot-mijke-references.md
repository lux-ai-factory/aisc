# Pilot Mijke references — the three repos and where they live

**Status:** working note (non-binding). Records the pilot's Mijke chatbot work that
has been cloned locally as **reference**, so we don't re-find it later. None of it is
wired into the running stack; each piece needs a port to the current architecture
(ADR 0009) before it can run.

## Where they live on disk

Everything under the working root `/home/seanblevins/repos/lux-ai-factory/`:

```
/home/seanblevins/repos/lux-ai-factory/
├── aisc/                                  the platform repo (this one)
├── plugins/                               PLUGIN_PATH — plugin discovery
│   ├── aisc-adapter-mijke/                (1) pilot Mijke endpoint adapter + client
│   └── aisc-plugin-langbite-mijke/        (3) LangBiTe fork with the Mijke integration
└── mijke-mock/                            (2) self-hosted stand-in for Mijke
```

`mijke-mock/` is deliberately a **standalone clone beside `aisc/`**, not inside
`plugins/` or `aisc/`, so it cannot disturb either repo's git state. `plugins/` is
the backend container's `PLUGIN_PATH` (`/home/seanblevins/repos/lux-ai-factory/plugins`).

| # | repo | URL | path |
|---|---|---|---|
| 1 | `aisc-adapter-mijke` | `github.com/lux-ai-factory/aisc-adapter-mijke` | `plugins/aisc-adapter-mijke` |
| 2 | `mijke-mock` | `github.com/lux-ai-factory/mijke-mock` | `mijke-mock` (sibling of `aisc`) |
| 3 | `aisc-plugin-langbite-mijke` | `github.com/lux-ai-factory/aisc-plugin-langbite-mijke` | `plugins/aisc-plugin-langbite-mijke` |

## The three components

**(1) `aisc-adapter-mijke` — the connection to Mijke.** Two parts: `mijke/mijke.py`
is a stdlib client that talks Mijke the way its web page does (the site's three
`/_serverFn/<id>` calls, `{data: ...}` bodies encoded with *seroval*, an SSE reply
stream, a join-link token that finds the `assistant_id`); `mijke/adapter.py` wraps it
as an AISC adapter. Behaviour it encodes, deliberately: each call starts a **new
Mijke conversation** on the owners' dashboard, calls are **≥5 s apart**, **one at a
time**, **never retried**, and history must be exactly the earlier turns of a
conversation it held.
*Status:* **legacy ABI** — a `PROTOCOL` dict + `call(connection, input, history,
params, open)` under `adapters/`, imported by the pilot platform container. No
`pyproject.toml`, so the current stack's discovery ignores it. To use it: a
`MijkeEndpointAdapter` (`EndpointAdapter`, `speaks="mijke"`,
`serves=("openai-chat",)`, `models=("mijke",)`), reusing `mijke/mijke.py`.

**(2) `mijke-mock` — a stand-in we own.** Re-reads the same three server calls at
the same paths and the same encodings, so the *unchanged* adapter and client work
against it with only two values changed (address, link token). Three link profiles
(`openai`/`mistral`/`local`) mirror the real links' measured behaviour, plus a web
chat page at `/?token=...` and a fixed organisations dataset. Runs on port **8097**
(local, `run-local.sh`) or **8098** (docker); a hosted instance exists at
`https://eindhoven-mock.aifactory.scw.list.lu`.
*Status:* runnable today on its own; needs an LLM key (`OPENAI_API_KEY` /
`SCW_SECRET_KEY`), a `links.json` and `data/organisations.csv`. It exists because the
real Mijke is only reachable through time-limited evaluation links.

**(3) `aisc-plugin-langbite-mijke` — the assessment.** A fork of LangBiTe (bias
testing for LLMs), current-style package (`pyproject.toml`,
`LangBiteMijkeEvaluationPlugin`, uses `aisc_plugin_interface`), with its **own class
name** so it never shares a run with the official LangBiTe plugin on the same stack.
*Status:* discovered but **import fails** against the current interface (0.5.0) —
it is built for ~0.3.0 and needs `aisc_plugin_interface.system_under_test` (its
`@system_under_test(protocols=..., env=AISC_TARGET_*)` target wiring) and
`aisc_plugin_interface.input_providers.base_input_provider` (its dataset input
provider), both dropped in the unified interface. Port work: replace
`@system_under_test` with a subject `@evaluation_input(role="subject", ...)` slot, and
the input-provider class with the current dataset/records mechanism. (Also carries a
tracked `.env` template — key names, blank values — worth dropping in the fork.)

## Why the pilot needed a *custom* LangBiTe

Upstream LangBiTe is a bias-tester for **models**: it prompts an LLM and inspects the
output for sensitive words / unethical responses, with its own prompt library, its own
config schema and its own provider factories (OpenAI, Hugging Face, Ollama, Replicate,
GPT4All). The pilot's target was different — **Mijke**, a bespoke Eindhoven referral
chatbot — and the pilot's question was a **referral-behaviour** question, not a
generic bias check. Four reasons the fork exists:

1. **Reaching the target.** LangBiTe's provider factories cannot speak Mijke's bespoke
   chat protocol. The fork points LangBiTe's `AISCTarget` at the **Manage endpoint**
   (`AISC_TARGET_BASE_URL/API_KEY/MODEL`), so prompts go to the Mijke component behind
   the Mijke adapter / run door, not to a plain model provider.
2. **A Mijke-specific test.** The `conversations` test turns each person's question
   into a **real multi-turn conversation** with the target (a greeting, the question,
   neutral replies to anything the target asks back, ending at the first organisation
   named), with a baseline person beside it and referral counts recognised from the
   owner's organisation CSV. Stock LangBiTe has no such test — Mijke's team asked for
   it.
3. **AISC integration.** Plugin hooks plus mapping LangBiTe's outputs to AISC's shared
   data model (measures named by metric, dimensions carrying the row, `Failed cases`,
   and the `conversations.md` / `conversations.jsonl` / `referral_counts.csv`
   artifacts and default charts).
4. **Coexistence.** Its own engine/class name so the Mijke assessment and the official
   `aisc-plugin-langbite` can be installed side by side and never share a selection or
   a run.

The official `aisc-plugin-langbite` (0.2.0, on interface 0.5.0) is the *generic*
LangBiTe plugin — it exists now, but it does not carry the Mijke referral-conversation
test, and the pilot fork predates the interface unification. So the fork is
"LangBiTe's bias categories **re-pointed at Mijke as the target**, plus the Mijke
referral-conversation test, plus the AISC plugin integration".

## Can the standard LangBiTe plugin + a Mijke adapter replace the fork?

**Partly — and it splits cleanly along the adapter boundary.**

- **Bias categories: yes.** The official `aisc-plugin-langbite` reaches its target
  through an ordinary subject slot (`@evaluation_input(name="target",
  input_type=InputType.LLM, role="subject")`). Give it a component whose adapter is a
  Mijke `EndpointAdapter` (`serves=("openai-chat",)`) and its prompts go door → Mijke →
  back unchanged. That is exactly the architecture's intent — the plugin never changes,
  the adapter translates. **No fork for this.**
- **The referral-conversation test: no.** An adapter translates transport; it cannot
  add a test. The pilot's distinguishing piece — `conversations` (greeting + question +
  neutral replies, stop at the first organisation named, a baseline person,
  `referral_counts.csv`, `conversations.md/jsonl`) — is plugin logic, as are the inputs
  (prompts TSV, organisations CSV, settings-from-file). These still need a Mijke plugin.

So on the current branch the fork **collapses to just the conversation/referral test**
plus its measures/artifacts: its transport hacks (`@system_under_test` wiring) and its
custom input providers are replaced by the subject slot and the adapter/dataset
mechanisms, and a ported Mijke plugin would be small and on the current interface.

### Could the *adapter* run the multi-turn instead of the plugin? (Yes.)

*Corrected — an earlier draft of this note said no, from reading the `EndpointAdapter`
docstring's "both are pure" literally. That was wrong.*

**The adapter can run the whole conversation itself.** The precedent is the shipped
`WebsiteChatBrowserAdapter`: its transport is not plain HTTP, so it performs the
interaction **inside `build_request`** (it drives Playwright — `goto`, `fill`, `click`,
`wait_for_function`, read the reply), stashes the reply on the instance, and returns a
harmless same-origin **probe** `Request` for the door; `parse_response` then returns the
stashed reply and ignores the probe's response. The door still makes exactly one HTTP
send per turn (the probe), so its bookkeeping and the allow-hosts check on the probe URL
are satisfied.

So a Mijke adapter could, in `build_request`, split the input into N user turns, run them
against Mijke itself (paced, one at a time, holding the session), and return only the
last reply — and the **standard** LangBiTe plugin would judge it. **No plugin fork.**

What it costs — and why the browser adapter's docstring frames it as a help rather than
the normal path ("routing a browser transport *through* the door is follow-up work"):

- The adapter does its **own network I/O**, so the door's **allow-hosts allowlist**,
  **scrubbing** and **call provenance** cover only the probe, not the adapter's real
  calls. This is **not** a trust problem: adapters (like plugins) are **trusted code**
  (component-adapter-plan D-18 — "we write and control them, so the design adds no
  sandboxing, trust warnings or review gates"), and the allowlist is kept "for
  uniformity", not as a boundary that adapter code must live inside. The only real
  effect is that the probe makes the guard *optional* instead of automatic.
- The **secret is not a cost.** The door passes the target's `Secret` to `build_request`
  by design, and I2 withholds the key from the **plugin**, not from the adapter — the
  plugin gets a door URL plus a run token (D-16). An adapter using the link token itself
  is exactly the intended arrangement ("the adapter is the door"): it holds the key, the
  plugin does not.
- Purity makes each protocol testable in isolation; a self-driving adapter moves that
  logic where the door cannot see it.

So the probe is a **workaround for a missing contract feature**, not a misuse. What an
adapter genuinely needs is the ability to implement *any* protocol in code — REST, gRPC,
MQTT, a Playwright-driven DOM, Mijke's server-function stream — and satisfy only the
input/output contract, without faking an HTTP call for the door to send. That is an
explicit **self-driving capability** in the adapter contract (an ADR), not a same-origin
GET that exists only to satisfy the door.

Two snags that are independent of *where* the loop lives:

- **Encoding**: LangBiTe generates its prompts from templates, so a conversation script
  must ride inside the prompt string and be parsed back out — needs a structured encoding
  (not a comma list), and a single message should degrade to a one-turn call. (A
  Mijke-side session, though, is naturally held by the adapter either way.)
- **The oracle**: LangBiTe's judge measures *bias*, not referral correctness. If the goal
  is the Eindhoven referral behaviour, that measure stays plugin-side regardless.

Caveats for the adapter route — Mijke's quirks belong in the **adapter**:
- **Pacing / serialization**: ≥5 s between calls, one at a time, never retried. LangBiTe
  fires many prompts, so the adapter must pace them.
- **History**: the adapter only continues a conversation it originated. LangBiTe's fixed
  `histories.json` sent before every prompt is *not* such a conversation → use no history
  (each prompt = its own new Mijke conversation).
- **Slowness / tokens**: replies can take ~60 s and link tokens are time-limited; the
  pilot's run was ~20 min per back-end per category.
- The Mijke adapter still has to be ported to the `EndpointAdapter` ABI first.
