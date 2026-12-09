# AISC — architecture invariants (binding)

> **Status: binding.** This file is normative. `MUST` / `MUST NOT` are not stylistic.
> [`docs/architecture.md`](docs/architecture.md) *describes* how AISC works today; this file says what
> must stay true. **When they disagree, this file wins and `docs/architecture.md` is out of date** —
> fix the description, not the invariant.

## Why this file exists

AISC has a handful of load-bearing architectural decisions. They were made deliberately, are understood
by some of the team, and are **not written down anywhere that a contributor or an agent reads first**.
The result is predictable: someone needs a feature, takes the shortest path that ships, and the shortest
path quietly re-implements a concern, adds a callback, or stands up a second store — accruing debt that
is expensive to remove later.

A contributor familiar with the codebase would have recognised the feature as a *variation of an existing
mechanism* and implemented it inside that mechanism. This file is how we give everyone — human or agent —
that recognition, and how we make non-compliance **fail a check** instead of quietly merging.

**The design goal of every rule below is the same:** one way to do each thing, at the layer that already
owns it, with the smallest number of moving parts.

## How to use this file

- **Read it before you change anything structural.** If a change touches a service boundary, a
  database, a secret, a run, or a plugin, it touches an invariant.
- **Find the invariant your feature is a variation of, and extend that.** Do **not** add a second path.
- **If you believe an invariant must change, stop and write an ADR** (see [Changing the architecture](#changing-the-architecture)).
  A PR that breaks an invariant without an ADR is rejected — that is the whole point of this file.
- **Run the guards before proposing a change** (see [How compliance is enforced](#how-compliance-is-enforced)):
  `uv run --no-project --with pytest python -m pytest tests/architecture -q`.

---

## The invariants

### I1. A run is self-contained — the worker never needs the backend to finish it

> **A run is handed everything it needs at dispatch, then completes on its own.** The eval worker MUST
> receive, with the run, every input it will use: the evaluation and its tests, their inputs, the dataset
> and model bytes, the connection descriptors (URLs) with a run-scoped secret, the helper-model keys, and
> the project settings. During the run the worker MUST NOT depend on the `aisc-backend` API being
> up. The backend observes the run's **status by id** (the queue's result backend); when the run is done
> the eval module **posts its results** (measures, artifacts, final status) to the backend to store.

**Why.** A run can be long. Deployments, restarts, and outages happen. If the worker needs the backend
mid-run, then a backend restart fails or stalls every in-flight run, and every run is exposed to a network
hop it does not need. Making the run self-contained turns "the backend was restarted" from an incident
into a non-event: the run finishes; the results are posted when the backend is back.

**Status (ADR 0003).** Dispatch reads the run's inputs from the backend **before** handing them to
`run_plugin`: `apps/eval/aisc_eval/dispatch.py` calls `get_evaluation_inputs`,
`get_dataset_file_content` and `get_model_file_content` (`aisc_eval/service/api_client.py`). Once
dispatched, `run_plugin` writes to its own workspace and the queue's result backend, then a single
post step sends measures, artifacts and status. Making **dispatch itself** self-contained — plus
worker-loss recovery and retry hardening — is the open work; the dispatch-time reads are recorded as a
known, baselined finding (they are dispatch, not mid-run).

**Broken when (the tell).** Someone adds a call from the run path to a backend HTTP endpoint,
or injects a service address/credential that only resolves while that service is up. If a reviewer can
say *"and if this service is down, the run still finishes"* and the answer is no, I1 is broken.

**Correct shape.** `run_plugin` receives a **self-contained job payload**; it writes intermediate state to
its own workspace and the queue's result backend; a single `post_results` step sends measures, artifacts
and status at the end (idempotent, retried). See [the worked example](#worked-example-the-worker-rule-i1).

### I2. A plugin reaches a system through a door, not a credential

> **A plugin MUST NOT be given the credential of the system it assesses.** It calls a **door** that speaks
> its protocol; the door (a) withholds the key, (b) enforces the project's allowlist and timeout, and
> (c) scrubs the answer. The door MUST live **with the run**, not on a shared service — otherwise it
> re-introduces I1.

**Why.** Plugins are catalogue code and run arbitrary Python; a plugin given the target key can exfiltrate
it. Handing the plugin a short-lived door instead keeps the key out of the plugin process and gives a
single place to enforce the allowlist — at the cost of one *local* hop, which is free. This is the
existing `@system_under_test` design; it only works if the door is in the worker.

**Today.** The door is implemented for **endpoint inputs** (ADR 0009): the eval worker starts a
loopback door beside the plugin, hands the plugin a door URL and a run token, and holds the real key
itself. The plugin is unchanged. The door enforces the allowed-hosts rule (shared with the backend)
and scrubs the key from every answer.

**Broken when.** A plugin environment contains a target/connection secret (`AISC_TARGET_API_KEY` and the
like), or the plugin is pointed at a URL that is not the run's own door.

**Current status.** Plugin subprocesses run under a narrow environment allowlist: they do not inherit
worker-wide service secrets, and an endpoint input reaches its target through the run-local door (ADR
0009). Self-contained dispatch (I1) and withholding inherited *per-run* target credentials on the
non-endpoint paths remain open.

### I3. One implementation per concern

> **A concern the backend or webapp already owns MUST NOT be re-implemented.** One project/identity model,
> one membership check, one secret store, one project-database path, one component/adapter model (an
> endpoint is an `AIComponent` reached through one adapter mechanism, ADR 0009), one auth, one test story.
> New work **extends** the backend/webapp; it does not add a second application or a parallel model.

**Why.** Every second implementation is a place to fix the same bug twice, a schema to keep in step, and
two answers to "what is a project?". The cost compounds; the duplication is what makes the system hard to
change.

**Today.** The concern lives in one place: `apps/backend/aisc_backend` owns the project/identity model,
membership, the secret store, the project-database path and the component/adapter model; the webapp
consumes it over the HTTP API.

**Broken when.** A new module answers a question another module already answers, or a new service holds
state another service already holds.

### I4. One application graph; features are flags, not modes

> **`INSTALLED_APPS`, `MIDDLEWARE` and the URLconf MUST NOT change with configuration.** A behaviour that
> differs between deployments is a named **feature flag**, read at the point of use, recorded in one
> registry, validated at startup. A fresh install works with **no flags set**; flags opt in.

**Why.** A mode that rewrites the application graph creates two apps that are each half-tested, and hides
the real knob ("authenticate locally") behind a deployment identity. Independent features should toggle
independently.

**Today.** One feature-flag registry (`apps/backend/aisc_backend/flags.py`) is the contract; there is no
deployment-mode module and settings do not branch on a mode.

**Broken when.** Settings branch on a mode, or a second copy of the mode contract appears.

### I5. The domain lives in the model layer; one migration tool

> **Tables are owned by an app's ORM models and its migrations.** An app MUST NOT read or write another
> app's tables directly, and MUST NOT carry a second migration tool. Cross-app reads go through an API or
> a model, never through hand-written SQL against another app's schema.

**Why.** Models and migrations are how schema change is made safe and reviewable. Raw SQL across a
boundary has no migration, no type check and no owner: a change on one side silently breaks the other, and
the two apps cannot in fact deploy independently.

**Today.** Django owns AISC's relational tables through the apps' models and migrations — one migration
tool; no cross-schema raw SQL remains.

**Broken when.** A query names another app's table/schema from outside that app.

**Within a layer.** A table-owning app also owns the layer code that serves its tables — routers,
services, schemas, repositories and tests. That is code organisation inside the layer, not a new
repo, service or boundary. The one URLconf remains the composition root and every app stays installed.

**Scope (ADR 0001):** Django owns AISC's relational domain tables. The immudb audit store keeps its own
provisioning mechanism, and third-party services keep their upstream metadata migrations.

**Project isolation (ADR 0003):** deny-by-default shared ORM query scoping and role checks enforce tenancy
across core and optional-domain reads, writes, related-object references and downloads. PostgreSQL RLS is
a possible later improvement, not a required mechanism.

### I6. Every governed change is versioned from one place, and ledgered

> **A version is cut in exactly one place, its immutability is enforced in application code, and every
> governed change uses the one backend audit writer.** A report names the version it is about.

**Why.** The version is what ties the steps together and makes a report defensible; if any step can cut
or mutate it, the guarantee is gone. The one audit store records governed actions.

**Today.** Versions are rows in the app's database, cut through the one code path; immutability is
enforced in application code, not only in a trigger.

**Broken when.** A second code path writes a version, or an invariant lives only in a trigger.

**Delivery (ADR 0001):** the audit implementation is `aisc_backend.audit` + immudb. Audit calls are
best-effort: an immudb failure can lose an event without rolling back the business action; guaranteed
delivery and atomicity across Postgres/immudb are not promised. There is no separate ledger, witness,
outbox or relay, and the audit writer is a module rather than a Django app with its own Postgres tables.

### I7. No secret leaves the point of use

> **A secret is decrypted only where it is used, and MUST NOT appear in a plugin, an artifact, a log or a
> message.** Answers and errors are scrubbed. A run record names the plugin and the adapter used — never
> their secrets.

**Why.** The scrub layer is the difference between a leak and a non-issue; it only holds if it is applied
on every path that can carry a secret outward.

**Broken when.** A new outbound path (a log, an artifact, an error, a message) is added without the scrub.

**Current status.** Plugin child environments exclude worker service secrets (narrow allowlist). Feature
APIs, reports, logs and artifacts omit secrets; withholding inherited *per-run* target credentials on the
non-endpoint paths is covered by the run-local door (I2).

### I8. A new moving part needs a decision record

> **A new service, database, datastore or top-level dependency requires an ADR** that names the owner, the
> cost, and the condition under which it is removed. Prefer fewer moving parts; every one is something to
> build, start, monitor, secure, migrate and eventually delete.

**Why.** The biggest source of complexity is the number of moving parts that arrive one at a time without a
recorded cost.

### I9. A boundary follows the architectural axis, never a business domain

> **A repo, app or service boundary MUST be justified by an architectural concern (a layer), a
> published/external artifact (an ABI, a public site, a registry), or the composition root (the repository
> that deploys, tests and versions the parts, holding **no application logic**) — never by a business
> domain.** A business domain — a new assessment step, "qualification", "controls" — MUST be a *feature
> inside* the layer that already owns it: the UI in `webapp`, the API and models in `backend`, the execution
> in `eval`. A domain module MUST NOT re-implement a layer it could use from that layer's repo.

**Why.** A domain slice ships its own frontend + API + DB + migration tool, so it duplicates the layers (I3)
and leaves nowhere for the cross-cutting concerns — project, membership, secrets, ledger, version,
`AIComponent` — to live. One repo per layer gives each concern a single owner; a domain then *composes*
the layers instead of copying them.

**Today.** The domains — qualification, controls, control-objectives — are features **inside** the layer
repos: their models and routers live in `apps/backend/aisc_qualification`, `aisc_controls`,
`aisc_control_objectives`, their UI in `webapp`, their execution in `eval`. `catalogue` is a separate
**public website** (a published artifact), and the shared ABIs are `shared/plugin-interface`,
`plugin-manager` and `report-plugin-interface`.

**Broken when.** A new repo/submodule is created to hold a *feature* instead of a layer, or a layer is
re-implemented for one domain — a second API, a second DB connection/migration tool, a second frontend, a
second auth. **The tell:** a module carrying a `package.json` *and* a schema/migration *and* an HTTP API is a
domain slice.

**Correct shape.** One repo per **layer** (`backend`, `webapp`, `eval`, `results-dashboard`); one per
**published artifact** (`catalogue` the public site; `shared/plugin-interface`, `plugin-manager`,
`report-plugin-interface` the ABIs); and the **composition root** (the `aisc` parent repo: compose, CI/CD,
deployment, e2e, docs — **no application logic**). Business domains are features inside the layers.

### I10. The core never depends on the optional domains

> **A core capability MUST NOT depend on an optional domain.** The **core** — projects, components/connections,
> plugins, evaluation, runs, results/visualizer — MUST work with the optional domains (qualification,
> control-objectives, controls) **absent**. An optional domain MAY depend on the core; the core MUST NOT depend
> on an optional domain, and the split MUST NOT be a deployment mode (I4).

**Why.** Some users — researchers — want only the core: write a plugin, run it, see the results. They are not
interested in qualification, control objectives or controls. If the core depends on a compliance step, that
lean install is impossible without a fork. A one-way dependency makes "the core alone" a supported
configuration, not a stripped-down build.

**Today.** The optional domains are apps inside the `backend` layer (`aisc_qualification`, `aisc_controls`,
`aisc_control_objectives`), not separate services; the core paths do not import them. A core-alone
acceptance test is the check to add.

**Broken when.** A core module imports or reads an optional domain, or a compliance step is required for a run
to execute. **The test:** start the core alone and run an evaluation — it MUST work.

**Correct shape.** The core is the base; each compliance step is an optional module layered on top, gated by a
feature flag (I4). Dependencies point coreward.

### I11. One container per deployable process

> **A container MUST run exactly one long-lived deployable process** — a layer service, a published service, or
> an infra service. **Migrations, grants and setup are steps, not containers** (they run once through the one
> migration tool, I5, or an init hook). **Dev/admin/observability tools are opt-in profiles**, never
> default. **A business domain MUST NOT be split across containers.**

**Why.** Every container is a moving part (I8) to build, start, monitor, secure, migrate and delete. A fleet of
one-shot containers and per-domain fragments cannot be reasoned about. A per-domain `*-migrate` container is
also a per-domain migration tool (I5) in costume. This is the *deployment* view of I9 — the container count is
the repo count seen from the other side, so the two are split and fixed on the same axis.

**Today.** The deployable services run one process each; migrations run as a start command in the backend
service rather than as a `*-migrate` step container. Dev/observability tools (e.g. the flower dashboard) stay
in the dev compose.

**Broken when.** A service's `command` exits; a container is named `*-migrate` / `*-setup` / `*-grant`;
or a domain is split into peer containers.

**Correct shape.** Layer services + published services + necessary infrastructure, plus opt-in tools.
Migrations/init run **once, as a step**. Superset keeps its own isolated `dashboard-redis` (ADR 0001): its
pickle-backed cache must not be writable by evaluation plugins. Container count is not an acceptance target.

### I12. One extension point: the adapter ABI; adapters are not plugins

> **New integration work MUST be a new adapter, or a new role on an existing adapter — never a parallel
> path.** The adapter ABI is the one pluggable mechanism for reaching an origin, a format or a live
> service, with three roles: a **source** (an origin — fetches bytes or holds a live address), a **reader**
> (the `data` kind — parses bytes for a file format), and a **translator** (shown to users as an
> **endpoint** — talks to a live service). A plugin/service MUST NOT grow its own bespoke fetch, per-plugin
> client, or a second adapter registry/mechanism.

**Why.** One mechanism means one catalogue, one discovery, one form and one compatibility rule, so "what
can this talk to" has a single answer. A parallel path is a second place to fix the same bug and a second
model to keep in step (I3).

**Adapters are not plugins.** An evaluation plugin **MAY ship adapters**, but a plugin is not itself an
integration point.

**Broken when.** A plugin/service grows its own way to reach a system or parse a format instead of
declaring an adapter, or a second adapter registry/mechanism appears.

### I13. A component is a source plus a facet, and a facet fits a source by kind

> **A component MUST compose exactly one source and one facet — a reader (bytes → a value) or a translator
> (a live address → an endpoint) — with no adapter chaining.** A facet **consumes** a kind: a reader
> consumes bytes, a translator consumes an address. A source declares what it **yields** (bytes and/or an
> address). A facet fits a source iff the source yields the kind the facet consumes. A component's type is
> derived from the facet's produced kind (a reader → dataset/model; a translator → endpoint); the stored
> `component_type` is kept only so a value fits its slot.

**Why.** The two-column model is the same mechanism as the adapter ABI, not a second one: it makes
"where it comes from" and "how it is used" orthogonal and reviewable, and it keeps origin, format and
protocol from being conflated.

**Shape.** Origin and format are orthogonal: the source by the **origin**, the reader by the **file
format** (auto-picked; overridable), the translator by the target **protocol**. An adapter may fill one or
both columns (one class with several roles; the manifest reports its `roles`). The worker **materialises**
a source to bytes, then the reader runs — an **upload is just another origin**; a source may be passed the
component's **Type as context** (never a user field). A translator is live behind the run door; data is
materialised once; a secret stays at the point of use (I2/I7). The `url` source yields **both**, so it
feeds a reader or a translator; the reachability/kind check (ADR 0019) guards a file/live-service mismatch.

**Broken when.** A component has two sources or two facets, adapters chain, a facet is paired with a
source that does not yield its consumed kind, or a component's type is chosen independently of its facet.

See [ADR 0009](docs/adr/0009-components-adapters-and-the-run-door.md),
[ADR 0015](docs/adr/0015-the-adapter-model.md), [ADR 0016](docs/adr/0016-two-columns-source-and-facet.md),
[ADR 0019](docs/adr/0019-generic-source-and-facet-composition.md),
[ADR 0020](docs/adr/0020-the-adapter-model-as-binding-invariants.md) and
[`docs/adapter-model.md`](docs/adapter-model.md).

---

## Worked example: the worker rule (I1)

This is the rule every other invariant is a template from.

**What the rule means.** A run is a job, not a conversation. The backend *dispatches* it and *observes*
it; it is not in the loop.

```
backend ──(dispatch: the whole job, incl. bytes + run-scoped secrets + descriptors)──▶ worker
backend ◀──(observe: status by task id)── queue result backend
worker  ──(run to completion; the plugin calls the run's own door)──▶ system under test
worker  ──(on finish, post: measures, artifacts, final status)──▶ backend  [the only run→backend call]
```

**The anti-pattern it rules out.**

```
worker ──(mid-run: fetch request/inputs/files; mark status)──▶ backend     ← breaks I1
plugin ──(every assessed call + run pass)──▶ shared service door ──▶ system   ← breaks I1 (and I2)
```

**Current gap.** Dispatch reads the run's inputs from the backend before handing them to `run_plugin` (the
I1 status above) — the one place the backend is in the loop. Everything else already runs from the
dispatched payload, and the plugin calls the run's **own** door rather than a shared service.

**The acceptance test (ADR 0003).** With the job dispatched, take the backend's API URL away (point it at
a black hole / stop the container) and run a real evaluation: **the run MUST complete and produce its
measures.** Then restore the backend and assert the results post. That single test fails the moment
someone re-introduces a mid-run call.

## How compliance is enforced

Agent instructions and human review own architectural judgement. A small set of automated regression
checks complements them: tests catch repeatable mistakes, not whether an architecture is good. A new
bespoke checker for each invariant is not a prerequisite.

1. **`AGENTS.md` (root).** The first file a coding agent reads: one line per invariant, the command to run
   the guards, and the instruction to stop and write an ADR rather than break one. (Also summarised in
   `CONTRIBUTING.md` for people.)
2. **Mechanical guards — `tests/architecture/`** (pytest). The authoritative table is
   [`tests/architecture/README.md`](tests/architecture/README.md). Today `test_invariants.py` holds the
    checks; the list below identifies candidate behavioural checks to add with the owning feature,
    rather than a mandatory tooling project:
    - **I1** `test_i1_worker_does_not_fetch_from_backend_midrun` (named baseline under ADR 0003) +
     the acceptance test (backend unreachable → the run completes and posts).
    - **I2** the plugin child gets no worker-wide service secrets; the plugin receives a run-local door
      instead of a target/connection credential.
   - **I3** `test_i3_plugin_interface_is_independent` · `test_i3_eval_worker_has_no_backend_import` ·
     `test_i3_one_project_database_module` + *to write* one-ledger and no-domain-UI.
   - **I4** `test_i4_one_deployment_contract` + *to write* `INSTALLED_APPS`/`MIDDLEWARE`/URLconf
     identical across flag combinations.
    - **I5** feature checks — no cross-owner table access; Django owns product relational migrations;
      respect ADR 0001's existing immudb and third-party metadata exceptions. New domain apps own tables.
   - **I7** *to write* — extend the existing scrub tests.
   - **I9** `test_i9_no_domain_slice_module` + *to write* no product UI outside the `webapp`.
   - **I10** *to write* — the core imports no optional-domain package; the core alone runs an evaluation.
    - **I11** `test_i11_no_step_containers` (named baseline) — no new step service; preserve the
      justified Superset cache isolation.
    - **I12 / I13** — *candidate*: no second adapter registry (I12); no component with two sources or two
      facets, and no facet paired with a source that does not yield its consumed kind (I13).
3. **Import contracts** where useful; an extra tool is not required up front. The concrete DAG:
   `plugins` → `aisc_plugin_interface` only; `aisc_eval` → **not** the backend's
    internals; `webapp` → the backend's HTTP API only; `shared/*` is acyclic. Python import checks do
    not enforce JavaScript/TypeScript dependencies; review those with the frontend's tooling.
4. **CI.** Run the small architecture suite alongside feature tests. Require the relevant checks for
    merge; no claim is made that a green heuristic suite proves every invariant.
5. **Ownership + review.** `CODEOWNERS` on the boundary files; a PR-template line: *"Does this change break
   an invariant? If yes, link the ADR."*

**Existing violations** are itemised baselines (ADR 0001). New detected findings fail normally; only known
findings are expected failures. A cleared baseline passes; remove its retired entries.

**Exceptions** are allowed but explicit: a **temporary allowlist entry** in the relevant guard, with an
issue link and an expiry, plus an ADR. An allowlist entry without an expiry is itself a smell.

## Changing the architecture

Architecture changes go through a short **ADR** in [`docs/adr/`](docs/adr/):

```
# NNNN. <title>
Status: proposed | accepted | superseded by NNNN
Invariant: I<n> (changed or waived)
Context: what forces the change
Decision: what we will do
Consequences: cost, owner, and the condition under which we would remove it
```

An ADR is what turns "an individual ran ahead" into "the team decided". The guard is then updated with the
ADR's id. This is intentionally heavier than a code change and lighter than a meeting.

## Pre-flight checklist (paste into a PR)

- [ ] I read the relevant invariant and my change **extends** the existing mechanism (I3).
- [ ] **New integration** — if this reaches a system or parses a format: is it a new adapter or a new role
  on an existing adapter, not a bespoke fetch or per-plugin client (I12)? Does a component still compose
  exactly one source and one facet (I13)?
- [ ] **I1/I2** — does the run still finish with the backend down, and does a plugin reach its target only
  through the run-local door rather than a credential?
- [ ] **I4** — if this changes settings: is it a flag at the point of use, not a mode?
- [ ] **I5** — if this touches data: is it an ORM model/migration in its owning app, not raw SQL across a boundary?
- [ ] **I7** — if this can carry a secret: is it scrubbed?
- [ ] **I8** — if this adds a service/database/store/dependency: is there an ADR?
- [ ] **I9** — if this adds a repo/app/module: is the boundary a **layer** or a published **ABI**, not a
  business domain? Is the domain a feature inside `backend`/`webapp`/`eval`?
- [ ] **I10** — if this touches the core: does the core still run with the optional domains absent?
- [ ] **I11** — if this adds a container: is it **one long-lived process**, not a step (`*-migrate`/`*-setup`),
  a dev tool, or a domain fragment?
- [ ] `uv run --no-project --with pytest python -m pytest tests/architecture -q` passes (or the ADR/allowlist explains why not).
