# The adapter model

> One ABI, two columns. A component is a **source** + a **facet** (a **reader** or a **translator**).
> Decision records: [ADR 0018](adr/0018-one-url-source.md) (one URL source),
> [ADR 0017](adr/0017-an-endpoint-is-an-address-source-and-a-translator.md) (an
> endpoint is an address source + a translator), [ADR 0016](adr/0016-two-columns-source-and-facet.md)
> (the two-column model) and [ADR 0015](adr/0015-the-adapter-model.md) (one ABI, three roles); related:
> [0009](adr/0009-components-adapters-and-the-run-door.md),
> [0011](adr/0011-trim-the-standard-adapter-library.md), [0012](adr/0012-drop-resource-component-type.md),
> [0013](adr/0013-data-component-origin-and-format-adapter.md), [0014](adr/0014-source-is-an-adapter-kind.md).

## One ABI, three roles

There is **one pluggable extension point** — the adapter ABI in `aisc_plugin_interface.adapters` — whose
adapters play one of three roles:

| Role | Kind | What it does | What it shows |
| --- | --- | --- | --- |
| **Source** | `source` | fetches bytes **or** holds a live address | its declared inputs (URL, token, …) |
| **Reader** | `data` | parses bytes (a file format) | `reads` → `produces` |
| **Translator** | `endpoint` | talks to a live service | `speaks` → `serves` |

The endpoint role is shown to users as **Translator** (it translates a target's protocol into the face a
plugin speaks); the **code keeps the `endpoint` kind** — the ABI type, the plugin manifest, the
`AIComponentType` value and the run door all say `endpoint`. There is **no separate source plugin
system**: a source is discovered, catalogued and rendered exactly like a data/endpoint adapter.

## Two columns: a component is a source + a facet

Every component picks **one source** and **one facet**:

```
component
├── source  (column 1)   yields bytes           upload | huggingface | …   ──►  bytes
│                        yields bytes + address url | …                     ──►  bytes OR a live address
└── facet   (column 2)   ├── READER     (data)      csv | parquet | onnx | …  parses bytes
                         └── TRANSLATOR (endpoint)  openai | a2a | rest | …   talks to a live address
```

- A source declares what it **can yield**: `"bytes"` (a reader reads them) and/or `"address"` (a
  translator connects). The **consumer** interprets it: a reader **fetches** a URL's bytes
  (materialise), a translator **connects** to the address (ADR 0018). One `url` source covers both
  columns — a data component **and** an endpoint.
- **The facet's kind derives the component type:** a **reader → a data component** (its `produces`
  decides **dataset vs model** — a model value type such as `onnx-session` is a model, otherwise a
  dataset); a **translator → an endpoint**.
- **Origin and format are orthogonal.** A source never parses; a reader never fetches.
- **An adapter may fill one or both columns.** Most custom **readers** leave the source blank (the
  component's `upload`/`url` source feeds them); a custom **translator** leaves the address to the
  `url` source and declares only its protocol/config.
- The **reader is chosen by the file format** (auto-picked; overridable when several readers match);
  the **translator is chosen by the target protocol**.
- The **predefined types** (LLM / Agent / REST / Dataset / Model file) are **shortcuts** that pre-fill
  both columns — a starting point, not a mode.

## The stored type is derived, then kept

`AIComponent.component_type` is **not** a user choice: the form derives it from the facet
(reader → dataset/model by `produces`; translator → endpoint) and writes it once at create/edit. It is
**kept** because `slot_fit`, the storage container and the worker branch on it. See `slot_fit` in
`apps/backend/aisc_backend/services/components.py`.

## An upload is just an origin

An uploaded file is **not** special: it is a source backed by object storage. The worker always
**materialises** the source (an upload, an HTTP(S) download, a plugin's downloader) into bytes before a
reader runs; a plugin only ever sees a file or bytes. A translator is different — it is live, reached
behind the run door.

## Context, not a field

A source sometimes needs to know the component's **Type** — e.g. Hugging Face resolves `datasets/…` for
a dataset but a model repo for a model. That is passed as **context** from the derived type, **never** a
user-entered source field. The built-in `upload`/`url` sources ignore it.

## What it is not

- **No adapter chaining.** A source does **not** call a reader; the component composes them. One source
  and one facet per component.
- **Adapters are not plugins.** An evaluation plugin is evaluation logic; it may *ship* adapters, but an
  adapter is not a plugin and a plugin is not an adapter.
- **A translator is live.** It talks to its target during the run, behind the run door (ADR 0009); a
  data source is materialised **once**, before the run.
- **Secrets stay at the point of use.** A token lives in the project secret store and is decrypted only
  where it is used — never stored in the descriptor, returned by the API, or handed to a plugin (I2/I7).

## Where this lives in code

- ABI + built-ins: `shared/plugin-interface/src/aisc_plugin_interface/adapters/`
  (`source/` — `upload` yields bytes; `url` yields bytes **and** an address — `data/`, `endpoint/`,
  `base.py` (the adapter bases), `compat.py`).
- Catalogue: `shared/plugin-manager` emits each adapter once with its **`roles`**
  (`["source","reader"]`, `["endpoint"]`, …), a source's **`yields`** (a list of `"bytes"`/`"address"`) and `kind`
  (the primary kind, for back-compat). An adapter that subclasses several bases (e.g. `SourceAdapter` +
  `DataAdapter`) reports every role and is discovered **once**; `adapter_roles()` in the interface
  derives the set.
- Backend: `AIComponent.source` (a source-adapter id), `source_config` (an endpoint's address lives
  here as `{"url": …}`), `format`, `adapter` (the reader override / the translator), `protocol`;
  `url` is a back-compat mirror. Address/reader/translator resolution and `slot_fit` are in
  `services/components.py` (`component_address()`).
- Worker: `apps/eval/aisc_eval/references.py` (`materialise`), then the reader runs; a translator runs
  through the run door (`apps/eval/aisc_eval/door.py`).
- UI: the Adapters page (`apps/webapp/src/components/AdaptersSection.tsx`) groups by role; the
  Add-component form is the two-column **source | facet** picker.
