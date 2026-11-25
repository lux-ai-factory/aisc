# Pilot UI adoption — plan (deferred)

**Status:** planning note, **not** a new contract. The binding contract is
[`refactor-plan.md`](refactor-plan.md) §2.1 and brief D12
([`unified-modules-and-pilot-brief.md`](unified-modules-and-pilot-brief.md)). This
note only records **what is left, the sequencing and the gate**. If it disagrees with
§2.1/D12, they win.

**Gate (user-owned):** start only after the product **functionality and code are
frozen** ("happy with the functionality and code"). Until then, functionality work
continues and this stays a follow-on, on its own branch. Do it deliberately, in
increments — not folded into feature churn.

## What is already decided (do not re-open)

- §2.1 **visual contract** (palette, square corners, hairlines, fonts, branded
  topbar, 820px stacking) and **navigation contract** (Projects → landing →
  **1. Qualify → 2. Control objectives → 3. Choose tests/checklists** → **4. Collect
  evidence**; role-aware **Manage**).
- D12 **screen-to-owner map** (launcher page → React area → Django owner).
- Reference snapshot: pilot commit `6197dc1…` — read it for **behaviour**; do **not**
  merge or copy pilot code ([`exploration-branches.md`](exploration-branches.md)).
- "Keep the look and flow, move the surface": the webapp is the presentation layer
  (I9); no second SPA, no Django-template launcher, no `/api` proxy hop.

## Current state (verified in the webapp today)

- **Theme: largely landed already.** `apps/webapp/src/index.css` carries the pilot
  palette tokens, the MuseoModerno / Raleway / IBM Plex Mono `@font-face` blocks and
  the `brand-*` classes (89px header, square step cards); `main.tsx` defines
  `brandTheme` (blue `#000fdf` / pink `#ff007e`, square corners, Raleway). `ProjectHome`
  already renders the numbered **four-step landing**.
- **Shell: not the pilot shell.** Primary navigation is still the permanent **left
  sidebar** (`LeftBar`: Assessment / Catalogue / Execution / Results / System) under a
  `TopBar` — not the pilot's branded sticky topbar + project landing as the primary
  nav + a role-aware **Manage** menu.
- **Hubs/pages: partial.** `EvidenceHub`, `SandboxPage`, `ChecklistsPage`,
  `ReportPage`, `Settings` exist but need a fidelity pass to the pilot layout/labels.

So the remaining work is mostly **flow/shell + hub/page presentation**, not tokens.

## The delta to close

| # | Area | From (today) | To (§2.1) | Notes |
|---|---|---|---|---|
| 1 | Shell & navigation | left sidebar + `TopBar` | branded sticky topbar; project landing is primary nav; **Manage** menu | the biggest change; needs decision 2 |
| 2 | Landing | `ProjectHome` step cards | keep, add the connector to step 4 and project/role context | mostly present |
| 3 | Evidence hub | `EvidenceHub` | version selector, evidence-map link/coverage, four columns **Answer checklists / Run tests / Results / Report** | pilot fidelity |
| 4 | Pages in the shell | current layouts | pilot tokens/labels applied inside the shell | incremental, per page |
| 5 | Flags & roles | current | hide optional cards; explicit direct-link unavailable state; role-aware Manage | I4: flags, not modes |

## Sequencing (increments, each independently shippable)

0. **Drift check** — diff the current theme against `homepage/assets/launcher.css`
   and `shared/theme/brand.json` at `6197dc1`; close only real gaps (spacing scale,
   mono labels, 820px stacking). Small.
1. **Shell & navigation** — the flow change (decision 2). Land the pilot topbar/shell
   and make the project landing the primary navigation; keep the existing routes and
   page components inside it; preserve deep links, refresh and project/version
   selection.
2. **Evidence hub** — pilot layout, labels, version/coverage.
3. **Per-page presentation** — apply tokens/labels page by page (qualification,
   objectives, catalogue, results, report, manage).

Every increment keeps the build and the existing test suite green, and is reversible.

## Decisions to settle **when we start** (deliberately not now)

1. **How far?** tokens (largely done) → shell + nav → full §2.1. The binding target is
   full §2.1; the live question is whether to stop at "a bit" or go all the way.
2. **Primary navigation** — adopt the pilot branded topbar + landing nav, or keep the
   current sidebar and only add pilot topbar cues? *(You like the current flow, so this
   is the crux.)*
3. **One look or two** — a single pilot look (recommended) vs a behind-a-flag legacy
   look during/after the switch.
4. **Assets/licensing** — fonts and logo are already vendored under the webapp; confirm
   the accompanying licence files travel with them.

## Guardrails

- **Presentation only** (I9): no new app, service, database or table owner; no backend
  change beyond enabling flags.
- **One shell, routes and pages** for the lean and full profiles (I4); flags hide cards
  and set direct-link states — they never change the app graph.
- **Reuse** the existing page logic, API clients, forms and editors; do not build a
  second SPA or port the pilot's static/template pages.
- **Preserve** deep links, browser back/forward, refresh, project switching and
  versioned evidence (clear stale selections on project change).
- **Acceptance** (from §2.1): desktop + mobile, *close enough, not pixel-perfect*;
  walk Projects → all four steps → versioned evidence → report; role walk-through
  (viewer/editor/owner/admin); lean profile; explicit publish and immutable report
  history.
- Keep the webapp test suite green; add/adjust tests only for the presentation changed.
