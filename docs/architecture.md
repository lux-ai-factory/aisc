# How AISC works

This document explains what AISC is for, the four steps of an assessment and how the software behind them fits
together. The [README](../README.md) says how to install it.

## The idea in one paragraph

A project in AISC is the assessment of one AI system. The team first writes down what the system is and what can go
wrong with it (step 1), then decides which control objectives it must meet (step 2), then picks the tests and
checklists that will show whether it does (step 3), and finally runs them, links each objective to its evidence and
reports on it (step 4). Each step reads what the previous one produced, so the report can say, for one version of the
system: these are its risks, these the objectives they call for, this is the evidence for each objective, and this is
what the evidence shows.

## The four steps and their purpose

| Step | Question it answers | What you do | What it produces | Who uses that next |
|---|---|---|---|---|
| **1. Qualify the AI system** | What is this system, what is it made of, and what can go wrong with it? | Answer the questionnaire (by default the Annex IV points 1 and 2), list the components, describe the risks; optionally prefill from a document and let an AI assistant suggest additions | The **AI card**, versioned (v1, v2, ...): the system, its components and its risk chains | Step 2 reads its risks; step 4 assesses the system or one of its components; the report shows it |
| **2. Set control objectives** | Which control objectives must this system meet, and which matter most? | Rate each risk (impact x likelihood), link risks to objectives (by hand or with an AI assistant), choose the priority objectives | The **risk and control matrix**: rated risks, the objectives each one calls for, a priority score per objective, the priority objectives | Step 3 filters the catalogue by the objectives' dimensions; step 4 and the report use the selected objectives |
| **3. Choose tests and checklists** | Which tests and checklists will produce the evidence? | Choose the project's catalogue once (public or private), filter it, install tests and checklists | Tests installed in the engine, checklists installed in the controls feature | Step 4 runs and answers them |
| **4. Collect evidence** | What do the tests and the answers show, which objective do they prove, and how is it reported? | Answer the checklists, run the tests, look at the results, link each objective to its evidence on the Evidence map, compose and download the report | Checklist answers, test runs and their results, the Evidence map (reviewed by a second person), reports (PDF or Word) | The people who read the report |

**Step 1 does not decide the system's AI Act risk class.** Annex III classification is a legal judgement, which AISC
leaves to people: the questionnaire lets you tag the Annex III areas that apply, and whoever composes the report
states the class in its Risk classification block ("Not determined" by default).

**The AI card version ties the steps together.** Every save in step 1 makes a new version of the card; earlier
versions stay readable and can no longer change. Step 2 makes one assessment per version. In step 4 every checklist
answer and every test run is stamped with the version that was latest when it was made; the Evidence map and the
reports are per version. So everything in a report is about one version of the system.

## Architecture

```mermaid
flowchart TB
    B[Browser] -->|sign in| KC["keycloak (/auth)"]
    B --> GW["caddy"]
    GW -->|"web UI"| WEB["aisc-webapp (React)"]
    GW -->|"/api/* and /admin"| BE["aisc-backend (Django)"]
    GW -->|"/flower/*"| FL["aisc-eval-flower"]
    WEB -->|"/api/*"| BE
    BE -->|queue| W["aisc-eval-worker (Celery)"]
    W -->|"run pass; the test calls a run-local door"| DOOR["run-local door"]
    DOOR -->|"forwards to the connection"| SYS(("the AI system<br/>being assessed"))
    BE --> M[("minio")]
    BE --> DB[("postgres")]
    BE --> IM[("immudb")]
```

AISC runs as a single webapp and a single backend, with an evaluation worker, behind one reverse proxy.

### 1. Gateway and sign-in

`caddy` is the way in. It serves the webapp, forwards `/api/*` and `/admin*` to `aisc-backend`, `/flower/*` to
`aisc-eval-flower`, and `/auth/*` to `keycloak`, which the browser reaches same-origin. One sign-in covers every
path. The backend checks the caller itself on every request, so the gateway is not the only guard.

### 2. The webapp and the backend

`aisc-webapp` is the React frontend: the four assessment steps, the Collect-evidence hub, the Evidence map, the
Results page and the project settings. It talks to the backend only.

`aisc-backend` is the Django application and the API. It owns:

- **projects and roles**: each project's members are owners, editors or viewers; the realm role `admin` counts as
  owner of every project and holds a few powers of its own (deleting a project, installing a test);
- **the AI card versions**;
- **the project's catalogue** and the installs it starts;
- **components**: the datasets, models and endpoints a run may use, each a source plus a facet (a reader that parses
  bytes, or a translator that speaks a target's protocol), together with the connections and helper models;
- the **AI assistants'** models and keys for steps 1 and 2;
- **the Evidence map**, the data of the Collect evidence and Results pages, and the dashboards;
- the **ledger**: who did what, kept in `immudb`.

The qualification and controls features (EU AI Act qualification, system cards, AI-compliance checklists, control
objectives, evidence map and reporting) are part of this webapp/backend, gated by feature flags. There is no
separate launcher or per-step service.

### 3. Running tests

A test is a Python plugin built on the plugin interface (`shared/plugin-interface`); the plugin manager
(`shared/plugin-manager`) discovers, loads and runs it.

Running it: `aisc-backend` records the run and queues it (through `rabbitmq` and `redis`); `aisc-eval-worker` installs
the test in a fresh environment, runs it and sends the results back to `aisc-backend`, which keeps them in the
project's database and in `minio`.

A test never holds the secrets of the system it assesses. It calls a run-local door (OpenAI-compatible, A2A, Open
Inference Protocol, or a plain "ask") with a short-lived run key, and the door forwards the call to the connection
registered under Manage, adding the secrets and holding it to the allowed hosts and the timeout. A system that
speaks none of these protocols is reached through an endpoint adapter. Models a test uses as tools (a judge, an
attacker, a grader) are helper models, registered apart and never what is assessed.

### Where data is kept

In short: `postgres` holds the platform's database, `minio` the uploaded datasets and models and the files tests
write, the package registry the test packages, `immudb` the ledger, `keycloak` the accounts.

## Reading further

- The [README](../README.md) for installing and running the platform.
- The [Developer Guide](DEVELOPER_GUIDE.md) for building from source and developing plugins.
- The [migration guides](migrations/README.md) for what changed between releases.
- The [adapter model](adapter-model.md) and the [ADR index](adr/README.md).
- Each submodule's README, for the application's own internals.
