# The adapter model

> One ABI, three roles. A data component is a **source** + a **reader**. Decision record:
> [ADR 0015](adr/0015-the-adapter-model.md); related: [0009](adr/0009-components-adapters-and-the-run-door.md),
> [0011](adr/0011-trim-the-standard-adapter-library.md), [0012](adr/0012-drop-resource-component-type.md),
> [0013](adr/0013-data-component-origin-and-format-adapter.md), [0014](adr/0014-source-is-an-adapter-kind.md).

## The roles

There is **one pluggable extension point** — the adapter ABI in `aisc_plugin_interface.adapters` — with
three roles:

| Role | Kind | What it does | What it shows |
| --- | --- | --- | --- |
| **Source** | `source` | fetches the bytes (an origin) | its declared inputs (URL, token, …) |
| **Reader** | `data` | parses bytes (a file format) | `reads` → `produces` |
| **Endpoint** | `endpoint` | talks to a live service | `speaks` → `serves` |

There is **no separate source plugin system**: a source is discovered, catalogued and rendered exactly
like a data/endpoint adapter. (The Adapters page groups the catalogue by these roles.)

## Composition: a data component is a source + a reader

A **data component** (a model or a dataset) composes:

- a **source** — its **origin**, where bytes come from (`upload`, `http`, a plugin's own downloader); and
- a **reader** — its **format**, how those bytes are read (`csv`, `parquet`, `onnx`, …).

**Origin and format are orthogonal.** A source never parses; a reader never fetches. The worker
**materialises** the source into bytes, then the reader runs on those bytes.

```
component (dataset | model)
├── source   (origin)   upload | http | playground…     ──►  bytes / a file
└── reader   (format)   csv | parquet | onnx | …        ──►  a value the plugin reads
```

- The **reader is chosen by the file format** — auto-picked from the installed readers, and
  overridable when several readers read the same format. In the UI the format is *derived*, not chosen.
- The **source is chosen by the component's origin.**
- A reader with no source is fed by the component's source; a source with no reader has its reader
  derived from the file format and selectable later.

## An upload is just an origin

An uploaded file is **not** special: it is an origin backed by object storage. The worker always
**materialises** bytes first (an upload, an HTTP(S) download, a plugin's downloader), then the reader
runs; a plugin only ever sees a file or bytes.

## Context, not a field

A source sometimes needs to know the component's **Type** — e.g. Hugging Face resolves `datasets/…` for
a dataset but a model repo for a model. That is passed as **context** from the component (its Type),
**never** a user-entered source field, and never a second column. The built-in `upload`/`http` sources
ignore it.

## What it is not

- **No adapter chaining.** A source does **not** call a reader; the component composes them. One source
  and one reader per data component.
- **Adapters are not plugins.** An evaluation plugin is evaluation logic; it may *ship* adapters, but an
  adapter is not a plugin and a plugin is not an adapter.
- **Endpoints are different.** An endpoint talks to a live service during the run, behind the run door
  (ADR 0009); a data source is materialised **once**, before the run. An endpoint is never composed with
  a reader.
- **Secrets stay at the point of use.** A source's token lives in the project secret store and is
  decrypted only where it is used — never stored in the descriptor, returned by the API, or handed to a
  plugin (I2/I7).

## Where this lives in code

- ABI + built-ins: `shared/plugin-interface/src/aisc_plugin_interface/adapters/`
  (`source.py`, `data.py`, `endpoint.py`, `base.py`).
- Catalogue: `shared/plugin-manager` emits each adapter with its `kind` (`source`/`data`/`endpoint`).
- Backend: `AIComponent.source` (a source-adapter id), `source_config`, `adapter` (the reader
  override), `format`; reader resolution is `services/components.py`.
- Worker: `apps/eval/aisc_eval/references.py` (`materialise`), then the reader runs unchanged.
- UI: the Adapters page (`apps/webapp/src/components/AdaptersSection.tsx`) groups by role; the
  component form picks a source and derives the reader.
