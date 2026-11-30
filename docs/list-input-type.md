# List input type (deferred idea)

**Status:** deferred idea, **not** a decision. Recorded so the shape isn't re-derived
later. It is additive, so it can land after the freeze without upheaval.

## The idea

Let a plugin slot be declared as a **list**: one input bound to **N components**
instead of one, e.g.

```python
@evaluation_input(name="judges", label="Judges", input_type=InputType.LLM,
                  role="instrument", many=True, min_items=1, max_items=8)
```

so a plugin can take an **ensemble of judges**, several **generators**, or **multiple
targets** — instead of `judge`, `judge2`, `judge3`, … (which is exactly the pain the
`EndpointFanoutExample` hit).

## Why it fits the architecture

The run door already multiplexes **N named slots** (one path, per-run token and
adapter instance each). A list input is *sugar over N slots*: `judges` expands to
`judges-0`, `judges-1`, … on the same door. So the **runtime/door side is nearly
free**; the work is the binding and the plugin API. `role` stays homogeneous per
list (all `instrument`).

## What would change (all layers, but additively)

| layer | change |
|---|---|
| interface (`InputDefinition`) | add `many: bool = False`, `min_items`, `max_items` |
| backend binding | `EvaluationInput` is 1:1 today (`unique_together = ("evaluation_plugin", "name")`); relax to include a new `position` column → **N rows, one component/adapter/provenance per element** (reuses existing machinery) |
| backend API + validation | accept/reject N bindings; enforce `min_items`/`max_items` |
| eval | for a `many` slot, emit `judges-0`, `judges-1`, … in the door spec, and hand the plugin a **list** in the input payload |
| plugin interface | a list accessor, e.g. `get_llm_configs("judges") -> list[LLMConfig]` |
| webapp | the Start-Evaluation form renders an **add/remove/reorder** list for a `many` slot |

**URL-safety:** expanded slot paths must be `judges-0`, not `judges[0]` (brackets need
encoding; the OpenAI SDK builds `{base_url}/chat/completions` from the given URL).

## Backwards compatibility

- `many` defaults **False** → every existing 1:1 slot is unchanged.
- The binding change is a new `position` column + a widened unique constraint; existing
  rows take `position = 0`.
- The door is untouched (it already does N slots).
- So it can be introduced incrementally, per input type, without a flag day.

## Open decisions (when picked up)

1. **General or LLM-only** — expose `many` on any slot (list of datasets/models/targets),
   or start with endpoint/LLM slots only. (Leaning general; verify on LLM first.)
2. **N rows with `position`** (keeps per-element adapter/provenance) vs **one JSON list
   column** (less code, less provenance). (Leaning rows.)
3. **`required` vs `min_items`** — keep both, or let `min_items=1` imply required.
4. **Reuse or retire** the discrete multi-slot pattern — allow both (a plugin needing
   two distinct roles keeps two slots) vs make lists the norm.

## Reference example if built

Rework `EndpointFanoutExample` to `target` (singular) + `judges: many` (min 1) — the
same plugin becomes the list-input reference.
