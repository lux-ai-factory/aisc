# Agent tests: remote vs local

**Status:** design note (non-binding). It records the distinction so the local-agent
direction isn't re-derived later. When local-agent execution is actually built it
needs an ADR (see *Local agents* below).

This note is about **agent** tests — a conversational, multi-turn assessment — as
opposed to the single request/response shape of the `LlmExample`. It is *not* about
where inference runs: in both shapes below the model is reached over an API (the
stack has no local-weights path, by design). What differs is **where the agent's
loop, its tools, and its effects live.**

## The two shapes

| | **remote agent** | **local agent** |
|---|---|---|
| the loop (think → act → observe) | runs **on the target** | runs **in the run workspace** (ours) |
| tool / function calling | executed **on the target's side** | executed plugin-side, in the run workspace |
| memory / state | target-owned (session id, thread, context) | harness-owned (we manage it) |
| side effects (files, calls) | land on the target / external services | land in the run workspace → visible as **artifacts** |
| what the test can assert | messages and outputs; effects seen only on *other* services (or a trace the target exposes) | the loop terminates, tools were called correctly, state carried, files/diffs exist |
| inference | remote API | remote API (same) |

Both are fed by **adapters**, so the plugin stays an ordinary `openai-chat` caller
and the transport (OpenAI, `rest`, `oip`, `a2a`, `website-chat-browser`,
`agent-poll`, a custom adapter) is the adapter's concern.

## Remote agents (we have this)

`AgentExample` in `plugins/aisc-plugin-example` is a **remote-agent** example: it
sends turns and reads outputs. The agent's tool effects execute on the target and
are **not observable locally** — you assess its outputs, and any real effects would
have to be checked against the external service it touches (or a trace it exposes).

A chatbot whose history is kept by a client, and an OpenAI-compatible
chat-completions server (LiteLLM, OpenAI, the mock), are the *stateless* case:
history is client-side and resent every call. `AgentExample`'s `history_mode`
covers this (`history` = resend the accumulating `messages`; `session` = send only
the current turn and let a session-based target keep the conversation).

## Local agents (not built; the distinction to preserve)

A **local agent** moves the loop/tools/state to *our* side while still calling a
model API for inference. What a test then asserts is exactly what the user listed:
the **loop**, **tool / function calling**, **memory / state**, and **side effects** —
and because the effects happen in the run workspace they are inspectable as
artifacts (files written, diffs produced).

That needs a mechanism we do not have yet: a **client-side harness** that

- intercepts the model's `tool_calls`, executes the tools **in the run workspace**,
  and feeds the results back;
- owns the loop and the conversation/memory state;
- emits its side effects as artifacts for inspection.

Because it runs *inside* the run, it touches **I1** (the run is self-contained) and
the plugin child sandbox, so it is an architecture-level change: **build it behind
an ADR**, not by extending the remote-agent example in place.

There is no concrete plan for how a user would attach such a local agent in the
stack, and it is **not needed now** — this note only fixes the vocabulary so the
remote example and the future local shape are not confused.
