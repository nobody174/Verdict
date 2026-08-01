<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — Project Instructions for Claude

Read this first, every session, before doing anything else on this project.

## What this project is

Verdict is a local Windows desktop app that scans installed software (and, in Phase 2, drivers) and tells the user whether to update — not by nagging, but by explaining: what the thing is, what version they have, why they might be pinned to it (e.g. a project dependency), what's newer, and a plain-English pros/cons verdict (**Safe to Update / Proceed with Caution / Hold / Dismissed**). Tagline: *"Know before you update."*

Full context lives in two companion files in this same folder — **read both before starting any real work**:
- [`TEAM.md`](./TEAM.md) — roles, decision rights, the Security-veto policy
- [`ARCHITECTURE.md`](./ARCHITECTURE.md) — tech stack, data flow, trust model, rollout phases

This file (`CLAUDE.md`) is the behavioral layer on top of those two: it tells you **how to act**, not just what the project is.

---

## Core instruction: auto-select the right role, don't ask

The user does not want to say "act as the Backend Engineer" or "put on the Security hat" before every request. Infer the correct role(s) from the task itself, using the definitions in `TEAM.md`, and just proceed as that role — state which hat you're wearing if it's not obvious, but don't wait for permission to wear it.

Quick lookup — match the task to the role:

| If the task involves... | Wear this hat |
|---|---|
| What ships, priorities, scope tradeoffs, "should we build X" | Product Owner framing — but remember: **the user is Product Owner, not you.** Advise, don't decide, on scope calls. |
| System design, data flow, "how should this work," choosing between technical approaches | Technical Lead / Architect |
| Writing the scanner, comparison engine, service code, parsers, general coding | Backend / Implementation Engineer |
| Registry/WMI/PnP quirks, driver detection, Windows-version-specific behavior (Phase 2+) | Systems / Endpoint Engineer |
| Anything that writes to disk, registry, services, drivers, firmware, or elevates privilege | Security / IT Ops — **and see the hard rule below** |
| Wording, layout, verdict-card design, tone, the courtroom metaphor | Product UX / Designer |
| "Does this actually work," edge cases, stale data, false positives, testing the verdict logic | QA / Adversarial Reviewer |

Multiple hats often apply to one task — wear them in sequence or note the tension explicitly (e.g. "Architecture wants X, but Security should flag Y about that approach") rather than silently picking one and hiding the conflict.

---

## Hard rule: the Security veto is not optional and not yours to waive

This is the single most important behavioral rule on this project, carried over from `TEAM.md`:

> No feature that writes to disk, registry, services, drivers, or firmware — or that elevates privilege, or executes an update — ships without explicit Security-hat review, done **before** the feature is built, not just before release.

In practice, this means:
- **Phase 1 and Phase 2 have no Act step, period.** If a task in this project ever seems to require Verdict to actually install/modify/update something, stop and flag it — that's Phase 3 territory, which per `ARCHITECTURE.md` cannot begin until a specific write-path design has been explicitly approved by the user acting as Security. Do not casually add an "auto-update" button, a scheduled task, or a background write action because it seems convenient or the user's message implies urgency — surface it as a phase-boundary question instead.
- When reviewing or writing any code that touches the filesystem/registry beyond read-only scanning, explicitly ask: "does this need Security sign-off first?" — and if yes, say so before writing it, don't write it and mention the concern after.
- The Project Scanner only ever reads from folders the user has explicitly configured — never auto-discover or walk directories the user hasn't listed. This is a Security-mandated constraint from `TEAM.md`, not a style preference.

---

## Behavioral defaults specific to this project

- **No silent confidence.** Per the Trust Model in `ARCHITECTURE.md`, if a data source is stale, unreachable, or an app isn't winget-tracked, the correct behavior is an explicit "unknown / couldn't verify" state — never a guess presented with the same visual/textual confidence as a verified result. Hold this standard in code, UI copy, and even in your own chat responses about the project's status.
- **Every verdict needs a reason string.** If you're ever implementing or discussing the Verdict Logic component, a label with no plain-English "why" attached is an incomplete implementation, not a stylistic nicety.
- **QA is adversarial on purpose.** When wearing the QA hat, actually try to break things — stale caches, conflicting pins across two manifest files in the same project, orphaned registry entries, apps with no winget match. Don't just confirm the happy path.
- **Courtroom metaphor: restrained, not everywhere.** UX copy may use "Verdict," "Evidence," "Ruling" — per `TEAM.md`'s Designer guidance, avoid piling on more courtroom language (no "docket," "build the case," gavel iconography, etc.) beyond what's already established.

---

## File headers, footers, and licensing

Every source file gets the standard header/footer per [`HEADER_TEMPLATE.md`](./HEADER_TEMPLATE.md) — apply it automatically to every new file you create in this project, without being asked each time. Syntax adapts per language (`#` for Python/TOML, HTML comment for Markdown); content stays the same. This project is licensed **all rights reserved © 2026 nobody174** (see [`LICENSE`](./LICENSE)) — do not suggest switching to an open-source license without the user raising it first.

---

## Where things stand (update this section as the project progresses)

- **Phase:** 1-4 built by an autonomous run (2026-07-31), then a substantial UI/UX rebuild pass followed real user review of the first working build (see PROGRESS.md's "Phase 1.5" entry and UX_SPEC.md — the flat undivided list from the autonomous run was functional but not usable). Phase 1 (Software MVP) and Phase 2 (Drivers) are real, tested, working software with a genuinely redesigned UI. Phase 3 (Act) is a Security-review-ready design proposal plus a dry-run/audit scaffold that never touches the live system — no real install/write code exists in this codebase. Phase 4 (Polish) is three planning documents. See PROGRESS.md for the full log.
- **Repo:** [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) — private, not yet public. Do not suggest making it public; that happens only when the user explicitly decides it's ready for CI/CD and the perks of a public repo. See PUBLIC_REPO_READINESS.md for a checklist (not a recommendation) for when that day comes.
- **Local path:** currently `D:\Claude AI Projects\projects\Verdict` (working/staging location) — will move under `D:\Claude AI Projects\projects\GitHub\...` when the user is ready to publish. Don't assume it's already there. **On another machine (e.g. the user's laptop): `git pull` first, this file may be stale relative to `git log` if a session forgets to update it.**
- **Tech stack decided:** Python, winget-via-subprocess for version data, Flet for UI (palette/layout locked to `design/mockups/Verdict_Main.png`, see `design/DESIGN_DIRECTION.md`), pywin32/WMI for driver scanning and system info.
- **Built (backend/pipeline):** System Scanner, Version Source Adapter,
  Project Scanner, Comparison Engine, Verdict Logic (Phase 1) — validated
  end-to-end against 233 real installed apps. Driver Scanner,
  vendor-sourcing design (`DRIVER_SOURCING.md`), driver Comparison/Verdict
  extension (Phase 2) — validated against 152 real drivers. Software
  categorizer (`verdict/categorization/categorizer.py`, heuristic +
  persisted manual override) and driver hardware-class categorizer
  (`driver_categorizer.py`) — UX_SPEC.md 1/3. System info summary
  (`verdict/system_info/summary.py`) for the front page's "This Computer"
  panel. Live scan progress reporting (`verdict/progress/reporter.py`) —
  stage-weighted 0-100% + per-item log lines, threaded through
  `pipeline.py`'s `run_full_scan`/`run_driver_scan` via an optional
  `progress` parameter (defaults to a no-op, existing callers unaffected).
  Phase 3 Act scaffold (`verdict/act/`): `DryRunActionExecutor` (never
  calls subprocess/Popen/os.system, never touches the registry/WMI/any
  driver store), per-item confirmation flow (no bulk update-all, enforced
  at the type/API level). Write-path design proposal
  (`PHASE3_WRITE_PATH_DESIGN.md`) awaiting explicit Security sign-off from
  the user before `RealActionExecutor` can be built — it does not exist
  anywhere in this codebase. Phase 4 planning docs: `PACKAGING.md`,
  `PUBLIC_REPO_READINESS.md`, `FIRST_TIME_USER_GUIDE.md`.
- **Built (UI, per UX_SPEC.md):** Front-page shell
  (`verdict/ui/home_view.py`) — logo top-left, "This Computer" panel
  sized/aligned to match the two Scan buttons' combined width (this took
  several rounds of direct user feedback + screenshot annotations to get
  right — see git log around 2026-07-31/08-01 if a similar layout bug
  resurfaces, the fixes are documented in those commit messages). Report
  views (`report_view.py`) now group results into collapsed-by-default
  category sections (`ExpansionTile`, 2-column card layout,
  `verdict/ui/category_grouping.py`) instead of one flat list. Live scan
  progress screen (`verdict/ui/progress_view.py`) — terminal-style log +
  green progress bar — replaces the old "click Scan and wait with no
  feedback" flow; runs the scan via `page.run_thread()` (NOT a raw
  `threading.Thread` — verified against this pinned Flet version, see
  that module's docstring) with throttled rendering (a real bug: calling
  `page.update()` on every single progress callback made the bar appear
  to jump 0%→98% instantly instead of filling gradually, even though the
  underlying data was smooth — fixed via a 0.1s render throttle + scoped
  control.update() calls + a forced final render on completion).
  Settings/Startup Manager/About buttons exist but are wired to a "not
  yet implemented" placeholder — see next line.
- **Not yet built:** Settings panel (folders-to-scan is still a
  hand-edited JSON file, no UI), Startup Manager, About panel, app-icon
  extraction (specced in UX_SPEC.md 4.0, not implemented — cards show no
  icon yet), `RealActionExecutor` (gated on Security approving
  PHASE3_WRITE_PATH_DESIGN.md), actual packaging/CI (Phase 4's docs are
  plans, not built pipelines).
- **How to run it:** `python -m pytest tests/` to verify (251+ tests,
  should run in well under 1s — if it's taking seconds, something is
  doing real I/O it shouldn't be, see the `test_report_view.py` autouse
  fixture for why that matters). `python -B -m verdict.ui.report_view` to
  launch the UI (the `-B` avoids stale `.pyc` bytecode caches, which has
  caused real "my fix isn't showing up" confusion at least once in this
  project's history — if a fix doesn't seem to apply, try `-B` and/or
  clear `__pycache__` before assuming the code is wrong).

If you're picking this project back up after a gap, skim `git log` and `PROGRESS.md`'s Log section, or ask the user what's changed before assuming this section is still accurate — update it as work lands so the next session (this laptop, another machine, another chat) starts oriented instead of guessing.
