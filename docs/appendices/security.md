# Appendix 9: Security

Back to [How AISC works](../architecture.md).

Who may do what, where the secrets are, and the limits of what AISC protects.

## Who may do what

- **Signed in**: anyone with an account in the realm `aisc` may create a project and becomes its owner.
- **In a project**: a viewer reads, an editor changes, an owner also manages the members. The realm role `admin`
  counts as owner of every project and alone may delete a project, install a test, update a private catalogue, set a
  local test's dimensions, register connections and choose the AI assistants' models and keys.
- **Every service checks the caller itself** (see [Flows](flows.md#signing-in-and-one-request)); the gateway's check
  is not the only one.
- **Internal routes** (service to service) are refused at the gateway and need a token per caller, made by
  `scripts/secrets.sh`.

## Secrets

- **Made at install** by `scripts/secrets.sh` into `env.secrets`, never committed: database passwords, tokens between
  services, signing keys.
- **Entered in the pages** (connection secrets, helper model keys, the AI assistants' keys): encrypted in the
  project's database with `PLATFORM_SECRETS_KEY` (a list, newest first, so it can be rotated) and never shown again.
- **During a test run**: the assessed system's secrets stay in the platform, which adds them to each call; a test
  holds only a short-lived run key (12 hours by default, `CONNECTIONS_RUN_KEY_TTL_S`, ending with the run). A helper
  model's key is given to the test, which calls the helper model itself.

## Network

- Only 80, 8100 and 8188 are published (443 on an https install); each sends an anonymous request to sign in.
  Keycloak is on `127.0.0.1:8081`. Databases, queues and storage publish nothing unless `AISC_ADMIN_PORTS=on`.
- **Calls to the assessed system** go to public addresses; internal or private ones are refused unless the project
  allows that host (Manage > Components and connections) or the stack does (`CONNECTIONS_ALLOWED_HOSTS`). The
  stack's own services, loopback and cloud metadata addresses can never be allowed from the page.
- **Test code is not sandboxed.** The worker that runs it is on the `backend` network with the platform, the
  databases and the queues. The platform's doors keep the assessed system's secrets away from a test, and the
  address checks protect an honest test from a wrong connection, but a malicious test can reach any service on that
  network. Install only tests you trust: installing takes the admin role for that reason, and builds run without
  secrets.
- **Superset's cache** is on a network of its own, because Superset unpickles what it reads from it.

### Where a target lives (addressing)

A component's URL is opened **from the run's worker (the door)**, not from your browser and not from
the host. So the same hostname means different things in different places:

| the target runs… | address to use | notes |
|---|---|---|
| on the run itself (the door, a plugin helper) | `127.0.0.1` / `localhost` | **never a target** — the door refuses loopback |
| in another container (the compose network) | the **service name**, e.g. `http://dev-targets:8090` | an *internal* host → allow it for the project |
| on the **host machine** | `http://host.docker.internal:<port>` (on Linux add `extra_hosts: ["host.docker.internal:host-gateway"]` to the worker) | an *internal* host → allow it for the project |
| on the public internet | the URL | no allowlisting needed |

`localhost` inside a run is the **container**, so it never reaches a service on the host — use
`host.docker.internal`. Private, LAN and host addresses are **internal**: the door refuses them until
the project lists them (Manage → **Allowed internal hosts**); loopback, cloud-metadata addresses and
the stack's own service names can **never** be allowed. (A plugin's *own* tool calls are not the
assessed system and do not go through the door, so they are not subject to this list — but the same
addressing applies inside the run.)

## TLS and private CAs

- **Public endpoints need nothing.** OpenAI, OpenRouter and the like present publicly-trusted certificates; the
  image's trust store already has the roots.
- **A self-hosted endpoint behind a private or self-signed CA** — an internal LiteLLM, a corporate CA, a university
  root — is refused by the run door with a TLS error (`certificate verify failed: unable to get local issuer
  certificate`), and the test fails with `502`. Trust that CA at the deployment:
  1. Build a PEM bundle of the **system roots plus your CA** — a *bundle*, not your CA alone, because `SSL_CERT_FILE`
     *replaces* the default store:
     ```bash
     cat /etc/ssl/certs/ca-certificates.crt your-ca.crt > aisc-ca-bundle.pem
     ```
  2. Make it readable to the **eval worker** and point `SSL_CERT_FILE` at it (compose: a read-only volume plus an
     environment entry on `aisc-eval-worker`):
     ```yaml
     aisc-eval-worker:
       environment:
         SSL_CERT_FILE: /etc/ssl/certs/aisc-ca-bundle.pem
       volumes:
         - ./aisc-ca-bundle.pem:/etc/ssl/certs/aisc-ca-bundle.pem:ro
     ```
  The worker forwards `SSL_CERT_FILE` (and `SSL_CERT_DIR`) to the run door, which is the process that calls the
  assessed system — so no per-test configuration is needed. Listing models from such an endpoint is a separate path
  (the backend): see `MODEL_LISTING_SSL_VERIFY`.
- **Why the environment is the right channel here.** A CA certificate is **public** — a trust anchor, not a
  credential — so handing it to the door by environment is fine, and the test process seeing it is harmless. (The
  door and the test are separate subprocesses of the worker that share one allowlisted environment, and the door's
  environment is a *subset* of the test's; nothing secret may reach the door by environment. The assessed system's
  key goes to the door on **stdin** instead.)
- **Mutual TLS is not this.** A client certificate's **private key** is a secret: it must never reach the test
  process, so it cannot go by environment (nor by a file the test can read). Hiding it needs the per-run credential
  isolation that is still deferred — not supported yet.

## Record of who did what

Every write through the gateway is witnessed and every change writes an event in the same transaction, relayed into
the project's immudb database ([Flows](flows.md#the-ledger)). Entries are checked before they are shown, and an
export can be checked offline. The ledger holds person references, never names; the link to the person can be
erased ([Manage](manage.md#logs)).
