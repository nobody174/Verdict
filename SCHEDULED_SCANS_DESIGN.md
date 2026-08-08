<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Scheduled Scans — Design Proposal

Owned by: Technical Lead / Architect.

Status: **Proposal only. Nothing in this document is built.** Blocked
specifically on `PACKAGING.md` shipping a real packaged `.exe` — not on
further design work, and not on Security review (see Section 1). No
code exists anywhere in this codebase for any part of this design.

---

## 1. Why this doesn't need a Security gate the way Phase 3 does

CLAUDE.md's hard rule flags "a scheduled task" as something to stop and
consider carefully. This document exists specifically to make the
scoping clear rather than leave that flag ambiguous: a scheduled
**scan** performs exactly the same read-only operations
(`verdict/pipeline.py`'s `run_full_scan()` / `run_driver_scan()`) a
manual scan already performs today, with zero writes outside Verdict's
own `%APPDATA%\Verdict\` cache/results files. UX_SPEC.md section 7.2
already states this was approved in concept: *"Scheduled scans →
approved in concept, narrowly: schedule a scan (read-only), never an
update."* Nothing about *what* runs changes here, only *when* it runs
and *whether a human is watching it run*.

**What would re-trigger the Phase 3 gate, explicitly**: scheduling an
*update* instead of a scan, or auto-applying anything based on a
scheduled scan's results without a human clicking through the same
per-item confirmation flow every other action in this app requires.
Neither is in scope here, ever, without a fresh Security-hat pass —
see Section 6 (Explicit non-goals).

## 2. The real blocker: packaging, not scheduling logic

Windows Task Scheduler (`schtasks`) registers a recurring task against
a stable, absolute path to something executable. Per `PACKAGING.md`
(Status: "plan only — no packaging has been built or tested yet"),
Verdict today only runs via `python -m verdict.app` from a dev
checkout — the Python interpreter path, working directory, and
checkout location all vary per machine and can move over time. That's
not a stable target for a scheduled task. This design cannot ship
before `PACKAGING.md`'s PyInstaller `--onedir` build exists; that
dependency is the actual reason this is "designed, blocked," not
"designed, next up."

## 3. Design

### 3.1 Windows Task Scheduler registration (`schtasks`)
New module `verdict/scheduling/task_scheduler.py`, wrapping
`schtasks /create` / `/delete` / `/query` via `subprocess` — same
subprocess-wrapping pattern already used for `winget`
(`verdict/sources/winget_cli.py`). Registers a **daily, user-chosen
time** recurring task (single cadence for v1 — "every N days" is
stretch scope) launching the packaged `.exe` with a headless scan
flag (Section 3.2). Task name namespaced (`Verdict_ScheduledScan`) so
it's identifiable and safely removable without touching any other
scheduled task on the machine. Registered under the current user's
account — no elevation, since scanning runs at the same permission
level Verdict already uses interactively. Fails closed: if `schtasks`
is unavailable or the registration call fails, Settings surfaces an
explicit error, never a silent no-op that looks like it succeeded —
this project's Trust Model (ARCHITECTURE.md 4) applied to a system
action instead of a data source.

### 3.2 Headless scan mode
`verdict/app.py` gains an `argparse`-based check (stdlib, no new
dependency) for `--scheduled-scan={software,drivers,both}`. When
present: skip launching Flet entirely, call
`run_full_scan()`/`run_driver_scan()` directly (both are already fully
headless/GUI-independent — confirmed by reading their signatures,
zero Flet coupling), write results via the results store (3.3), fire a
notification (3.4), exit. `verdict/ui/report_view.py`'s `main()` stays
completely untouched — the headless path is a sibling entry point in
`app.py`, not a branch grafted into the GUI path.

### 3.3 Scan-results store
New `verdict/scheduling/results_store.py`: persists the most recent
scheduled scan's verdicts to
`%APPDATA%\Verdict\last_scheduled_scan.json` — same load/save/
fail-closed-to-empty pattern as every other persisted file in this
codebase (`AppSettings`, `EnrichmentCache`). This closes a real gap
confirmed during research: **nothing in this codebase currently
persists a completed scan's results anywhere** — a scheduled scan
running unattended needs a sink for its output or the results simply
vanish. On next GUI launch, `home_view.py` shows a small "Last
scheduled scan: <time> — N results, open to view" banner; opening it
reuses the existing `build_report_view()` unchanged.

### 3.4 Notification
A Windows toast on scan completion ("Verdict: scan complete — 3 apps
need attention" / "no updates found"), using
`winrt-Windows.UI.Notifications` (the modern native Windows toast API
— no third-party service, no account, no network dependency). New
direct dependency in `pyproject.toml`; exact package name/version to
be pinned when this is actually built, not guessed here. Confirmed via
research: **no notification library exists anywhere in this codebase
today** — this is new work, not a wire-up of something already
present. Fails closed like every other non-critical path: a
notification failure never prevents the results store write, it just
means the user finds out on next launch instead of immediately.

### 3.5 Settings UI
A fourth Settings section, "Scheduled Scans" (joining Scan Folders,
Theme, Scan Display, Description Length — see `UX_SPEC.md` 4.3):
enable/disable toggle, time-of-day picker, software/drivers/both
selector. Enabling calls `task_scheduler.py`'s create function;
disabling calls delete. Persisted as a new
`scheduled_scan: ScheduledScanConfig | None` field on
`verdict/settings/app_settings.py`'s `AppSettings` — the same
extensible-dataclass pattern `theme`/`silent_scan`/`description_length`
already established. The UI should reflect the actual registered-task
state (queried via `schtasks /query`), not just the locally-stored
preference, so a task removed outside the app (e.g. via Windows' own
Task Scheduler UI) doesn't leave Settings showing a stale "enabled"
state.

## 4. Trust Model application

Every failure mode in this design degrades to an explicit, visible
state, never a silent gap:
- `schtasks` unavailable/fails → explicit error in Settings, task
  treated as not-registered.
- Scheduled scan itself fails (e.g. winget unreachable) → same
  fail-closed behavior `run_full_scan`/`run_driver_scan` already have
  today (empty/partial results with explicit "couldn't verify"
  entries, never fabricated data) — nothing new needed here, this
  design just needs to make sure that data actually gets *seen* (the
  results-store banner) instead of silently discarded because no UI
  happened to be open when the scan ran.
- Notification fails → results are still on disk and visible on next
  launch; a missed notification is a minor annoyance, not a lost
  result.
- Settings UI showing "enabled" must always be verified against the
  real registered task, not just the stored preference, so the two
  can never silently drift apart.

## 5. Testing approach (once built)

`task_scheduler.py`'s `schtasks` calls mocked in tests the same way
`winget_cli.py`'s subprocess calls are mocked today — no test should
actually register a real scheduled task on the machine running the
suite. `results_store.py` tested with the same
tmp_path/fail-closed-on-corruption pattern as `AppSettings`/
`EnrichmentCache`. The headless `app.py` path tested by calling its
argument-handling function directly with a fake scan function injected
(same dependency-injection pattern `run_full_scan`'s
`version_source`/`progress` params already use), not by actually
shelling out to the packaged exe.

## 6. Explicit non-goals (read before ever expanding this design)

- **No scheduled updates, ever.** A scheduled scan only ever produces
  a report, identical in kind to a manual scan's. Acting on that
  report — installing, updating, applying anything — is 100% Phase 3
  (Act) territory and requires the same Security sign-off any other
  Phase 3 work needs. This document does not grant any exception to
  that gate.
- **No power-management / wake-the-PC integration for v1.** If the
  machine is asleep at the scheduled time, Windows Task Scheduler's own
  default behavior (skip, or run on next wake — configurable on the
  registered task itself) applies. Verdict does not attempt to
  override or manage this.
- **One schedule, one cadence (daily) for v1.** Multiple schedules or
  custom multi-day cadences are explicitly out of scope for a first
  pass — simple on purpose.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*
*See also: [PACKAGING.md](./PACKAGING.md) (the actual blocker), [ROADMAP.md](./ROADMAP.md), [UX_SPEC.md](./UX_SPEC.md) section 4.3*

---

*Built with assistance from __Claude Code__ by Anthropic.*
