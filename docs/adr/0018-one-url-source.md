# 0018. One URL source (merge `http` and `url`)

**Status:** accepted
**Invariant:** I3 — one implementation per concern; **no invariant waived**. Amends
[0017](0017-an-endpoint-is-an-address-source-and-a-translator.md): the two address/bytes sources it
introduced (`http`, `url`) are the same thing and merge into one.
**Owner:** AISC project owner
**Date:** 2026-12-07

## Context

ADR 0017 made an endpoint an **address source + a translator** and kept data a **bytes source + a
reader**, adding an address source `url` beside the bytes source `http`. But the two are
**functionally identical** — "a URL plus an optional credential" — and differed only in a `yields`
flag (`http` = bytes, `url` = address). That forced a data component to pick `http` and an endpoint
to pick `url` for the same URL/credential, and duplicated the source (and its form) for no reason.

## Decision

There is **one URL source**, `UrlSourceAdapter` (id `url`, label "URL"):

1. **A source declares what it can yield.** `SourceAdapter.yields` is a tuple of `"bytes"` (a
   *reader* reads them) and/or `"address"` (a *translator* talks to it). `upload` yields
   `("bytes",)`; `url` yields `("bytes", "address")`.
2. **The consumer interprets the URL.** For a **data** component the worker **materialises** the
   bytes from the URL (`UrlSourceAdapter.fetch` → HTTP GET); for an **endpoint** the URL is the
   translator's **address** (`UrlSourceAdapter.address`). One source class, two consumers.
3. **`http` is removed.** The built-in source library is `upload`, `url`. A stored data component
   whose `source` was `"http"` moves to `"url"` (migration `0051_url_source`); its `source_config`
   is unchanged (`{"url": …}` in both), so only the `source` value changes.
4. **The manifest reports a list.** `yields` becomes a JSON list; the webapp's data picker takes
   sources that yield `"bytes"`, its endpoint picker those that yield `"address"`.

The endpoint translator is unaffected: it still reads the target `url` (now supplied by the `url`
source) and the `secret` (the component's key). `AIComponent.url` stays a back-compat mirror.

## Consequences

- **Cost:** `SourceAdapter.yields` becomes a tuple; `http.py` is deleted; the `url` source gains
  `fetch` (and drops its own copy of the address logic, which `http` already had); a data migration;
  the webapp builds a data source's `source_config` from its `url`/config inputs. Drops the
  per-source `timeout_s` form field (the download keeps a 60s default).
- **Back-compat:** the descriptor shape is unchanged (`{"url": …}`), so the migration only rewrites
  the `source` value; the running stack's data components move `http` → `url`.
- **ABI:** `aisc-plugin-interface` `0.9.1 → 0.10.0` (`yields` tuple; `http` merged into `url`);
  `aisc-plugin-manager` unchanged in shape (the manifest `yields` is now a list).
  `ADAPTER_ABI_VERSION` stays `"2"`.
- **Guard:** none new. Covered by the interface, plugin-manager, backend (incl. the migration), eval
  and webapp tests.
- **Cross-links:** [0014](0014-source-is-an-adapter-kind.md),
  [0017](0017-an-endpoint-is-an-address-source-and-a-translator.md) (amended).
- **Removal condition:** revisit if a source must yield an address **without** also being fetchable
  (then the two capabilities separate again — they are already modelled as a set, not a flag).
