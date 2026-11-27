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

Three more docs track ongoing state — check them, don't just this section:
- [`CHANGELOG.md`](./CHANGELOG.md) — detailed history of what's actually been built, with real bugs found and design decisions, in the order it happened. The authoritative "what happened" record.
- [`ROADMAP.md`](./ROADMAP.md) — what's planned/designed but not yet built, plus a list of things explicitly rejected (read before re-proposing any of them).
- [`BACKLOG.md`](./BACKLOG.md) — parked ideas and known gaps not currently being worked, with the reasoning for why they're parked.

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

## Dev Support Folder

A cross-project reference folder exists at `D:\Claude AI Projects\projects\Personal Dev Support Folder\` — read its root `README.md` for the full explanation. It holds reusable checklists/templates pulled from real patterns across the user's projects (including some pulled from this one — Verdict's own hardening-gauntlet git history is documented there as a worked example).

Relevant sections for this project:
- `04-hardening/` — the hardening-gauntlet worked example is literally Verdict's own pre-public-release pass; check it before running another hardening cycle here.
- `03-checkpoints/risk-register-template.md` — this project doesn't currently keep a Risk Register; consider whether one's worth starting, don't add one unprompted.
- `06-reference-library/known-blockers-table.md` — matches the shape this project already uses informally in `PUBLIC_REPO_READINESS.md`; no need to migrate anything, just for reference if that doc gets restructured.
- `08-meta-ai-roles/` — the general role/workflow cheatsheets this project's own hat-selection table (above, "Core instruction: auto-select the right role") is a specialized version of. This project's own table takes precedence where it's more specific; the general cheatsheets fill in anything it doesn't cover.

**Autonomy:** follow that folder's own autonomy default (see its README) for any work done *inside* the support folder itself. It does not override anything in this file — Verdict's own rules (Security veto, no silent confidence, etc.) always take precedence for work done in this project.

**Write-back is expected, not just reading.** If something genuinely reusable comes up while working on Verdict — a checklist actually used for real, a fix or pattern that would generalize to other projects, anything matching the "worth capturing" signs in the support folder's own README — write it into the relevant support-folder section as it happens. Don't wait to be asked, and don't edit this file or any other Verdict file to add the pointer — the content itself moves into the support folder, generalized, same as the four files already pulled in from other projects.

---

## Where things stand (update this section as the project progresses)

- **Phase:** 1-4 built by an autonomous run (2026-07-31), then a substantial UI/UX rebuild pass followed real user review of the first working build (see CHANGELOG.md's "Phase 1.5" entry and UX_SPEC.md — the flat undivided list from the autonomous run was functional but not usable). Phase 1 (Software MVP) and Phase 2 (Drivers) are real, tested, working software with a genuinely redesigned UI. **Phase 3 (Act) — software write-path Security-approved AND built, 2026-08-08** (PHASE3_WRITE_PATH_DESIGN.md Section 9): `RealActionExecutor` (`verdict/act/action_executor.py`) genuinely runs `winget upgrade`, per-item only, with an enforced 600s timeout and verbatim winget output on any failure — the first code in this project that modifies the user's system. Wired into a real "Review update" button (`verdict/ui/act_view.py`) on software verdict cards, opt-in only (`build_report_view` needs both `page` and `on_action_finished` supplied; the default call renders the exact old read-only report). After a real update, `report_view.py` re-verifies only that one app (`verdict.pipeline.run_single_app_scan`, added 2026-08-08 after user feedback that a full re-scan was too slow) and patches its card in place, rather than re-running the full pipeline. Report view also hides Dismissed (already-up-to-date) verdicts by default, with an explicit toggle to show them. **Driver/firmware write-paths remain unapproved**, gated behind a separate future Security review — `RealActionExecutor` refuses any non-`software_update` kind outright. Phase 4 (Packaging) has a real first build (`dist/Verdict/Verdict.exe`, `scripts/build_package.py`) — no longer just planning docs. See CHANGELOG.md for the full log.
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
  Phase 3 Act (`verdict/act/`): `DryRunActionExecutor` (unchanged,
  never calls subprocess/Popen/os.system, never touches the
  registry/WMI/any driver store — kept as a safe rehearsal scaffold)
  plus, as of 2026-08-08, `RealActionExecutor` — genuinely runs
  `winget upgrade` for `software_update` actions only, refuses any
  other `ActionKind` via `UnapprovedActionKindError`, enforces a 600s
  subprocess timeout, and shows winget's real output verbatim on any
  failure (PHASE3_WRITE_PATH_DESIGN.md Section 9). Per-item
  confirmation flow (no bulk update-all, enforced at the type/API
  level) now has a real UI: `verdict/ui/act_view.py`'s confirmation
  dialog + async execution (`page.run_task()`, same pattern
  `progress_view.py` uses for scans) + honest result dialog, wired
  into `report_view.py`'s `_verdict_card` as an explicit opt-in.
  Driver/firmware write-paths remain unapproved and unimplemented.
  Phase 4: `PACKAGING.md` now has a real build
  (`scripts/build_package.py`, `dist/Verdict/Verdict.exe`);
  `PUBLIC_REPO_READINESS.md` (a checklist, not a recommendation to go
  public) and `FIRST_TIME_USER_GUIDE.md` (the real user-facing guide)
  are both written and current, not placeholders.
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
- **Settings panel + app-icon extraction (2026-08-07, revised same day
  after real-machine QA):** Built per UX_SPEC.md 4.0.
  `verdict/icons/extractor.py`'s `get_icon_path(install_path,
  display_icon)` resolves each app's real icon via a **three-tier
  fallback chain**, discovered/necessitated by manual QA on a real
  233-app machine: (1) the registry's `DisplayIcon` value — installers
  populate this specifically for icon purposes and it's more reliable
  than `InstallLocation` when present (confirmed real case: Cyberpunk
  2077's `InstallLocation` pointed to a folder that no longer existed on
  disk, but `DisplayIcon` correctly pointed to a real, valid `.ico` Steam
  had pre-generated — `.ico` files load directly via Pillow, no win32
  extraction needed); (2) `install_path` as a direct `.exe` file; (3)
  `install_path` as a folder, searched up to 4 levels deep (not just
  top-level — confirmed real case: Epic Games Launcher's binary sits 3
  directories below its registered `InstallLocation`) via
  `_find_representative_exe`, which scores candidates rather than
  picking "largest file anywhere" (confirmed real trap: Epic's own
  install tree contains a 300MB bundled installer helper that would
  out-score the actual 50MB launcher under a pure-size heuristic) —
  noise-pattern filenames (`unins*`, `*setup*`, `*installer*`,
  `*helper*`, etc.) are deprioritized first, then largest-by-size wins
  among the rest. `InstalledApp`/`ComparisonRecord` both gained a
  `display_icon` field (raw `DisplayIcon` registry value) alongside the
  existing `install_path`, threaded through `registry_scanner.py` →
  `system_scanner.py` → `comparison/engine.py`, same pattern as
  `install_path` was threaded last session. Extraction still renders to
  PNG via Pillow (dependency added to `pyproject.toml` last session),
  cached to `%APPDATA%\Verdict\icon_cache\<sha256 of
  install_path+display_icon>.png` (cache key now covers both inputs).
  Any failure at every tier returns `None`; `report_view.py`'s
  `_verdict_card` renders an `ft.Icons.APPS` fallback in that case —
  never a blank slot, never a crash. Driver cards intentionally have no
  icon (no `.exe` concept). **Also fixed a real crash bug** found by
  manual QA: `_app_icon` originally used `fit=ft.ImageFit.CONTAIN`,
  but this pinned Flet version has no `ImageFit` (the real type is
  `ft.BoxFit`) — every successful icon resolution during a real scan
  crashed the background scan-worker thread mid-render (an
  `AttributeError` off the main thread, so the UI just hung/went blank
  with no visible error). Every test in `test_report_view.py` had
  `install_path=None` in its fixtures, so none of them ever actually
  constructed `ft.Image` and none caught it — two new tests
  (`test_app_icon_constructs_a_real_ft_image_when_a_path_is_resolved`,
  plus a real non-mocked win32 exercise in `test_icon_extractor.py`
  against `notepad.exe`) close that coverage gap going forward.
  `verdict/ui/settings_view.py` is an extensible section-card shell
  (matches the "This Computer" panel's styling) with one section built —
  Scan Folders — backed by `ProjectScannerConfig`, add via a native
  `ft.FilePicker` directory dialog or manual text entry, remove via a
  per-row ✕, Save persists to the same
  `%APPDATA%\Verdict\project_scanner_config.json` path `report_view.py`
  already uses. Wired into `home_view.py` (`on_settings` param, replacing
  the snackbar placeholder) and `report_view.py`'s `main()` (project
  config is now held in a single-item list so Settings changes apply on
  the very next scan without an app restart). Fixed a real pre-existing
  bug found along the way: `ProjectScannerConfig.to_json_file` didn't
  create its parent directory, so the very first Settings save on a
  fresh machine (no `%APPDATA%\Verdict\` yet) would have crashed — now
  calls `path.parent.mkdir(parents=True, exist_ok=True)` first. Note:
  this pinned Flet version's `FilePicker` has no `on_result` callback —
  `get_directory_path()` blocks and returns the chosen path directly (or
  `None` on cancel); don't assume the callback-based API from Flet docs
  applies here.
- **Expanded software categorization + new "System Components" category
  (2026-08-07):** `SoftwareCategory` gained a sixth value, `"System
  Components"` (`verdict/models.py`), inserted between Utilities and
  Productivity in the fixed display order (`category_grouping.py`,
  `UX_SPEC.md` section 1). Prompted by manual QA finding 104/233 real
  installed apps landing in Uncategorized — `verdict/categorization/
  categorizer.py`'s marker lists were expanded using the exact real
  `DisplayName`/`Publisher` strings from that scan (Discord, GIMP,
  PowerShell, Diablo IV, Roblox, Ollama, Godot, etc. — real games/tools
  the lists simply never had), and a new `_SYSTEM_COMPONENT_MARKERS`
  tier (checked before Utilities) now catches vendor hardware/driver
  background plumbing that was being force-fit into Utilities: NVIDIA
  alone contributed ~18 such entries (containers, telemetry, ShadowPlay,
  PhysX), plus AMD chipset drivers, ENE/PHISON hardware controllers,
  Realtek. Ambiguous publishers (ASUS, Corsair — both also plausibly
  ship real user-facing apps) require an additional service-oriented
  name word (`driver`/`service`/`hal`/`control`/`peripheral`/`chipset`)
  stacked with the publisher match, not a blanket publisher rule — see
  `_matches_system_component`. RGB/peripheral-control markers
  (`aura`, `keyboard hal`, `g hub`, etc.) that previously lived in
  `_UTILITY_MARKERS` were moved into `_SYSTEM_COMPONENT_MARKERS`, since
  they're the same kind of background hardware control as NVIDIA's
  containers, not a tool a user deliberately opens like CCleaner —
  Utilities now checks after System Components in `guess_category`.
  Result on the real test machine: 104 → 31 Uncategorized. The remaining
  31 are genuinely ambiguous (Robotic Mower Upgrade, scanner drivers,
  Steam itself, Overwolf, various Epic/UE4 prerequisite packages) and
  were deliberately left unclassified rather than guessed at, per this
  project's Trust Model — see `TestGenuinelyAmbiguousEntriesStayUncategorized`
  in `test_categorizer.py` for the explicit lock-in that this pass
  didn't overcorrect into guessing. Note for a future pass: the "what is
  this for" description library (UX_SPEC.md 4.1) is still not built —
  cards currently show version/reason only, no one-line description —
  explicitly deferred as a separate follow-up when this categorization
  work was scoped, not forgotten.
- **Steam/SteamGridDB icon tier + Settings expansion (2026-08-08):**
  `verdict/enrichment/steam_local.py` resolves a Steam AppID locally
  from Steam's own `appmanifest_<appid>.acf` manifest files (no
  network, no fuzzy name matching), then `verdict/enrichment/
  steamgriddb.py` fetches a curated icon via SteamGridDB's API,
  wired as the first-tried tier in `verdict/icons/extractor.py`.
  Icons only — SteamGridDB has no description field, correcting the
  original UX_SPEC.md 4.1 framing. API key read from a gitignored
  `.env` at the repo root via `verdict/enrichment/env.py`. A first
  Project Reviewer full-analysis checkpoint (this project's own
  workflow cheatsheet's recommended periodic health check) came back
  clean. Settings gained three new sections — Theme (Dark only;
  Light/Auto stored but explicitly "coming soon", no light palette
  designed yet), Scan Display (silent-scan toggle), Description
  Length (Short/Full display truncation) — via new
  `verdict/settings/app_settings.py`. Scheduled Scans (the fourth
  planned section) got a full design pass instead of code:
  `SCHEDULED_SCANS_DESIGN.md`, blocked on `PACKAGING.md` shipping a
  real packaged `.exe` (Windows Task Scheduler needs a stable
  executable path a dev checkout can't provide), not on Security
  review. Test suite: 373 passing.
- **Startup Manager + About panel (2026-08-08):** `verdict/startup/`
  enumerates Registry Run/RunOnce + Startup folder + Task Scheduler
  boot/logon-triggered tasks (via `win32com`, no new dependency),
  described via a small hand-researched table
  (`verdict/startup/known_entries.py` — winget's description library
  can't help here, startup entries have no winget id) with an honest
  fallback for anything not researched. Toggling is real from the
  start (UX_SPEC.md 5 classifies this reversible/low-risk, no Phase 3
  gate needed) but always reversible — disables by renaming, never
  deleting, an entry. `verdict/ui/about_view.py` reads its version
  live from `pyproject.toml`. Found and fixed a real pre-existing dead
  bug along the way: `home_view.py`'s placeholder buttons called
  `page.open(...)`, a method that doesn't exist on this pinned Flet
  version's `Page` class — never triggered before since no test file
  for `home_view.py` existed. Test suite: 402 passing.
- **Phase 4 packaging — first real build (2026-08-08):**
  `scripts/build_package.py` runs the test suite as a hard gate, then
  `flet pack --onedir` produces `dist/Verdict/Verdict.exe` (~121MB
  one-folder build) — the first packaged build this project has ever
  had. Two real bugs found only by running the build for real: a
  `pip install -e .` failure once `scripts/` joined `design/`/`verdict/`
  as a third top-level folder (fixed via explicit
  `[tool.setuptools.packages.find]`), and `flet-cli` not actually
  pulling in `pyinstaller` as a dependency despite needing it (fixed by
  listing it explicitly). Also fixed a real pre-existing bug this
  surfaced: `about_view.py`'s version display read `pyproject.toml`
  directly off disk, which would have silently broken in a packaged
  build — now uses `importlib.metadata.version("verdict")`. This
  unblocks `SCHEDULED_SCANS_DESIGN.md` (Task Scheduler needed a stable
  packaged exe path, which now exists) — Scheduled Scans itself is
  still a separate, not-yet-started implementation task. **Real bug
  found only by manually running the built exe**: every winget
  subprocess call flashed a visible console window (needs
  `creationflags=CREATE_NO_WINDOW` under a `--noconsole` parent, never
  visible in dev mode) — fixed in `winget_cli.py`/`winget_scanner.py`.
  Test suite: 405 passing.
- **Not yet built:** vendor-native driver version sourcing (gated on its
  own future Security review — see DRIVER_SOURCING.md/ROADMAP.md),
  driver/firmware write-paths (separate, still-unapproved Security
  review), Scheduled Scans (design complete, no longer blocked — see
  SCHEDULED_SCANS_DESIGN.md), CI (no GitHub Actions workflow exists
  yet). `RealActionExecutor` (software write-path) IS built — see
  above, this line previously and incorrectly still listed it as not
  yet built after it shipped.
- **How to run it:** `python -m pytest tests/` to verify (508+ tests,
  should run in well under 1s — if it's taking seconds, something is
  doing real I/O it shouldn't be, see the `test_report_view.py` autouse
  fixture for why that matters). `python -B -m verdict.ui.report_view` to
  launch the UI (the `-B` avoids stale `.pyc` bytecode caches, which has
  caused real "my fix isn't showing up" confusion at least once in this
  project's history — if a fix doesn't seem to apply, try `-B` and/or
  clear `__pycache__` before assuming the code is wrong).

If you're picking this project back up after a gap, skim `git log` and `CHANGELOG.md`'s Log section, or ask the user what's changed before assuming this section is still accurate — update it as work lands so the next session (this laptop, another machine, another chat) starts oriented instead of guessing.
