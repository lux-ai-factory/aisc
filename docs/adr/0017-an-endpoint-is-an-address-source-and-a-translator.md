# 0017. An endpoint is an address source + a translator

**Status:** accepted
**Invariant:** I3 — one implementation per concern; **no invariant waived**. Completes
[0016](0016-two-columns-source-and-facet.md): the two columns become **symmetric** for endpoints and
data. **Amends [0010](0010-adapter-declared-inputs.md)**: the endpoint's address is no longer the
endpoint adapter's input.
**Owner:** AISC project owner
**Date:** 2026-12-07

## Context

ADR 0016 made a component a **source + a facet**, but the endpoint case was only half-realised: the
endpoint adapter (openai/a2a/rest) declared its own `url`/`secret` inputs (ADR 0010), so the address
was **intrinsic to the translator**, not a real source. A data component shows a **source adapter**
(`upload`/`http`/`huggingface`) *with its package/class/version*, then a reader; an endpoint showed
the translator's `url`/`secret` widgets with the translator's provenance — asymmetric, and the endpoint
"source" column had no source of its own.

## Decision

An endpoint is an **address source + a translator**, exactly as data is a **bytes source + a reader**:

1. **A source yields bytes or an address.** `SourceAdapter.yields` is `"bytes"` (a *reader* reads
   them — `upload`/`http`/…) or `"address"` (a *translator* talks to it). A source's `address()`
   returns its live address; `fetch()` is only for a bytes source.
2. **A built-in address source, `url`.** `UrlSourceAdapter` (id `url`, label "URL") declares
   `url` (target `url`) + `secret` (target `secret`). It is the address counterpart of `http`.
3. **The endpoint adapter is a translator only.** `openai`/`a2a`/`rest` **drop** their `url`/`secret`
   `Inputs` (amending ADR 0010) and keep only protocol/config (`model`, `headers`, `secret_header`,
   `path`, `method`, …). `build_request` still reads the target `url` (now supplied by the source) and
   the `secret` (the component's key) — unchanged.
4. **The component stores the address on the source.** `AIComponent.source="url"` +
   `source_config={"url": …}` + `secret_key`; `AIComponent.url` is kept as a back-compat mirror. The
   run door/dispatch reads the address from the source (`source_config["url"]`, falling back to `url`).
5. **The webapp is symmetric.** The endpoint Add form's LEFT column is the **address source** picker
   (`url`) + its declared inputs (URL + key) **with its package/class/version caption**; the RIGHT
   column is the **translator** (adapter picker + protocol + config) with its caption — exactly like
   the data form's source | reader.

The manifest reports a source's `yields` (`"bytes"`/`"address"`) alongside its `roles`; the webapp
filters the data picker to bytes sources and the endpoint picker to address sources.

## Consequences

- **Cost:** one interface base flag (`yields`) + a built-in `url` source; the endpoint adapters lose
  two inputs; a backend `component_address()` + a data migration; the webapp endpoint form gains a
  source column. A plugin that ships an endpoint adapter drops its `url`/`secret` inputs; a plugin may
  ship a new address source.
- **Back-compat:** `AIComponent.url` is still populated (mirror) and read as a fallback, so existing
  endpoint rows and any code reading `url` keep working. The migration moves an existing endpoint's
  `url` onto `source_config` (the running stack has none, so it is a no-op there).
- **ABI:** `aisc-plugin-interface` `0.8.0 → 0.9.0` (`yields`, `UrlSourceAdapter`);
  `aisc-plugin-manager` `0.6.0 → 0.7.0` (manifest `yields`). `ADAPTER_ABI_VERSION` stays `"2"`
  (no role/kind changed; a source gained an output flag and the standard endpoint inputs changed).
- **Guard:** none new. Covered by the interface, plugin-manager, backend, eval and webapp tests.
- **Cross-links:** [0009](0009-components-adapters-and-the-run-door.md),
  [0010](0010-adapter-declared-inputs.md) (amended),
  [0014](0014-source-is-an-adapter-kind.md), [0016](0016-two-columns-source-and-facet.md).
- **Removal condition:** revisit if a translator genuinely needs its own address (that is the
  intrinsic model we just removed) or if an address source must also parse something.
