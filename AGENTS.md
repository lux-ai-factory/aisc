# AGENTS.md

**Read [`ARCHITECTURE.md`](ARCHITECTURE.md) before changing anything structural.** It is binding. When a
task can be done by adding a second path or by extending the existing mechanism, **extend the existing
mechanism** — even if the second path is shorter.

If you believe an invariant must change, **stop and write an ADR** in [`docs/adr/`](docs/adr/) (template in
`ARCHITECTURE.md`). Do not implement against an invariant "to be sorted out later".

## The invariants (one line each)

**Current status:** plugin subprocesses run under a narrow environment allowlist and an endpoint input
reaches its target through the run-local door (ADR 0009). Self-contained dispatch (I1) and withholding
inherited *per-run* target credentials on the non-endpoint paths remain open.

- **I1 — a run is self-contained.** Hand the worker everything at dispatch; it must finish with the
  backend **down**; the backend observes status by id; results are posted at the end.
  *Never add a mid-run call from the run path to a backend endpoint.*
- **I2 — a door, not a credential.** A plugin never receives the assessed system's secret; it calls a
  door that lives **with the run**, withholds the key, enforces the allowlist, and scrubs. Implemented for
  endpoint inputs (ADR 0009).
- **I3 — one implementation per concern.** One project/identity model, one membership, one secret store,
  one project-DB path, one component/adapter model (an endpoint is an `AIComponent`, ADR 0009). Extend
  backend/webapp; do not add a parallel model or app.
- **I4 — one app graph; features are flags, not modes.** No configuration may change `INSTALLED_APPS`,
  `MIDDLEWARE` or the URLconf. Toggle behaviour with a registered feature flag.
- **I5 — the domain is the model layer.** Own your tables via ORM models/migrations in your app; never
  query another app's tables with raw SQL; one migration tool.
- **I6 — one version cut, one audit writer.** One backend audit module (immudb) with best-effort delivery;
  immutability is enforced in app code.
- **I7 — no secret leaves the point of use.** Scrub every outbound path (plugin, artifact, log, message).
- **I8 — new moving part ⇒ ADR.** A new service, database, datastore or top-level dependency needs an ADR
  with an owner, a cost, and a removal condition.
- **I9 — boundaries on the architectural axis, not the business domain.** A repo/app/service boundary is
  justified by a **layer** (presentation, API/domain, execution, analytics), a **published artifact** (an ABI,
  a public site, a registry), or the **composition root** (the parent repo — orchestration only, **no app
  logic**) — never a business domain. A domain is a *feature inside* `backend`/`webapp`/`eval`, not its own
  stack (no own frontend + API + DB + migrations).
- **I10 — the core never depends on the optional domains.** The core (projects, components/connections,
  plugins, evaluation, runs, results) MUST run with qualification / control-objectives / controls **absent**.
  Optional domains depend on the core; never the reverse. A lean install is a **profile** of flags, not a fork.
- **I11 — one container per deployable process.** A container is one long-lived service (layer, published, or
  infra). Migrations/init are **steps**, dev tools are **profiles**, a domain is **never** split across
  containers. (The deployment view of I9.)
- **I12 — one extension point: the adapter ABI; adapters are not plugins.** The adapter ABI is the one
  pluggable mechanism for reaching an origin, a format or a live service (a **source**, a **reader** or a
  **translator**). New integration work MUST be a new adapter, or a new role on an existing adapter — never
  a parallel path. A plugin MAY ship adapters, but is not itself an integration point.
- **I13 — a component is a source plus a facet.** A component MUST compose exactly one source and one facet
  (a reader or a translator) with no adapter chaining; a facet fits a source iff the source yields the kind
  the facet consumes; the component's type derives from the facet. (See ADR 0020.)

## Before you propose a change

```bash
uv run --no-project --with pytest python -m pytest tests/architecture -q   # the architectural guards
```

A red guard is a **stop**, not a warning. If your change legitimately requires breaking an invariant,
the guard's allowlist entry plus the linking ADR is the only acceptable form.

## Map of the docs

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — **binding** invariants, enforcement, ADR process.
- [`docs/architecture.md`](docs/architecture.md) — how AISC works (descriptive; subordinate to the above).
- [`docs/adapter-model.md`](docs/adapter-model.md) — the adapter/component model (I12/I13).
- [`tests/architecture/`](tests/architecture/README.md) — small regression checks and their limitations.
- [`docs/adr/`](docs/adr/) — **the exceptions**: the only sanctioned way to change an invariant.
- [`docs/migrations/`](docs/migrations/README.md) — **per-release upgrade guides** (`vX-to-vY.md`) for
  plugin authors and agents: what changed in plugin-interface/manager, backend, eval and webapp, and
  what to do about it.
- [`docs/DEVELOPER_GUIDE.md`](docs/DEVELOPER_GUIDE.md) and [`docs/ops/`](docs/ops/) — day-to-day
  development and operations.
- `docs/archive/` — superseded planning and historical notes. **Not binding**; kept for provenance.

## Working rules for agents here

- **Extend the existing mechanism.** Ask if a change is needed, if it duplicates or overlaps existing
  code, and if an existing mechanism can be extended instead. Basic assumptions are fine; when the need is
  genuinely ambiguous, **ask a human**.
- Prefer editing an existing module over adding a new one; prefer a model over a query; prefer a flag over
  a mode; prefer a local call over a network hop; prefer a step over a container.
- Do not silence or delete a guard to make a change pass. Shrink named violation baselines as work lands;
  new detected violations must fail even while other baseline findings remain.
- Keep changes inside the app that owns the concern. If you are not sure which app owns it, ask.
- Update the nearest `README`/doc when you change behaviour — but never edit an invariant to match code;
  change the code or write the ADR.
