<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — Roadmap

What's planned or designed but not yet built, in rough priority order.
This is forward-looking; see [`CHANGELOG.md`](./CHANGELOG.md) for what's
already done and [`BACKLOG.md`](./BACKLOG.md) for parked ideas, gaps,
and things explicitly deferred/rejected with their reasoning. An item
moves out of here into `CHANGELOG.md` once it's actually built, not
once it's merely started.

---

## Next up

### Multi-hat audit findings (2026-08-08) — working through these now

Real numbers pulled from this machine's actual scan (233 software
verdicts, 152 driver verdicts) during a structured audit: 206/233
software verdicts are Dismissed, 162/233 (70%) have no `winget_id` at
all (capping verdict quality for most of the inventory), 109/233 (47%)
have no resolved icon, 178/233 (76%) have no description, and 152/152
(100%) driver verdicts are Dismissed since `NoOpDriverVersionSource`
is still the only driver version source. Priority order, being worked
through one at a time, each with its own test run before moving to the
next:

1. ~~**README.md freshness**~~ — **done, 2026-08-08.** Rewrote the
   Status/Features/Trust Model sections to reflect the real, built
   Phase 3 software write-path; fixed the stale test count/runtime
   claim; added CHANGELOG/ROADMAP/BACKLOG to the doc table.
2. ~~**Driver report hide-toggle**~~ — **done, 2026-08-08.** Same
   hide-Dismissed-by-default pattern as the software report, own
   explicit toggle.
3. ~~**Auto-expand actionable category sections**~~ — **done,
   2026-08-08.** `_category_section` gained an `expanded` flag, set
   per-category by `build_report_view` based on whether any verdict in
   that section isn't Dismissed.
4. ~~**Winget-matching heuristic improvement**~~ — **done, 2026-08-08.**
   Real research first (not an improvised fix): checked every one of
   the 162 unmatched apps individually against the real winget package
   list. Confirmed most of the 70% gap is genuine winget catalog
   coverage (games, hardware-vendor components, Windows update KBs —
   no fix possible without a new data source, out of scope here), but
   found and fixed two real, narrow matching gaps (trailing bare
   arch/version tokens; MSI sub-component registry entries) via an
   explicit allowlist approach — a broader rule was tested against the
   real data first and rejected for producing false positives. Real
   result: 71/233 → 81/233 apps now have a winget_id on this machine.
   See `CHANGELOG.md` for the full writeup including the rejected
   false-positive cases.
5. ~~**SteamGridDB name-based icon lookup for Games**~~ — **done,
   2026-08-08.** Second tier added for "Games"-category apps not under
   a steamapps folder, using SteamGridDB's search endpoint but only
   ever accepting an EXACT normalized name match (a broader match
   would risk showing the wrong game's icon with false confidence —
   confirmed via a real live query that "Destiny 2" also returns
   unrelated games). Real result: 12/13 non-Steam games on this
   machine now resolve a real icon; the one miss (a Roman-vs-Arabic-
   numeral naming difference) is an accepted honest limitation, not a
   bug. See `CHANGELOG.md` for the full writeup.
6. ~~**RealActionExecutor command_preview hardening**~~ — **done,
   2026-08-08.** `_run_winget_upgrade` now builds its subprocess argv
   structurally from `action.winget_id`, rather than splitting
   `command_preview` on spaces — confirmed via a real check against
   this project's own 190 real winget packages that no `winget_id`
   ever contained a space (so nothing was actively broken), but the
   split-based pattern was a fragility class worth removing outright,
   not just documenting. Added an explicit `if`/raise safety check
   (never a bare `assert`, which is stripped under Python's `-O` flag)
   that refuses to run if the structurally-built command ever
   disagrees with what the confirmation dialog showed the user.

### Scheduled scans (SCHEDULED_SCANS_DESIGN.md)
Unblocked 2026-08-08 — a real packaged `.exe` now exists
(`dist/Verdict/Verdict.exe`, via `PACKAGING.md`/`scripts/build_package.py`)
for Windows Task Scheduler to register against. Not blocked on
Security review either (a scheduled scan is read-only, already
approved in concept per `UX_SPEC.md` 7.2). Ready to implement as its
own pass whenever picked up.

---

## Designed, but blocked or explicitly deferred

### Vendor-native driver version sourcing (DRIVER_SOURCING.md)
Every driver currently surfaces as Dismissed with an honest "no version
source available" reason — `NoOpDriverVersionSource` is the only
`DriverVersionSource` implementation that exists. A real per-vendor
adapter (NVIDIA App, AMD/Intel driver tools) is a drop-in addition with
no other module needing to change, per the swappable-adapter shape
already built — but per TEAM.md's Decision Rights, a new
external-network-access design needs Security review at design time
before Engineering builds it. Not something to build opportunistically.

### Phase 3 — Act, driver/firmware write-path
Software write-path is approved AND built (2026-08-08 — see
`CHANGELOG.md`): `RealActionExecutor`, `verdict/ui/act_view.py`, and a
real "Review update" button on offerable software verdict cards.
Driver and firmware write-paths remain a **separate, still-unapproved**
category — `PHASE3_WRITE_PATH_DESIGN.md` Section 2 deliberately treats
them as a materially worse failure-mode tier (black screen / bricked
hardware vs. a bad software install) needing their own dedicated
Security review, not inherited from the software approval. Section 5's
restore-point-before-driver-write requirement (`pnputil`/System
Restore) is designed but not reviewed — Section 8's Q4 is explicitly
unanswered pending this future review. Not something to start coding
toward without that separate sign-off.

### Poetry-style `pyproject.toml` parsing
`verdict/project_scanner/parsers.py` only reads PEP 621's
`[project.dependencies]`. Poetry's legacy `[tool.poetry.dependencies]`
table uses different constraint syntax and was scoped out rather than
guessed at half-correctly — a Poetry-only project currently produces
zero pins from its `pyproject.toml`. Not a blocker for anything else;
pick up whenever Poetry-project support actually matters.

---

## Explicitly rejected — do not re-propose without reading the reasoning first

- **LLM fallback for descriptions/categories** (UX_SPEC.md 4.1 tier 3)
  — rejected 2026-08-08, not deferred. Every Verdict user (not just the
  maintainer) would need their own paid Anthropic API key for the
  feature to work on their machine — an unacceptable distribution
  burden for a free tool, to close only the smallest remaining coverage
  gap. Full reasoning in `BACKLOG.md`.
- **Auto-update via installer-prompt automation + Windows Defender
  bypass** — rejected outright during the original UX_SPEC.md pass
  (Section 7.1). Mechanically the same pattern malware droppers use;
  directly contradicts the product's own "technical advisor, not blind
  updater" promise.
- **"Update All" bulk button** — will never exist, regardless of when/if
  Phase 3 ships. Every update stays an individual, deliberate, per-item
  decision. This is permanent, not a v1 scoping choice.
- **"Performance Optimizer"** (registry cleaners, service disablers,
  telemetry blockers) — deferred as a research spike, not a backlog
  feature (UX_SPEC.md 7.3). This category has a real history of
  breaking legitimate Windows functionality in competing tools. No
  implementation work until a Systems/Endpoint Engineer research pass
  exists as its own document.
- **Third-party driver-catalog aggregation** — rejected in favor of
  vendor-native sourcing (see `DRIVER_SOURCING.md`). This category of
  site has a real history as a bundled-adware/malware vector.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*
*See also: [CHANGELOG.md](./CHANGELOG.md), [BACKLOG.md](./BACKLOG.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
