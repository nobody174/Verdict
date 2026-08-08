<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — Changelog

Detailed history of what's actually been built, in the order it happened
— real bugs found, real design decisions made, real verification against
this machine's actual installed software/hardware. This is the "what
happened and why" record; see [`ROADMAP.md`](./ROADMAP.md) for what's
planned next and [`BACKLOG.md`](./BACKLOG.md) for parked ideas/gaps.
Formerly `PROGRESS.md` (renamed 2026-08-08 to fold ongoing work into one
history file instead of leaving it frozen at the initial autonomous run).

---

## 2026-08-09 — Rebuilt the packaged exe; documented that it's a manual snapshot

User-reported: the Light/"Match system" theme feature (below) still
showed the old "(coming soon)" labels and did nothing when saved, in
the already-running packaged `dist/Verdict/Verdict.exe`. Root cause was
obvious once checked: that exe was built before the theme commit, and
nothing about a source change or `git pull` ever touches `dist/` — the
packaged build is a manual snapshot, not live code, and this project
had no CI step or documentation saying so. Re-ran
`scripts/build_package.py` (passed its own test-suite hard gate, 508
tests) to produce a current exe. Fixed the actual gap this exposed:
added an explicit note to `PACKAGING.md` that the packaged exe never
auto-rebuilds and must be manually re-run after a source change, and
fixed a separately-noticed stale docstring in `scripts/build_package.py`
still claiming "no CI pipeline exists yet" (CI has existed since
2026-08-08, hardening gauntlet round 7).

## 2026-08-09 — Light theme + "Match system" built (UX_SPEC.md 4 item 2)

Closed a real, long-standing gap: Settings' Theme selector has offered
Dark/Light/Auto since 2026-08-07, but only Dark ever rendered anything
— Light and Auto were persisted preferences with no palette behind
them, explicitly labeled "(coming soon)" per the Trust Model (an
unbuilt option must never look like it works).

**Design work first, not skipped.** No light-mode reference mockup
exists (`design/DESIGN_DIRECTION.md` only locks the dark palette,
sampled from `Verdict_Main.png`'s pixels) — built a real light palette
using the same role mapping as dark (background/surface/border/accent/
text-primary/text-secondary/4 status colors), with every text and
status color pairing checked against a real WCAG relative-luminance
contrast calculator before being accepted, not eyeballed. Every pairing
clears 4.5:1 (AA for normal text) except BORDER-on-BACKGROUND, which is
a subtle divider line, not text, so AA doesn't apply. The accent hue
needed a real adjustment: a straight brightness-invert of the dark
palette's `#5DC5DE` measured under 3:1 on a white background — darkened
to `#0B7590` (same cyan-teal hue, verified same brand identity, just
enough darker to clear 4.5:1 on both BACKGROUND and SURFACE) rather
than shipping an inaccessible accent color.

**Mechanism.** `verdict/ui/theme.py` restructured from flat hex
constants into two real `Palette` dataclass instances (`DARK`, `LIGHT`)
behind a `set_active_theme()` function that reassigns the module's
`BACKGROUND`/`ACCENT`/etc. globals in place. This was the one real
design decision worth getting right: with 99 real `theme.X` usages
across 7 UI modules (confirmed via grep before starting), rewriting
every call site to accept a Palette parameter or call a function would
have been a much larger, riskier diff for identical visible behavior.
Reassigning the module's own globals means every existing
`theme.BACKGROUND`-style read anywhere in the codebase becomes live
with zero call-site changes, since Python module attribute lookups
always re-read the current namespace, not a value snapshotted at
import time.

**"Auto" resolution.** New `verdict/ui/theme_detection.py` reads the
real Windows OS theme preference — `HKCU\...\Themes\Personalize\
AppsUseLightTheme`, the same key Windows' own Settings app writes,
confirmed live on this machine via `Get-ItemProperty` before the module
was written, not assumed from documentation. Uses `winreg`, the same
mechanism already used throughout this codebase for the registry
scanner and Startup Manager — no new dependency. Fails closed to dark
on any read failure (missing key, permission issue, unusual Windows
configuration), matching this project's fail-closed discipline: an
unreadable OS preference must never crash Settings or silently default
to the newer, less-visually-exercised light palette. Resolved once per
call, not polled/watched live — documented explicitly in the Settings
copy that a mid-session OS theme change won't hot-apply until the next
save or restart, rather than silently promising live-following
behavior it doesn't have.

**Applies without a restart.** Wired into `report_view.py`'s `main()`
at startup and into the Settings-save closure, which already had the
exact "apply without restart" pattern this needed (the same holder-based
mechanism `description_length` already used) — a theme change now
re-resolves the palette, updates `page.bgcolor`, and rebuilds the
current screen via the same `page.controls.clear()`/`page.add()` full
rebuild every other screen transition in this module already uses.
Confirmed structurally (not visually — no headless-GUI screenshot
driver exists for this native Flet desktop app in this environment,
flagged explicitly rather than silently skipped) that a Flet control's
color is captured at construction time and is NOT reactive, which is
exactly why the full rebuild (not an incremental `.update()`) is
required for a switch to actually take visible effect.

Removed the "(coming soon)" labels from Settings' Theme dropdown and
rewrote its explanatory copy to accurately describe the real
not-live-following behavior of "Match system."

New tests: `tests/test_theme.py` (18 tests — palette switching,
distinctness, and a parametrized WCAG contrast check against BOTH the
new light palette and the original dark palette, the latter confirming
the pre-existing hand-picked colors also happen to already clear AA),
`tests/test_theme_detection.py` (4 tests — real-registry-value
agreement, a genuinely nonexistent registry path for the fail-closed
branch, and setting-resolution delegation), following this codebase's
established "exercise the real winreg boundary rather than mock it
away" convention (`test_startup_scanner.py`/`test_startup_executor.py`).

Test suite: 486 → 508 passed.

## 2026-08-09 — Real bug found and fixed: descriptions silently failing for every multi-line winget description

User-reported gap: several real, winget-tracked, correctly-matched apps
(Git, Raspberry Pi Imager, PowerShell 7, Python Launcher, Godot Engine,
GPU-Z, Corsair iCUE5, Blockbench) all showed "no description available"
despite `winget show` genuinely having real vendor descriptions for
every one of them. Investigated systematically rather than guessing:
confirmed via `winget list`/`winget show` that all of them have real
winget package IDs and real Description: fields; confirmed via
`scan_system()` that the registry-to-winget_id matching itself was
correctly resolving every one of them; isolated the actual break to
`fetch_winget_metadata` returning `None` for all of them.

**Root cause**: `winget show`'s own output format for the `Description:`
field is inconsistent — a short description stays inline
(`Description: text...`, e.g. Piriform.CCleaner), but a long
description wraps onto one or more indented continuation lines below a
bare `Description:` header (e.g. Git.Git, confirmed via real
`winget show Git.Git` output). `_parse_field` in
`verdict/enrichment/winget_metadata.py` only ever handled the inline
shape — every package sampled during that module's original manual
verification pass happened to have a short description, so the
multi-line shape was never exercised and silently returned `None` for
every app whose real description was long enough to wrap. This affected
every app in that category, not just the ones reported — a systemic
gap, not a per-app coverage limitation.

**Fix**: `_parse_field` now checks for an inline value first (unchanged
behavior for short descriptions), and if the header line is bare,
collects indented continuation lines until it hits the next unindented
field or a blank line. Verified against all 9 real previously-broken
apps plus the original CCleaner case — every one now resolves its real
description; the multi-line-vs-inline distinction is exactly what
winget itself chooses per-package, confirmed live rather than assumed.

Added 2 regression tests using real captured `winget show Git.Git`
output (`test_parses_multiline_description_that_wraps_onto_indented_continuation_lines`,
`test_multiline_description_stops_at_next_unindented_field`) —
confirmed the existing Release-Notes-exclusion test still passes
unchanged, since that case (an indented block NOT directly following
`Description:`) is a different code path.

Noted, not fixed, as a separate minor gap: `Corsair.iCUE.5`'s real
description contains a smart-quote character that renders as `�`
(mojibake) even with the fix — a pre-existing `winget show` stdout
encoding mismatch (the CLI's own output isn't always genuinely UTF-8
despite `run_winget_show` requesting `encoding="utf-8", errors="replace"`),
unrelated to this parsing bug. See `BACKLOG.md`.

Test suite: 484 → 486 passed.

## 2026-08-08 — Post-launch cleanup: removed stale files, updated doc index

Full repo inventory (every tracked file checked for whether it's still
referenced/current) after the public launch. Removed:

- **`BLOCKERS.md`** — content was stale/superseded. Its "no live
  vendor-native driver version source" item was already fully covered
  by `DRIVER_SOURCING.md`/`BACKLOG.md`; its other item, the Poetry-style
  `pyproject.toml` parsing gap, was **not** tracked anywhere else —
  migrated into `BACKLOG.md` before deleting the file, and updated the
  one code comment referencing it (`verdict/project_scanner/parsers.py`'s
  `parse_pyproject_toml` docstring, `BLOCKERS.md` → `BACKLOG.md`).
- **Two rejected-candidate design mockups**
  (`design/mockups/2026-07-31 21 05 01.png`,
  `design/mockups/2026-07-31 21 47 02.png`) — the "second candidate
  mockup" whose muted-teal palette was explicitly compared against and
  rejected in favor of `Verdict_Main.png` (see this file's own
  2026-08-08 design-direction entry). The decision and reasoning are
  already preserved in text; the image files served no ongoing
  reference purpose. `Verdict_Main.png` itself — the actively-cited
  design reference locked into `theme.py` and `design/DESIGN_DIRECTION.md`
  — was kept.

Also fixed a real doc-staleness gap found during the same inventory:
`README.md`'s own documentation index was missing rows for two docs
that already existed (`SCHEDULED_SCANS_DESIGN.md`,
`PUBLIC_REPO_READINESS.md`) — added, and removed the now-dead
`BLOCKERS.md` row.

Everything else in the repo (all other top-level docs, all `design/`
files still referenced, all build-artifact directories, which are
already gitignored and untracked) was checked and found to still be
live, current, and in use — no further removals.

Test suite: 484 passed, unchanged (docs-and-file-removal only, no
behavior change).

## 2026-08-08 — Gauntlet complete: repo public, CI green

Closing entry for the day's full "Hardening — the Pre-Release Gauntlet"
run (rounds 1-7, all above/below in this file) plus the multi-hat audit
that started it. Final state, independently re-confirmed after the CI
dependency fixes:

- `python -m pytest tests/ -q` — **484 passed**, 0 failed, 0 skipped.
- `ruff check --select F,B --line-length 100` — clean.
- `git status -sb` — working tree clean, `main` in sync with
  `origin/main`, nothing uncommitted or unpushed.
- Repo visibility — **public** (`gh repo view` confirms
  `"visibility":"PUBLIC"`).
- GitHub Actions CI (`.github/workflows/ci.yml`) — **all three jobs
  green** on the latest push (Lint, Security scan, Test suite), run
  `31276831389`.

Everything from the original multi-hat audit's ROADMAP.md items through
the CI/CD build-out is done, verified against real code (not just
changelog prose, per the round-6 Project Reviewer closing pass), and
live on a public repo with a working, green CI pipeline.

## 2026-08-08 — First real CI run caught two genuinely missing dependencies

The pipeline's actual first run on GitHub (triggered by pushing the
public-repo-footer commit) failed the test job: `No module named
pytest`. `pytest` itself was never declared anywhere in
`pyproject.toml` — every local dev run on this machine happened to
already have it installed globally, so the gap was real but invisible
until a genuinely clean runner exposed it. Added a new `test` optional-
dependency group (`pytest>=8`) and updated the workflow's test job to
install `.[packaging,test]`.

Re-verifying locally in an actually fresh venv (not just re-running the
existing dev environment, which was the mistake that let this hide the
first time) surfaced a second, more serious gap: `psutil` — imported
directly in `verdict/system_info/summary.py`, no fallback — was also
missing from `dependencies` entirely, again masked only by it already
being installed globally on this dev machine. This one would have
broken `verdict/ui/home_view.py` and `verdict/ui/report_view.py` (both
import `system_info.summary` transitively) for any real fresh install,
not just CI — a genuine, previously-undetected packaging bug, not a
CI-only artifact. Added `psutil>=5.9` to `dependencies`.

Re-verified end-to-end in a fresh venv after both fixes: `pip install
-e ".[packaging,test]"` then `pytest tests/ -q` — 484 passed, 0
errors. Also re-ran `pip-audit` and `ruff check --select F,B` in the
same clean venv — both still clean with `psutil` added to the tree.

This is exactly the failure mode CI existed to catch — a real gap in
what "works on my machine" quietly assumed — closed the same day it
was found, before merging or re-running.

## 2026-08-08 — Hardening gauntlet, round 7: DevOps/CI-CD Engineer

Built the actual GitHub Actions pipeline — `.github/workflows/ci.yml`
— lint, security scan, and tests as three separate jobs, staged
(`test` depends on `lint` and `security` both passing first, so a
lint failure fails fast before the slower test job runs). Runs on
`windows-latest`, not the default `ubuntu-latest`, deliberately: this
project's runtime dependency (`pywin32`) and its test suite's mocks
both assume a real Windows environment — an ubuntu runner can't even
install `pywin32`.

**Every check verified locally before being allowed to gate anything**,
per this project's own workflow discipline:

- **Lint (`ruff check --select F,B --line-length 100`)** — a
  deliberately focused ruleset, not ruff's full default set. Trying
  the full default ruleset against this exact codebase first produced
  50 findings, almost entirely stylistic (import-sort order, line
  length, `__all__` ordering) with zero real bugs among them — the
  wrong signal-to-noise ratio for a pre-release safety gate. `F`
  (pyflakes) + `B` (bugbear) found exactly 2 real issues, both genuine
  dead imports (`import pytest` unused in `tests/test_categorizer.py`,
  `import json` unused in `verdict/scanner/winget_scanner.py`) — fixed
  directly, both confirmed real via grep before removing.
- **Security scan (`pip-audit`)** — confirmed the naive approach
  (running `pip-audit` against a developer's own global environment)
  is wrong: it picked up ~15 completely unrelated packages (torch,
  spotipy, werkzeug — nothing to do with Verdict) with no way to scope
  it down. Fixed by installing into a clean, isolated environment
  first (`pip install -e .`), which naturally scopes the scan to only
  Verdict's own declared dependency tree — verified by building a real
  throwaway venv locally and confirming the scoped result only reports
  on `flet`/`pywin32`/`pillow`, not the wider machine. Also found and
  fixed a real gate-breaking issue during local verification: a fresh
  venv's bundled `pip` (25.0.1) already carries 6 known CVEs of its
  own, which would have failed this check on every single run
  regardless of Verdict's actual dependencies — fixed by upgrading pip
  itself as the first step, confirmed locally (`pip-audit` result went
  from "6 known vulnerabilities" to "No known vulnerabilities found").
- **Test suite (`pytest tests/ -q`)** — confirmed working via the same
  `pip install -e .[packaging]` path the workflow uses, not just the
  ad-hoc dev environment: 484 passed.

Repo flipped from private to public (`gh repo edit --visibility public`)
immediately after this commit, per the user's explicit prior direction
to make the switch right before the CI pipeline's first real run —
GitHub Actions minutes are free for public repos, so doing this in that
order avoids any billing concern for a workflow that hadn't even run
yet. Updated every top-level doc's `*Repo: ... (private)*` footer to
`(public)` to match.

Test suite: 484 passed, unchanged (the 2 lint fixes were dead-import
removals with no behavior change).

## 2026-08-08 — Hardening gauntlet, round 6: Project Reviewer (closing pass)

Final closing-the-loop verification pass over rounds 1-5's claims —
not a new audit, a confirmation that each specific fix actually landed
in the real code/docs, not just in changelog prose. Directly read
(not just grepped) every file the earlier rounds claimed to have
changed:

- `verdict/ui/act_view.py` — confirmed `confirm_button` really starts
  `disabled=True` and only clears via `on_acknowledgment_changed`,
  which calls `page.update()` (not `confirm_button.update()`).
- `verdict/act/models.py` — confirmed `build_winget_upgrade_command_tokens`
  really uses the `_ALLOWED_WINGET_ID_CHARACTERS` allowlist plus
  `_MAX_WINGET_ID_LENGTH = 256`, and confirmed both
  `verdict/act/confirmation_flow.py` and `verdict/act/action_executor.py`
  really call this one shared function rather than building the argv
  independently.
- `verdict/ui/report_view.py` — confirmed `render_report` reads
  `description_length = app_settings_holder[0].description_length`
  freshly inside the closure on every call (not hoisted/captured once
  in `show_software_report`), and confirmed `_LABEL_COLORS` maps all
  four `VerdictLabel`s to `theme.STATUS_SAFE`/`STATUS_CAUTION`/
  `STATUS_HOLD`/`STATUS_DISMISSED`, no hardcoded Material colors left.
- Grepped `README.md`, `CLAUDE.md`, `FIRST_TIME_USER_GUIDE.md`,
  `PUBLIC_REPO_READINESS.md`, `UX_SPEC.md` for every specific stale
  claim the changelog said was fixed ("445+"/"205+ tests", "does not
  exist in this codebase yet", "strictly read-only", the stale
  `tomllib` About-panel description, the "gated on Security approving"
  `RealActionExecutor` self-contradiction) — all confirmed gone; the
  only remaining hits are inside `CHANGELOG.md`'s own historical prose
  describing the fixes, which is correct and expected.
- `BACKLOG.md`/`ROADMAP.md` — skimmed against the current codebase;
  both internally consistent with what's actually built (driver
  write-path, vendor-native driver sourcing, and Poetry-style parsing
  are correctly still listed as not-yet-built; the six "Next up"
  multi-hat audit items are correctly all struck through as done).

**One small, real discrepancy found and fixed:**
`PUBLIC_REPO_READINESS.md`'s Build & CI section claimed "484+ tests in
well under a second" — the real wall-clock time is ~5.7s, not under a
second (still fast, just not accurately described). Corrected to "~6
seconds."

Full fresh `pytest tests/` run: **484 passed, 0 failed, 0 skipped.**
`git status -sb` confirmed a clean working tree with the local `main`
branch even with `origin/main` before this pass's own commit.

**Verdict: PASS.** Every specific fix claimed across hardening gauntlet
rounds 1-5 was independently verified against the real current code and
docs, not just changelog prose, and holds up exactly as described. No
regressions found. CI/CD and repo-visibility work explicitly left
untouched, out of scope for this pass.

## 2026-08-08 — Hardening gauntlet, round 1: Project Reviewer

First full pre-release hardening pass (per this project's own
workflow cheatsheet). Project Reviewer step ran against the entire
codebase including every fix from today's earlier multi-hat audit —
came back with no Critical findings, confirming the write-path's
per-item enforcement, timeout, and failure-honesty guarantees all hold
under direct code reading. Two real-but-minor findings closed
immediately:

**Finding 1 — missing confirmation checkbox (fixed).**
`PHASE3_WRITE_PATH_DESIGN.md` Section 4's approved flow (the flow
Section 9's Security sign-off references) specifies an explicit
"I understand this will modify my system" checkbox — this had never
actually been built, a real gap between the approved design and what
shipped. `act_view.py`'s "Confirm update" button now starts disabled
and only enables once the checkbox is checked. Found and fixed a
second real bug while adding the test for this: the button's own
`.update()` call requires the control to already be attached to a
live page tree — switched to `page.update()`, matching this
codebase's established pattern everywhere else.

**Finding 2 — command built/compared as strings across two files
(fixed).** `confirmation_flow.py`'s `command_preview` and
`action_executor.py`'s real subprocess argv were built independently
as separate f-strings/lists, only checked for agreement after the
fact via string comparison — safe in practice, but a fragility
maintained only by convention. Extracted a single
`build_winget_upgrade_command_tokens()` in `verdict/act/models.py`,
used by both call sites — "what the user confirmed" and "what
actually runs" are now the same Python list from one function, not
two independently-formatted strings.

**Also fixed:** stale test-count figures in `README.md`/`CLAUDE.md`
("445+" → the real current "473+").

Test suite: 472 → 473 (checkbox-enabling regression test).

## 2026-08-08 — Hardening gauntlet, round 2: Security Auditor

Dedicated Security Auditor pass, specifically because Phase 3's
real write-path is the first code in this project's history that can
genuinely modify a user's system. **No Critical or High findings.**
Traced the full data path of `winget_id` from origin (parsed from this
machine's own local `winget list` output) through to the real
subprocess call, confirmed `subprocess.run` is always called with a
list argv and `shell=False` (never `shell=True` anywhere in this
codebase) — no shell-injection path exists. Confirmed clean: secret
handling (`.env`/SteamGridDB key never appears in any audit log or
exception message; `git log --all --full-history` across the repo's
entire commit history returned zero hits for the key or `.env`),
privilege escalation (zero calls to `ShellExecute`/`runas`/elevation
anywhere in the codebase), every real network/subprocess call has an
explicit hardcoded timeout, Startup Manager's write path only ever
operates on entries it enumerated itself (no path-traversal surface),
and a full public-repo leak sweep (grepped for the local username and
any credential-shaped string across all tracked files — only harmless
hits: a checklist reminder and an unrelated test fixture string).

Two Medium hardening findings, both closed same day:

- **`winget_id` had no defensive sanitization before reaching the real
  subprocess call.** Confirmed not exploitable (see above), but
  `build_winget_upgrade_command_tokens()` now rejects any `winget_id`
  containing a control character, cheap insurance against a
  bizarrely-formatted `winget list` row.
- **`CREATE_NO_WINDOW` + a hypothetical interactive third-party
  installer** — documented, not fixed (the existing 600s-timeout +
  always-honest-failure-output path already bounds and surfaces this
  case correctly; a crisper error message for this specific scenario
  is a future nice-to-have, not a Trust Model gap). See
  `PHASE3_WRITE_PATH_DESIGN.md` Section 10 for the full writeup.

Test suite: 473 → 478 (5 new tests for `build_winget_upgrade_command_tokens`'s
control-character rejection, in a new `tests/test_act_models.py`).

## 2026-08-08 — Hardening gauntlet, round 5: Release Manager

Committed and pushed the entire session's uncommitted work (categorization,
enrichment/icons/descriptions, Settings, Startup Manager, the Security-
approved Phase 3 software write-path, Phase 4 packaging, the multi-hat
audit, and hardening gauntlet rounds 1-4) to `origin/main` in two
checkpoint commits — full history had been accumulating locally across a
long session and had never been pushed. Verified clean before pushing:
`.env`/`secrets.json` confirmed never committed at any point in this
repo's history (`git log --all --full-history`, both a content grep for
a key-shaped value and a filename check), and no personal machine path
or username leaks into any tracked file (one harmless test-fixture
string, `"Roblox Player for Vartd"`, is the only match and is unrelated).

Closed the two remaining open items in `PUBLIC_REPO_READINESS.md`'s
Code & Secrets section (the history secret scan and the personal-path
leak check) — both now checked off. The only item left open on that
checklist is CI/CD, which is the explicit next step in this same
session, and `CONTRIBUTING.md`, deferred pending a licensing-intent
decision only the user can make.

Test suite: 484 passed, unchanged (no code changes this round beyond
committing existing work and updating `PUBLIC_REPO_READINESS.md`'s
checklist state).

## 2026-08-08 — Hardening gauntlet, round 4: Design Critic + Documentation Architect

**Design Critic pass.** Read every `verdict/ui/*.py` module against
`ARCHITECTURE.md`, `PHASE3_WRITE_PATH_DESIGN.md`, `README.md`, and
`FIRST_TIME_USER_GUIDE.md`. One real, concrete bug found and fixed:

- **Verdict card badges weren't using the theme's own status-color
  palette (fixed).** `theme.py` defines `STATUS_SAFE`/`STATUS_CAUTION`/
  `STATUS_HOLD`/`STATUS_DISMISSED` specifically for "verdict status
  colors" per UX_SPEC.md 4 (its own docstring says so), and every other
  UI module that needed a status-meaning color already used them
  (`act_view.py`'s success/failure dialog, `startup_view.py`'s failure
  dialog, `progress_view.py`'s progress bar). `report_view.py`'s
  `_verdict_card` — the actual badges these colors were established
  for — was instead using unrelated hardcoded Material colors
  (`ft.Colors.GREEN_700`/`AMBER_800`/`BLUE_GREY_700`/`GREY_600`), a real
  drift from the theme module's canonical palette that also left
  `STATUS_DISMISSED` entirely unused. Switched `_LABEL_COLORS` to the
  theme constants; no test depended on the old hardcoded values, so
  fixing this required no test changes. Everything else in the UI layer
  read as consistent with the Trust Model on direct inspection — no
  other concrete bugs found (no missing empty states, no stale
  docstring-vs-code mismatches within the UI modules themselves).

**Documentation Architect pass.** Reviewed every top-level doc for stale
claims and broken internal links. No broken links found (every
`[label](./File.md)`-style reference across all 15 top-level docs points
at a file that actually exists). Several real staleness issues found and
fixed:

- **`PUBLIC_REPO_READINESS.md`** still claimed "205+ tests" from an
  earlier pass — updated to the real current 484+.
- **`FIRST_TIME_USER_GUIDE.md`** — the user-facing guide — still said
  "Verdict does not update anything for you... strictly read-only,"
  written before Phase 3's software write-path existed and now flatly
  contradicted by every other doc (README, CLAUDE.md, ARCHITECTURE.md).
  This is exactly the kind of stale claim the Trust Model exists to
  prevent, just in a doc instead of the app itself. Rewrote to describe
  the real per-item confirmation flow accurately, updated the "What
  Verdict will never do" list to be precise about what's actually
  automatic (nothing) vs. available-with-confirmation (software updates)
  vs. not-yet-offered (driver/firmware), and fixed a "Phase 1-2 complete"
  claim to reflect the real Phase 1-4 state.
- **`UX_SPEC.md` Section 6** still described the About panel reading its
  version from `pyproject.toml` via `tomllib` — this was true when
  originally written but was changed during Phase 4 packaging work
  (confirmed broken in a frozen build, fixed to use
  `importlib.metadata`) without this doc being updated. Corrected to
  match `about_view.py`'s actual current implementation.
- **`CLAUDE.md`** had a direct internal self-contradiction: its "Where
  things stand" section states in one paragraph that `RealActionExecutor`
  was built and Security-approved 2026-08-08, then a few paragraphs later
  its own "Not yet built" list still said "`RealActionExecutor` (gated on
  Security approving PHASE3_WRITE_PATH_DESIGN.md)" — stale text left over
  from before that gate closed. Also fixed a nearby claim that
  `PUBLIC_REPO_READINESS.md`/`FIRST_TIME_USER_GUIDE.md` were "still
  planning docs," when both are actually complete, current documents.

No PUBLIC_REPO_READINESS.md item was silently resolved — the two
still-open items there (full git-history secret scan not yet run with a
dedicated tool; personal local machine path not yet exhaustively grepped
across every file) remain genuinely open and are called out below for
the user's own decision, not fixed unilaterally, since both are
one-time, security-adjacent actions better done deliberately right
before the actual publish moment rather than spot-fixed mid-hardening-pass.

Test suite: 484 passed, unchanged (no new tests needed — the one code
fix has no new externally observable behavior beyond a different but
still-valid color value, and every doc fix is prose-only).

## 2026-08-08 — Hardening gauntlet, round 3: QA/Playtester + Devil's Advocate

QA/Playtester pass came back clean — no reproducible bugs found across
the software/driver report flows, the Act confirmation dialog, or
Settings. Devil's Advocate pass (deliberately adversarial re-reading of
round 2's own fixes) found two real-but-minor gaps, both closed:

**Finding 1 — the control-character check from round 2 was itself
incomplete (fixed).** The original `ord(ch) < 32` check missed DEL
(`\x7F`, a real ASCII control character), and separately missed
Unicode format/control-adjacent characters entirely (RTL override
U+202E, zero-width space U+200B) — a follow-up attempt using
`unicodedata.category(ch) in ("Cc", "Cf")` still missed non-breaking
space (category `Zs`) and Unicode line separator (`Zl`), confirmed by
direct testing. Replaced the whole approach with an allowlist
(`_ALLOWED_WINGET_ID_CHARACTERS`) of only known-safe characters, which
can't have the same class of gap by construction. Verified against all
190 real `winget_id`s on this machine: 0 false rejections — this
caught a real omission during development, an earlier draft of the
allowlist forgot `+`, which would have wrongly rejected 3 real
packages (`Microsoft.VCRedist.2015+.x64`, `Microsoft.VCRedist.2015+.x86`,
`Notepad++.Notepad++`). Also added `_MAX_WINGET_ID_LENGTH = 256` (the
real longest `winget_id` observed on this machine is 85 chars) to
close a DoS-shaped gap: a 5-million-character string was previously
accepted and would have been rendered into a fixed-width confirmation
dialog.

**Finding 2 — stale-closure risk in the software report's re-verify
flow (fixed).** `show_software_report`'s `description_length` was read
once from `app_settings_holder[0]` and closed over by `render_report`
— if a user changed Settings' Description Length while a report was
open, a subsequent re-render (via the show/hide-Dismissed toggle, or a
single-app re-verify after an update) would keep using the stale value
captured at the moment the report was first opened, not the current
Settings value. Moved the read inside `render_report` itself so every
render re-reads the live holder, matching the pattern already used for
`project_config_holder`/`app_settings_holder` elsewhere in this module.

Test suite: 478 → 484 (6 new tests for the allowlist's edge cases in
`tests/test_act_models.py`; Finding 2 has no dedicated new test — the
existing report-rendering tests already exercise `render_report`, and
the fix is a straightforward closure-scope correction with no new
externally observable behavior to assert beyond what those tests
already cover).

---

## 2026-08-08 — Multi-hat audit + working through the findings

Ran a structured, multi-hat (Product Architect / Data Model Auditor /
Software Intelligence Researcher / Asset Extraction Engineer / UX
Reduction Designer / QA / Security Reviewer / Roadmap Planner) audit
pass against real numbers pulled from this machine's actual scan (233
software verdicts, 152 driver verdicts). Findings recorded in
ROADMAP.md's "Next up" and BACKLOG.md before any fixes started, then
worked through one at a time with a full test run after each.

**README.md freshness (fixed).** Described Phase 3 as "does not exist
in this codebase yet" — stale; Phase 3's software write-path is now
Security-approved and built. Rewrote the Status section, Features
list, and Trust Model section to reflect the real "Review update"
capability accurately (still never silent, still never bulk, still
per-item confirmation only). Fixed the test-suite claim ("well under a
second" → the real current 445-test, ~6s figure) and added
CHANGELOG.md/ROADMAP.md/BACKLOG.md to the project-documents table
(didn't exist when the README was first written).

**Driver report hide-toggle (built).** Confirmed via a real scan:
152/152 driver verdicts are Dismissed today, since
`NoOpDriverVersionSource` is the only driver version source that
exists — the unfiltered driver report is 100% noise for every current
user. Applied the same hide-Dismissed-by-default pattern already
shipped for the software report, with its own explicit toggle
("Show N driver(s) with no update available"). Same discipline: never
silently drops data, only what's rendered.

**Auto-expand actionable category sections (built).** Once Dismissed
verdicts are hidden by default, remaining category sections are small
— on this machine, the software report now shows the ~27 apps that
actually need a decision instead of 233. `_category_section` gained an
`expanded` flag; `build_report_view` sets it per-category to whether
any verdict in that section isn't Dismissed. A section with nothing
actionable (or the driver report, which has no per-item action button
yet) stays collapsed as before — removes an extra click for what's now
the common case rather than changing the default indiscriminately.

**Winget-matching heuristic improvement (built, researched first).**
The audit's headline number — 162/233 real apps (70%) with no
`winget_id` — turned out to be mostly a genuine winget catalog
coverage gap (games, hardware-vendor RGB/HAL components, Windows
update KBs — winget simply has no listing), confirmed by checking each
unmatched app individually against the real winget package list rather
than assuming a matching bug. Two real, narrow matching gaps were
found and fixed: (1) a trailing bare architecture/version token
("PowerShell 7-x64" vs winget's "PowerShell") that `_normalize`'s
paren-stripping doesn't catch since there's no parens; (2) MSI
sub-component registry entries (confirmed via a real Python 3.12
install: 9 separate registry entries — Executables, Documentation,
Test Suite, etc. — for one winget-listed umbrella package). A broader
"strip any extra trailing words" rule was tested against the real
dataset first and rejected — it produced two dangerous false
positives ("Microsoft Edge WebView2 Runtime" incorrectly matching
"Microsoft Edge"; "Epic Games Launcher Prerequisites (x64)" incorrectly
matching "Epic Games Launcher") — replaced with a narrow, explicit
allowlist of confirmed-real MSI sub-component suffix words instead.
Real result on this machine: 71/233 → 81/233 apps now have a real
winget_id, zero false positives on the actual dataset used to design
it. New `tests/test_system_scanner.py` (didn't exist before) locks in
both real fixes and both rejected false-positive cases as explicit
regression tests.

**SteamGridDB name-based icon lookup for non-Steam games (built).**
The Steam icon tier was previously gated entirely to steamapps-rooted
installs (an unambiguous local AppID via `.acf` manifests, no fuzzy
matching). Added a second tier for "Games"-category apps NOT under a
steamapps folder — GOG/Epic/standalone installs (Battle.net, Diablo
IV, Ubisoft Connect, etc.) that the AppID path can't reach at all.
Uses SteamGridDB's `/search/autocomplete/{term}` endpoint, but only
ever accepts a result whose name matches EXACTLY after normalization —
confirmed via a real live query that a search for "Destiny 2" also
returns unrelated games ("Fighter Destiny 2," "Tales of Destiny 2");
a near-miss is treated as no result, never a guessed icon shown with
confidence. `is_game` threads from `build_report_view` (which knows
the category from `group_verdicts_by_category`) through `_verdict_card`
→ `_app_icon` → `get_icon_path` — `extractor.py` itself still has no
categorizer dependency, the caller opts in explicitly. Real result on
this machine: 12/13 non-Steam games resolved a real icon; the one miss
(Baldur's Gate 3) is an honest, accepted limitation — the registry's
"Baldur's Gate 3" (Arabic numeral) doesn't exactly match SteamGridDB's
own canonical "Baldur's Gate III" (Roman numeral), and the strict
exact-match design deliberately prefers a real miss over a guessed
match. New tests across `test_steamgriddb.py`, `test_icon_extractor.py`,
and `test_report_view.py` (12 new tests) — none touch the real network,
all mocked, but the design itself was verified live against the real
SteamGridDB API and this machine's actual non-Steam game library before
being locked in as tests.

**RealActionExecutor command_preview hardening (built).** The audit's
Security Reviewer hat flagged that `_run_winget_upgrade` built its
subprocess argv by splitting `command_preview` on a space character —
confirmed via a real check against this project's own 190 real winget
packages that this was never actually exploitable (no `winget_id` on
this machine contains a space), but a string-split command-construction
pattern is a real fragility class worth removing outright rather than
leaving in place with just a comment. Rebuilt the argv structurally
from `action.winget_id`, with an explicit `if`/raise safety check
(deliberately not a bare `assert`, since those are stripped entirely
under Python's `-O` flag) that refuses to run if the structurally-built
command ever disagrees with the `command_preview` the user actually
confirmed. 2 new regression tests.

---

## 2026-08-08 — Second real user feedback pass (correction + two new features)

A second round of real testing against the rebuilt exe surfaced six
more issues — one was a correction of the FilePicker fix from the
prior pass that turned out to be wrong, one was the same class of bug
independently in the About links, one was a real silent-failure bug in
Startup Manager, one was misleading driver-card copy (already
addressed in this same file's next entry below), and two were genuine
UX improvements the user asked for directly.

**Corrected: the FilePicker fix from the prior entry was itself
wrong.** The prior fix guessed `page.services` exposed a
`.register_service()` method — confirmed wrong by a second real crash,
`'list' object has no attribute 'register_service'`. Reading
`flet/controls/base_page.py` directly (not just `Page`'s own source,
which doesn't show the property) revealed `services` is a `@property`
returning a plain `list[Service]`, same shape as `page.overlay`. Fixed
to `page.services.append(picker)`. The test fixture that "verified"
the first (wrong) fix was itself built around the same wrong
assumption — a fake object with a `.register_service()` method — which
meant the test suite could not have caught the mismatch; the fixture
now uses a real plain list so it actually exercises the same code path
Flet does.

**Fixed (properly, this time): About panel GitHub/Patreon links.** The
prior `ink=True` fix was necessary but not sufficient. Root cause:
`page.launch_url` is genuinely `async` in this Flet version (confirmed
via its `__wrapped__` function — the `@deprecated` decorator masks
this from a naive `inspect.iscoroutinefunction` check) and is also
deprecated in favor of `UrlLauncher`. The original `on_click` called it
synchronously, creating and immediately discarding a coroutine without
ever awaiting it — so nothing happened, silently. Fixed using an
explicit `ft.UrlLauncher` Service (same registration requirement as
`FilePicker`) with a real `async def on_click` handler. The test that
"passed" before called `on_click` synchronously and asserted an
immediate side effect on a synchronous fake — which could not have
caught a bug that only exists in the async path; the new test uses
`asyncio.run()` to actually execute the coroutine.

**Fixed: Startup Manager silently swallowed toggle failures.**
Confirmed via a real toggle attempt against this machine's actual HKLM
startup entries: `[WinError 5] Access is denied` (HKLM writes need
admin elevation Verdict doesn't request) — a real, common failure
(5/38 entries on this machine are HKLM), not an edge case. The
executor already reported this honestly via `StartupActionResult.error`,
but the UI never checked it — a failed toggle just silently reverted
with zero explanation, indistinguishable from "did nothing." Fixed:
`startup_view.py` now shows an explicit failure dialog with the real
error text and a note that HKLM entries need admin elevation.

**New: single-app re-verification after a real update.** Direct user
feedback: re-running the entire ~200+-app scan just to confirm one
app's update was too slow and disruptive. Added
`verdict.pipeline.run_single_app_scan(winget_id)` — re-verifies
exactly one app (fast: `scan_system()` alone is ~2s on a real machine,
confirmed by direct timing; the full scan's slowness comes from
looping `winget show` over every matched app, not from scanning
itself) without touching any other installed app. `act_view.py`'s
`request_update` now calls `on_finished(winget_id)` instead of
`on_finished()` so `report_view.py` can patch just that one card into
the existing verdict list and re-render, instead of re-running
`run_full_scan`. Still a genuine re-check against reality per this
project's Trust Model — never assumes `RealActionExecutor`'s reported
success is the truth — just scoped to the one app that could plausibly
have changed.

**New: hide up-to-date ("Dismissed") apps by default.** Direct user
suggestion: most apps are usually already up to date, and seeing every
one of them alongside the apps that actually need attention was
reported as clutter. Report view now hides Dismissed verdicts by
default with an explicit "Show N up-to-date apps" toggle — never
silently dropped from the underlying data, only from what's rendered;
the full, unfiltered verdict list is always what re-verification and
future re-renders work from.

Test suite: 439 → 445 (regression tests for the corrected FilePicker/
UrlLauncher fixes — this time actually exercising the code paths that
broke, not just re-asserting the same wrong assumption — plus new
tests for `run_single_app_scan` and the Startup Manager failure
dialog).

---

## 2026-08-08 — Real user feedback pass on the packaged build

The user ran a real, live smoke test of `dist/Verdict/Verdict.exe`
(post Phase 3) and reported five real issues, all investigated and
either fixed or documented as genuinely out of scope rather than
guessed at:

**Fixed: Settings crashed with a red "Unknown control: FilePicker"
box.** Root-caused by reading `ft.FilePicker`'s own source: it's a
`Service` in this Flet version, not a regular `Control` — the existing
code's `page.overlay.append(picker)` silently failed to register it.
Confirmed via a real upstream GitHub issue
([flet-dev/flet#6040](https://github.com/flet-dev/flet/issues/6040))
that this is a documented breaking API change in Flet 0.80+, not
something specific to this codebase. Fixed to
`page.services.register_service(picker)`. A second, related bug found
in the same investigation: `get_directory_path()` is now genuinely
`async` (confirmed via `inspect.iscoroutinefunction`) — the existing
code called it synchronously, which would never have returned a real
path even with correct registration. `_on_browse_clicked` is now
`async def` and awaits the picker. `verdict/ui/settings_view.py`.

**Fixed: GitHub/Patreon links in About did nothing.** Root cause: the
clickable `Container` was missing `ink=True` — every other working
clickable `Container` in this codebase (`home_view.py`'s buttons)
already sets it; `about_view.py`'s link rows were the one place that
didn't, found by comparing against the established working pattern.
`build_about_view` now takes `page` explicitly and both links are
confirmed (via a new test) to actually call `page.launch_url` with the
real URLs.

**Investigated and documented, not "fixed" — genuinely not achievable
with the current tech stack:** the mouse's dedicated back button
doesn't navigate back to the home page. Researched before attempting
anything: confirmed this is an open, unresolved Flutter limitation
(Flutter desktop cannot intercept mouse navigation buttons on Windows/
macOS/Linux without a third-party plugin not present in Flet's bundled
client) — not a Verdict or Flet bug. Documented in `BACKLOG.md` with
the real Flutter issue numbers rather than attempting something that
can't work at the Python layer.

**Improved: Startup Manager had almost no description coverage
(0/38 real entries on the user's machine).** Added 7 new
hand-researched entries to `verdict/startup/known_entries.py` for the
actual Registry Run values found on a real scan (SecurityHealth,
Corsair iCUE, Docker Desktop, Microsoft Copilot auto-launch, Java's
update scheduler, TightVNC, PicPick) — now 7/38 real coverage. The
remaining 31/38 gap is Task Scheduler entries with generic,
context-free internal names (`Logon`, `Retry`, `CacheTask`) that can't
be honestly described without their full task-folder path, which the
lookup doesn't currently consult — documented as a real, scoped
follow-up in `BACKLOG.md` rather than guessed at.

**Confirmed as expected, no action needed:** remaining
description/icon gaps in the software scan — already tracked in
`BACKLOG.md` from an earlier pass, user confirmed this matches
expectations.

Test suite: 431 → 436 (regression tests for the FilePicker fix, the
About-link fix, and the new known_entries coverage).

---

## 2026-08-08 — Phase 3 built: real software update write-path

Same day as the Security sign-off below: built `RealActionExecutor`
(`verdict/act/action_executor.py`) — the first code in this project
that genuinely modifies the user's system. Scoped exactly to the
approved `software_update` kind; refuses any other kind via
`UnapprovedActionKindError` rather than silently attempting it.

**Real bug found and fixed before it could ever hang a real update**:
`confirmation_flow.py`'s `command_preview` only included `--id
--exact` — confirmed via `winget upgrade --help` that a real
unattended call also needs `--disable-interactivity`,
`--accept-package-agreements`, `--accept-source-agreements`, or it can
block on an interactive license-agreement prompt (exactly the "hangs"
failure mode the Security sign-off's timeout requirement was written
to catch). Fixed the confirmation dialog to show — and the real
executor to run — the complete, real command; `RealActionExecutor`
splits `command_preview` itself rather than reconstructing the command
separately, so what the user confirms and what actually runs can never
drift apart.

Implements the Section 9 sign-off's explicit requirement directly: an
enforced 600s subprocess timeout (winget has no default of its own),
and every failure path — timeout, non-zero exit, `winget` missing from
PATH — shows the real output/reason verbatim, never a generic "update
failed" message. 14 adversarial tests (`test_real_action_executor.py`)
attack exactly these paths, all via mocked `subprocess.run` — no real
winget call in the test suite.

**New UI**: `verdict/ui/act_view.py` implements Section 4's
confirmation flow end to end — dialog shows the exact command, runs
the update asynchronously via `page.run_task()` (same pattern
`progress_view.py` established for scans, so a long `winget upgrade`
call never freezes the window), then shows an honest result dialog
with exit code and winget's raw output. `is_update_offerable()` gates
which verdicts even get a button (only Safe to Update/Proceed with
Caution with a real winget_id). Wired into `report_view.py`'s
`_verdict_card` as an explicit opt-in — `build_report_view()` only
renders a button when both `page` and `on_action_finished` are
supplied; the default call shape still renders the exact pre-Phase-3
read-only report (locked in by new tests in `test_report_view.py`).
After a real update completes or is cancelled, the app re-runs a full
scan rather than assuming the update worked — Trust Model: verify
against reality, never trust a reported success blindly.

Test suite: 419 → 431 passing (14 new for `RealActionExecutor`, 10 new
for `act_view.py`, 2 new locking in the button-rendering opt-in
contract on `build_report_view`; the pre-existing "no button anywhere"
test was rewritten rather than deleted, since its no-page-shape half
still holds and needed to keep being checked).

---

## 2026-08-08 — Phase 3 Security sign-off: software write-path approved

The user, acting as Security per TEAM.md's Decision Rights, reviewed
`PHASE3_WRITE_PATH_DESIGN.md` and approved the software (winget)
write-path for real implementation — recorded as that document's new
Section 9. Per-item `winget upgrade --id X` (no bulk), full
confirmation dialog showing the exact command before it runs, and "no
automated rollback, record the pre-update version + manual reinstall
command" for rollback are all approved as proposed. **Driver and
firmware write-paths remain explicitly unapproved**, deferred to a
fully separate future Security review — this sign-off does not extend
to them, per the proposal's own risk-tiering (Section 2).

One requirement was attached during review that the original proposal
hadn't spelled out: the real executor must set an explicit timeout on
the `winget upgrade` subprocess call (winget has no default timeout of
its own) and show winget's raw output verbatim on any failure —
timeout, non-zero exit, or unclear output — never a generic "update
failed" message. A precondition of the approval, not optional polish.

**No code changed in this specific entry** — this was the decision
record, made just before the implementation. See the entry directly
above (same day) for what was actually built from this sign-off.

---

## 2026-08-08 — Phase 4 packaging: first real build (PACKAGING.md)

Built the actual build script PACKAGING.md's plan had only described
in prose: `scripts/build_package.py` runs the full test suite as a
hard gate, then invokes `flet pack --onedir` (Flet's own PyInstaller-
wrapping packager, chosen over hand-writing a raw PyInstaller `.spec`
since it already knows how to bundle Flet's own Flutter/web-renderer
assets). Produced a real, working `dist/Verdict/Verdict.exe` (~121MB
one-folder build) — the first packaged build this project has ever
had.

**Real bug found and fixed before it ever shipped**: `about_view.py`'s
version display read `pyproject.toml` directly off disk relative to
its own file location — confirmed this would silently degrade to
"unknown" in a packaged build, since that file doesn't ship next to a
frozen exe. Fixed to use `importlib.metadata.version("verdict")`
instead, the standard PyInstaller-safe approach — verified to resolve
correctly in the dev checkout; survives freezing because PyInstaller
bundles an installed package's own metadata automatically.

**Two more real bugs found only by actually running the build, not by
reading the plan**:
- `pip install -e .` started failing outright ("Multiple top-level
  packages discovered in a flat-layout: ['design', 'verdict']") the
  moment `scripts/` joined `design/` and `verdict/` as a third
  top-level folder — setuptools' auto-discovery correctly refused to
  guess. Fixed with an explicit `[tool.setuptools.packages.find]`
  `include = ["verdict*"]` in `pyproject.toml`.
- `flet-cli`'s own dependency declaration doesn't actually pull in
  `pyinstaller` even though `flet pack` requires it at runtime — the
  first real build attempt failed with `No module named 'PyInstaller'`.
  Added `pyinstaller>=6.0` explicitly to the new `packaging` optional-
  dependency group rather than assuming it as a transitive dependency.

Confirmed `build/`/`dist/`/`*.spec` correctly stay untracked
(`.gitignore` updated) after a real build ran. Also folded in two
small cleanups flagged by the prior Project Reviewer checkpoint while
touching related files: tightened the `.gitignore` comment describing
secret storage (it previously described a `%APPDATA%\Verdict\
secrets.json` path that was never actually built — only `.env` exists).

**Unblocks**: `SCHEDULED_SCANS_DESIGN.md` — Windows Task Scheduler
needed a stable, packaged executable path to register against, which
now exists. Scheduled Scans itself is still a separate, not-yet-started
implementation pass (see ROADMAP.md).

**Real bug found only by the user actually running the built exe, not
by anything automatable**: every winget call during a scan (one per
matched app, ~70+ on a real machine) flashed a visible console window
open and closed — the whole scan looked like it was flickering the
entire time it ran. Root cause: `subprocess.run()` in
`winget_cli.py`/`winget_scanner.py` had no `creationflags`, so Windows
still briefly surfaces a console window per child-process launch even
though the parent exe itself is built `--noconsole`. Never visible in
`python -m verdict.app` dev mode, since the dev console already exists
and just absorbs child output — this class of bug is genuinely only
reachable by running the real packaged build, which is exactly why
manual smoke-testing (PACKAGING.md section 5, step 4) exists as its
own explicit step rather than being assumed covered by the test suite.
Fixed both call sites with `creationflags=subprocess.CREATE_NO_WINDOW`
on Windows; also hardened `scripts/build_package.py` itself to clean
stale `build/`/`dist/`/`*.spec` output before invoking `flet pack` —
found via a real second consecutive run that without this, `flet pack`
prompts interactively to confirm deleting the stale folder, which has
no way to be answered from a non-interactive shell and just hangs.

Test suite: 402 → 405 (three new tests: the version-fallback
fail-closed path, plus a `creationflags` regression test at each of
the two real subprocess call sites).

---

## 2026-08-08 — Startup Manager + About panel (UX_SPEC.md 5/6)

Built both remaining ROADMAP.md "Next up" items in one pass, closing
out the front page's placeholder-button list entirely.

**Startup Manager** (`verdict/startup/`) enumerates all three
startup-sequence sources named in UX_SPEC.md 5: Registry Run/RunOnce
(6 hive/key combinations, following `registry_scanner.py`'s existing
dual-view pattern), the Startup folder (per-user + all-users), and
Task Scheduler tasks filtered to boot/logon triggers via `win32com`'s
`Schedule.Service` COM object (no new dependency — `pywin32` was
already required). Confirmed via research this session that the
existing winget-based description library genuinely cannot source
"what is this" text for startup entries (they have no winget id, and
no local-only fallback existed anywhere) — built a small,
hand-researched curated table (`verdict/startup/known_entries.py`,
OneDrive/Steam/Discord/etc. with real editorial text) instead of
guessing; anything not in the table shows an honest "No information
available for this entry yet."

Toggling is a real (not dry-run) write action from the start, per
UX_SPEC.md 5's explicit classification of this as reversible/low-risk
(not needing Phase 3's Act-phase Security gate): `RealStartupActionExecutor`
disables an entry by *renaming* it (`__verdict_disabled`-suffixed
registry value, `.disabled`-suffixed file) rather than deleting
anything, so re-enabling is a clean reverse — Task Scheduler entries
use the task's own first-class `Enabled` property instead. Every
toggle logs to an append-only `startup_action_log.jsonl`, same format
discipline as Phase 3's scaffold. Confirmation is a lightweight
`ft.AlertDialog` (`page.show_dialog`/`pop_dialog` — confirmed via
direct inspection to be the real dialog API on this pinned Flet
version, not the `page.open`/`page.close` pattern newer Flet docs
describe).

**Real, pre-existing bug found and fixed along the way**:
`home_view.py`'s placeholder buttons called `page.open(ft.SnackBar(...))`
— confirmed via direct inspection that `page.open` does not exist as a
method on this pinned Flet version's `Page` class at all. This was
dead code that would have raised `AttributeError` the moment a user
actually clicked "Startup Manager" or "About" before today — never
triggered because both buttons are only exercised by a human clicking
them, and no test file for `home_view.py` existed to catch it. Removed
along with its last two callers now that both buttons are wired to
real features; added `test_home_view.py` (didn't exist before) with a
direct regression test asserting no click handler in this view is an
inline closure that could call an unverified `Page` method.

**Two more real bugs caught by writing tests before shipping, not
after**:
- `verdict/startup/scanner.py`'s Startup-folder scan filtered on
  `child.suffix` before checking for the `.disabled` marker, so a
  disabled entry's real extension (`.lnk`) was masked by the trailing
  `.disabled` suffix and the entry silently vanished from the list
  instead of showing as disabled. Fixed to strip the marker suffix
  before checking the real extension.
- `about_view.py`'s link rows used `ft.Row(..., on_click=...)` —
  confirmed `ft.Row` has no `on_click` in this Flet version (only
  `ft.Container` does, same pattern `home_view.py`'s buttons already
  use). Fixed by wrapping in a `Container`.

Test suite: 373 → 402 (29 new tests across `test_startup_scanner.py`,
`test_known_entries.py`, `test_startup_executor.py`, `test_startup_view.py`,
`test_about_view.py`, `test_home_view.py`). Registry toggle tests run
against a real, self-contained `HKEY_CURRENT_USER\Software\VerdictTestTemp`
key (never a real startup-relevant key) — a genuine read/rename/delete
round trip, not a mocked `winreg`, per this project's standing
preference for real-system tests over mocks wherever safely possible
(mocking here could have hidden the exact class of win32-API-name bug
this project has been burned by more than once).

---

## 2026-08-08 — Settings panel: Theme, Scan Display, Description Length; Scheduled Scans designed (blocked)

A Project Reviewer full-analysis checkpoint (first one run this
project, per the workflow-cheatsheet's recommendation to checkpoint
periodically rather than only right before release) came back clean
across architecture, Security-veto compliance, Trust Model compliance
(including the same-day Steam/SteamGridDB code above), feature-
completeness claims, code quality, and doc consistency — no findings,
360/360 tests passing. Moved on to the next ROADMAP.md item: Settings
panel's remaining sections.

Built three of the four planned Settings sections as small, self-
contained toggles: new `verdict/settings/app_settings.py` (`AppSettings`
dataclass — `theme`, `silent_scan`, `description_length`), same
load/save/fail-closed-to-defaults persistence pattern as
`ProjectScannerConfig`, at `%APPDATA%\Verdict\app_settings.json`.
`verdict/ui/settings_view.py` gained three new section cards; wired
into `report_view.py`'s `main()` alongside the existing folder-list
section.

**Real finding that changed scope mid-build**: Theme was assumed to be
a small toggle but isn't — `verdict/ui/theme.py` is a flat module of
hex constants explicitly locked to one dark-mode mockup
(`design/DESIGN_DIRECTION.md`), with no light palette designed
anywhere. Rather than fake a light mode or block the other three
settings on a real design pass, built the Settings control and
persisted preference now, with Light/Auto explicitly labeled "(coming
soon)" in the UI — selectable and stored, but Verdict still renders
Dark either way, per this project's Trust Model (never present an
unbuilt option as if it works). A real light palette is separate,
not-yet-scoped work.

**Real bug found via live QA (not the mocked test suite)**: this
pinned Flet version's `ft.Dropdown` has no `on_change` — the real
callback param is `on_select`. Same class of API-name mismatch as
`ft.ImageFit`/`ft.FilePicker.on_result` found in earlier sessions.
Both new Dropdown controls (Theme, Description Length) fixed.

**Silent scan** skips the live progress screen and shows the report
directly once a scan completes — the scan itself still runs through
the identical `page.run_task()` + executor-thread path either way
(`ScanProgressView` is still constructed even in silent mode, just
never added to the page — its `on_log`/`on_progress` callbacks are
what keeps `run_scan_async` safe to call at all; calling
`run_full_scan` directly, blocking, on the UI thread would reintroduce
the exact frozen-render bug `progress_view.py`'s module docstring
documents at length from an earlier session).

**Description Length** (Short/Full) is a pure display-time truncation
(`_truncate_description`, ~90 chars) threaded through
`build_report_view` → `_verdict_card` → `_description_row` — never
affects what's fetched or cached, only how much of the already-
resolved text renders on a card.

**Also fixed a real, unrelated doc-drift bug found along the way**:
`UX_SPEC.md`'s front-page button table pointed "Settings" at "Section
4" — but Section 4 is verdict-card content, not Settings; no Settings
section ever actually existed in the spec (the panel that got built
was inferred from ARCHITECTURE.md 3.2, not speccing-then-building like
most of this document). Added a real Section 4.3 documenting what's
actually built, retroactively.

Test suite: 360 → 373, all green.

**Scheduled scans** (the fourth planned section) went through a full
research + Plan Mode design pass instead of being built directly — a
real blocker surfaced during research: `PACKAGING.md` confirms Verdict
isn't packaged yet (only `python -m verdict.app` from a dev checkout),
and Windows Task Scheduler needs a stable executable path to register
against, which a dev checkout isn't. `SCHEDULED_SCANS_DESIGN.md` is a
complete design proposal (Task Scheduler registration via `schtasks`,
a new headless scan mode in `verdict/app.py`, a new scan-results store
closing a real gap — nothing in this codebase currently persists a
completed scan's results anywhere — and toast notification via
`winrt-Windows.UI.Notifications`), confirmed **not** blocked on
Security review (a scheduled scan is read-only, already approved in
concept per `UX_SPEC.md` 7.2) but genuinely blocked on packaging
shipping first. Same "designed, not built" treatment as
`PHASE3_WRITE_PATH_DESIGN.md`. No code for this landed in this pass.

---

## 2026-08-08 — Steam + SteamGridDB icon tier (UX_SPEC.md 4.1 tier 2)

Built the second layered description/icon tier: real icon coverage for
Steam-installed games, which winget's tier 1 largely misses (most Steam
games have no winget package id).

**Design improvement found during research, better than the original
sketch**: rather than fuzzy name-matching a game's registry name against
SteamGridDB's search API, Steam itself writes an authoritative
`appmanifest_<appid>.acf` file into each `steamapps` folder for every
installed game. `verdict/enrichment/steam_local.py` reads this file
directly (entirely local/offline, zero fuzzy matching) to resolve a
100% reliable Steam AppID, confirmed against a real Cyberpunk 2077
install on this machine. `verdict/enrichment/steamgriddb.py` then calls
SteamGridDB's `/icons/steam/{appid}` endpoint (API shape verified by
reading the real `SteamGridDB/node-steamgriddb` wrapper source on
GitHub, since the docs site 403s non-browser fetches) for a curated
icon, wired in as the first-tried tier in `verdict/icons/extractor.py`
— the only network-dependent icon tier; falls through silently to the
existing local tiers on any failure.

**Real finding that changed scope mid-build**: SteamGridDB has no
description field at all — it's an artwork database, not a text
database like winget's manifest repo. This tier only delivers icons,
not descriptions, correcting the original tier-2 framing in
`UX_SPEC.md` 4.1. Steam games' descriptions still fall through to the
honest "unavailable" fallback.

**Real bug found and fixed during live QA (not caught by mocked
tests)**: SteamGridDB's API and CDN sit behind Cloudflare, which
returns a 403 for any request with no `User-Agent` header — `urllib`'s
default request sends none. Both `steamgriddb.py`'s API calls and
`extractor.py`'s icon download now set an explicit `User-Agent`.
Verified end-to-end against the live API: resolved a real 256×256 PNG
icon for Cyberpunk 2077 from a completely clean cache.

Secrets handling: the SteamGridDB API key lives in a gitignored
`.env` file at the repo root (`STEAMGRIDDB_API_KEY=...`), read via a
minimal hand-rolled reader (`verdict/enrichment/env.py`) — no new
dependency, never typed in chat, never committed.

New: `verdict/enrichment/steam_local.py`, `verdict/enrichment/steamgriddb.py`,
`verdict/enrichment/env.py`, plus matching test files. Test suite: 340+ → 360, all green.

---

## 2026-08-08 — Icon resolution overhaul, categorization fixes, online descriptions

### Icon resolution: 3-tier fallback chain, then two real bugs found and fixed
Manual QA surfaced that Cyberpunk 2077 and Epic Games Launcher (both real
installed apps on the test machine) showed generic icons despite the
icon-extraction feature existing. Root-caused both:
- Cyberpunk 2077's registry `InstallLocation` pointed to a folder that no
  longer existed on disk (moved/stale), but the registry's `DisplayIcon`
  field correctly pointed to a real, valid `.ico` Steam had pre-generated
  — the extractor only ever checked `InstallLocation` and only searched
  for `.exe` files, so it never had a chance to find it.
- Epic Games Launcher's `InstallLocation` was a *parent* folder with the
  real binary three directories deep — the extractor only searched the
  top level.

Rebuilt `verdict/icons/extractor.py`'s `get_icon_path()` as a 3-tier
chain: (1) `DisplayIcon` registry value — confirmed via research this is
the field installers populate specifically for icon purposes, more
reliable than `InstallLocation` when present; (2) `install_path` as a
direct `.exe`; (3) `install_path` as a folder, searched up to 4 levels
deep with candidates *ranked* (name-match against the app's display name
first, then non-noise + largest size) rather than committing to one
best-guess file. Confirmed via manual QA that "pick the single largest
non-installer .exe" was itself a trap: Epic's own install tree has a
300MB bundled installer helper that would out-score the real 50MB
launcher under a pure-size heuristic.

**Real hang found and fixed**: `Minecraft Launcher`'s registered
`InstallLocation` was `C:\Program Files (x86)\` itself — a shared root,
not an app-specific folder — which made the recursive search walk a
large fraction of Program Files (measured ~1.9s for that one app) and
return a wrong result (an unrelated app's installer). Fixed with an
explicit shared-root-folder rejection (`_is_shared_root_folder`) plus an
independent hard entry-visit cap (`_MAX_ENTRIES_VISITED`) as a safety
net for any other pathological folder shape. Full cold-cache sweep
across all 233 real installed apps: 0.77–0.83s total, no outliers.

**Real crash bug found and fixed**: `_app_icon` used
`fit=ft.ImageFit.CONTAIN`, but this pinned Flet version has no
`ImageFit` (the real type is `ft.BoxFit`) — every successful icon
resolution during a real scan crashed the background scan-worker thread
mid-render. Because that happened off the main thread, the UI just
hung/went blank with no visible error rather than raising anywhere
visible. Every existing test used `install_path=None` in its fixtures,
so none of them ever actually constructed `ft.Image` and none caught it
— added `test_app_icon_constructs_a_real_ft_image_when_a_path_is_resolved`
plus a real (non-mocked) win32 exercise against `notepad.exe` to close
that coverage gap.

**Second real crash bug found and fixed** (progress screen freezing /
hanging on close): `page.run_thread()` (a plain background thread) does
not pump this pinned Flet version's desktop window render surface —
confirmed via a series of minimal isolated reproductions (down to a
single `ft.Text` counting up in a loop) that no update mechanism
(`control.update()`, `page.update()`, `page.schedule_update()`) fixed
it; the render stayed frozen until an OS-level window event forced a
repaint. This also explained why closing the app mid-scan could hang —
a separate `flet.exe` window process persisted even after the Python
process was killed. Fixed by switching to `page.run_task()` (an async
coroutine on the same event loop that services rendering) with the
actual blocking scan run via `loop.run_in_executor()`, and progress/log
callbacks marshaled back onto the loop via `loop.call_soon_threadsafe()`.

**Third real bug found and fixed** (JDK-style installs picking the
wrong icon): a folder with many similarly-sized real (non-noise) `.exe`
files — a JDK's `bin/` folder has ~30 — picked essentially at random by
file size alone, missing the one whose name actually matched the app
(`javaw.exe` for "Java(TM) SE Development Kit..."). Fixed by ranking
candidates on a name-match signal first (a shared-prefix check against
the normalized app name, not a naive substring check — an initial
substring-only design was itself caught wrong by this module's own test
suite, since "javaw" is genuinely not a substring of "java(tm)se...").
Also fixed `get_icon_path` to try multiple ranked candidates in order
(not just the top-ranked one) since the top-ranked candidate can still
turn out to have no icon resource — confirmed real:
`jaccessinspector.exe` (JDK's top size-ranked tool) has none, while
`javaw.exe` right next to it does.

### Categorization: expanded marker lists, new "System Components" category
Manual QA found 104 of 233 real installed apps landing in
"Uncategorized." Investigated and split into three real populations:
well-known consumer apps/games the hand-curated marker list had simply
never seen (Discord, GIMP, PowerShell, Diablo II/III/IV, Roblox,
Minecraft Launcher, Godot, Ollama, etc.); a large cluster (~35+ entries)
of vendor hardware/driver background plumbing (NVIDIA alone contributed
~18: containers, telemetry, ShadowPlay, PhysX) that was being force-fit
into "Utilities"; and a genuinely ambiguous residual (Robotic Mower
Upgrade, scanner drivers) correctly left unclassified.

Expanded `verdict/categorization/categorizer.py`'s marker lists using
the exact real `DisplayName`/`Publisher` strings from the scan (not
synthetic guesses), and added a new `SoftwareCategory` value, "System
Components", for vendor/hardware background plumbing — a real category
distinct from user-facing "Utilities," checked before it in
`guess_category`'s precedence order. Ambiguous publishers (ASUS,
Corsair — both also plausibly ship real user-facing apps) require an
additional service-oriented name word stacked with the publisher match,
not a blanket publisher rule. Result on the real test machine: 104 → 31
Uncategorized, with the remaining 31 deliberately left unclassified per
the Trust Model (a wrong guess is worse than an honest "don't know") —
locked in with `TestGenuinelyAmbiguousEntriesStayUncategorized`.

**Real regression caught and fixed while touching this area**:
`CategoryOverrideStore`'s `_VALID_CATEGORIES` set had fallen out of sync
with `SoftwareCategory` when "System Components" was added — a user
manually overriding an app to that category would silently lose the
override on the very next load (saved to disk fine, rejected as
"invalid" on reload). Fixed and added
`test_system_components_override_round_trips` as a regression guard
against the same class of drift next time `SoftwareCategory` gains a
value.

### Online descriptions: winget metadata tier (Part A of a 3-tier design)
UX_SPEC.md 4.1 originally specced a small hand-curated, offline-only
description library and explicitly rejected live lookups. Reversed this
decision after the user confirmed Verdict doesn't need to stay offline
(it already depends on network access for `winget` version checks) — a
hand-curated list can never generalize to the unpredictable variety of
software across different users' machines (confirmed: 104/233 apps on
one real machine alone were never-seen entries).

Designed a layered online-lookup system: (1) winget package manifest
metadata — real, vendor-authored `Description:` text from the same
hash-pinned winget manifest repo already trusted for version data, at
no extra network cost beyond the version-check call already made; (2)
Steam + SteamGridDB for the Games category specifically — designed, not
yet built, needs a free SteamGridDB account/API key from the user; (3)
an LLM fallback for the long tail — designed, then **explicitly
rejected**, not deferred: every Verdict user (not just the maintainer)
would need their own paid Anthropic API key for the feature to work on
their machine, an unacceptable distribution burden for a free tool, to
close only the smallest remaining coverage gap. See `BACKLOG.md` for
the full reasoning.

Built tier 1 only, this pass: `verdict/enrichment/winget_metadata.py`
(`fetch_winget_metadata`, reusing the exact `winget show` subprocess
pattern already proven for version checks — extracted the shared
primitive into `verdict/sources/winget_cli.py` so both callers use one
implementation, not a duplicate or a cross-module private import),
`verdict/enrichment/cache.py` (disk-persisted, `%APPDATA%\Verdict\
enrichment_cache.json`, keyed the same way as the existing category
overrides — every lookup, including a confirmed "nothing found," is
cached forever so no app is ever looked up twice), and
`verdict/descriptions/library.py` (`get_description`, the single entry
point that owns the cache-check-then-fetch-then-cache sequence).
`Verdict` gained a `description: DescriptionResult` field, attached in
a new `pipeline.py` stage *after* `evaluate_all()` (never inside
`verdict_logic.py` itself, which must stay pure per its own
no-I/O contract) — `report_view.py`'s cards now show a real one-line
description with a small "via winget" source tag, or an honest "No
description available for this app yet" line, never a blank gap or an
unlabeled AI-sourced claim. Verified via research against real `winget
show` output (10 real packages) before finalizing the design: winget's
`Tags:` field exists but was empty in every sample checked, so no
tag-to-category mapping was built on top of it (would have been
untested-in-practice dead code). Real-world timing check: ~21s added to
a first (uncached) full scan on the test machine (71/233 apps have a
resolvable winget ID); every scan after the first is instant, since
results are cached forever.

`python -m pytest tests/` — 340/340 passing at the end of this session
(up from 205 at the end of the initial autonomous run).

---

## 2026-08-07 — Settings panel, app-icon extraction (first pass)

Picked up two items UX_SPEC.md had specced but left unbuilt: the
Settings panel (folder-list configuration, previously a hand-edited
JSON file with no UI) and app-icon extraction (UX_SPEC.md 4.0, cards
showed no icon at all).

Built `verdict/icons/extractor.py`'s first version: `get_icon_path`
using `pywin32`'s `ExtractIconEx` against `InstalledApp.install_path`,
rendered to PNG via Pillow (new dependency), cached to
`%APPDATA%\Verdict\icon_cache\`. `install_path` (previously dropped by
the Comparison Engine) threaded through `ComparisonRecord` for the
first time so the UI layer could reach it. Built
`verdict/ui/settings_view.py` as an extensible section-card shell
(matches the "This Computer" panel's styling) with one section — Scan
Folders — wired to `home_view.py`'s previously-unimplemented Settings
button.

**Real bug found and fixed while building this**:
`ProjectScannerConfig.to_json_file` didn't create its parent directory
— the very first Settings save on a fresh machine (no
`%APPDATA%\Verdict\` yet) would have crashed. Fixed with
`path.parent.mkdir(parents=True, exist_ok=True)`.

Also confirmed this pinned Flet version's `FilePicker` has no
`on_result` callback — `get_directory_path()` blocks and returns the
chosen path directly (or `None` on cancel), not the callback-based API
shown in general Flet documentation.

Wrote `README.md` as the project's first human-facing landing page
(previously only `CLAUDE.md`, an AI-instructions file, existed) ahead
of the actual public-repo decision, specifically so it would stay
current as a living doc.

`python -m pytest tests/` — 267/267 passing at the end of this session.
Manual QA immediately after this session surfaced the icon-extraction
and progress-screen bugs documented under 2026-08-08 above — the fixes
for those are the bulk of that session's work.

---

## 2026-07-31 to 2026-08-01 — Phase 1.5: UI/UX rebuild

The Phase 1-4 autonomous run (see below) produced real, working
software, but the first working build shipped as one undifferentiated
flat list — no categorization, no front page, no visual design pass.
Following direct user review of that build, scoped and built a full
UI/UX rebuild pass per a new `UX_SPEC.md`:

- **Software categorizer** (`verdict/categorization/categorizer.py`) —
  heuristic-first classification (install path + publisher/name
  markers) into Games/Development Tools/Utilities/Productivity, with a
  persisted manual-override store that always wins over the heuristic.
  An app the heuristic can't confidently place lands in
  "Uncategorized," never a low-confidence guess.
- **Visual design direction locked**: blue-on-near-black palette and
  layout sampled directly from a reference mockup (`Verdict_Main.png`),
  not eyeballed — a second candidate mockup's muted-teal palette was
  explicitly compared and rejected for one coherent visual direction.
- **App-icon extraction specced** (UX_SPEC.md 4.0) — not yet built this
  pass, built two sessions later (see 2026-08-07 above).
- **Driver hardware-class categorizer** — the Phase 2 analog of the
  software categorizer, sorting drivers into Display/Network/Audio/
  Chipset/Storage/Input/Other.
- **Front-page shell** (`verdict/ui/home_view.py`) — logo, "This
  Computer" TL:DR panel, and the 5-button layout (Scan Software/Scan
  Drivers/Settings/Startup Manager/About). Went through several rounds
  of direct user feedback via annotated screenshots to get pixel
  alignment right — logo placement, panel width matching the two scan
  buttons' combined width, and a real alignment bug where `ft.Row`'s
  default `spacing=10` was silently adding unaccounted width on top of
  an explicit spacer container.
- **Category grouping wired into both report views** — collapsed-by-
  default `ExpansionTile` sections (per user feedback that an
  always-expanded flat list was too much to scroll through at once),
  2-column card layout (per user feedback that full-width single-column
  cards wasted space).
- **Live scan progress** (`verdict/ui/progress_view.py`) — terminal-
  style log + a green progress bar, replacing the earlier "click Scan
  and wait with no feedback" flow, per direct user request. **Real bug
  found and fixed**: calling `page.update()` on every single progress
  callback (500+ over an 18s scan) made the bar appear to jump straight
  from 0% to ~98% instead of filling gradually, even though the
  underlying progress data was genuinely smooth — fixed with a 0.1s
  render throttle plus a forced final render on completion, so no data
  was lost, only how often the screen repainted. (This throttling
  mechanism was itself replaced two sessions later when the deeper
  `page.run_thread()` rendering issue was found — see 2026-08-08 above.)

`python -m pytest tests/` — 205/205 passing at the end of this pass
(unchanged test count from the end of Phase 4, since this was a UI-only
pass with no new backend logic beyond the categorizers).

---

## 2026-07-31 — Autonomous run: Phases 1–4

A full autonomous build run covering the initial roadmap end to end, with
one standing hard exception carried through the whole run: designs and
scaffolds Phase 3/4 (Act/write-path) but never executes real installs,
driver writes, or firmware changes against the live machine.

### Phase 1 — Software-only MVP
Built, in order: the **Version Source Adapter**
(`verdict/sources/winget_source.py`, shells out to `winget show --id
<id> --exact`, fails closed on every error path including a synthetic
`ARP\...` registry-only id); the **Project Scanner**
(`verdict/project_scanner/`, the single choke point enforcing the
Security-mandated explicit-folder-list constraint — no "scan my whole
drive" entry point exists anywhere in the codebase; parsers for
`requirements.txt`, `pyproject.toml` PEP 621, `package.json`, `.csproj`,
`Gemfile`, `Pipfile`); the **Comparison Engine**
(`verdict/comparison/engine.py`, pure logic, no I/O); and **Verdict
Logic** (`verdict/verdict_logic.py`, rules-based four-way mapping with a
mandatory non-empty reason string on every single code path — no
fallback/default reason exists anywhere).

**Real bug found and fixed**: the full pipeline crashed with
`UnicodeDecodeError` against this machine's actual 230+ installed apps
— `subprocess.run(text=True)` decodes using the Windows console's
default codepage (cp1252), and winget's package metadata isn't always
cp1252-representable. Fixed in both `winget_source.py` and
`winget_scanner.py` by forcing `encoding="utf-8", errors="replace"`.

Built `verdict/pipeline.py` (`run_full_scan`) and the first
`verdict/ui/report_view.py` (flat read-only card list, no
categorization yet — that came in the Phase 1.5 rebuild above). Locked
in a permanent regression guard: a test that walks the rendered Control
tree for any button widget and fails if one is ever found, so a future
edit can't silently add an update-triggering control without the test
flagging it for deliberate Phase 3 review.

Validated end-to-end against this machine's real 233 installed apps:
207 Dismissed, 17 Safe to Update, 9 Proceed with Caution (no Hold, since
no project folders were configured yet in this run).

### Phase 2 — Drivers
Built the **driver scanner** (`verdict/drivers/driver_scanner.py`,
queries WMI's `Win32_PnPSignedDriver` via `win32com.client`).

**Real noise problem found and fixed**: the raw WMI query returned 270
rows after basic filtering, the vast majority synthetic/virtual entries
no user would call "a driver" (Generic software device, Volume Shadow
Copy internals, RDP redirector buses, print queue placeholders). Fixed
with an explicit, fail-open `_EXCLUDED_DEVICE_CLASSES` filter — an
unrecognized class is included by default, only confirmed-synthetic
classes are excluded. Real hardware after the fix: 152 drivers,
correctly including the real NVIDIA GeForce RTX 3060 GPU driver that
would otherwise have been buried.

Wrote `DRIVER_SOURCING.md`: the design rationale for choosing
vendor-native driver-version sources (NVIDIA App, AMD/Intel driver
tools) over third-party driver-catalog aggregation — the latter has a
real history as a bundled-adware vector, and per TEAM.md's Decision
Rights a new external-network-access design needs Security review at
design time, not a unilateral mid-run call. Shipped only
`NoOpDriverVersionSource` (every lookup honestly `available=False`) —
still true as of this changelog; a real per-vendor adapter remains
future work, see `ROADMAP.md`.

Extended the Comparison Engine and Verdict Logic for the driver domain
(`compare_drivers`, `evaluate_driver`) as genuinely separate
functions/types from the software path, not a unified shape — drivers
have no Project Scanner pin concept, and forcing both domains through
one shape would mean either always-None optional fields or "is this a
driver or an app" branching inside logic that's supposed to be pure
mapping.

**Real precedence bug found and fixed**: `evaluate()`'s original rule
order checked pin status *before* version-source availability, so a
pinned app with no confirmed version data would report "Hold: pinned to
X" — a false claim of certainty about a comparison that was never
actually made. Reordered so "no version source available" wins over
every other signal. Added a named regression test.

Validated end-to-end against this machine's real 152 drivers.

### Phase 3 — Act (design/scaffold only, per this run's standing exception)
Wrote `PHASE3_WRITE_PATH_DESIGN.md` — the write-path proposal TEAM.md/
CLAUDE.md require before any real install/update code can be built,
addressed to the user acting as Security. Recommends software-only for
a first release (driver/firmware write-paths reviewed as a fully
separate, later proposal). Built `verdict/act/`:
`DryRunActionExecutor`, the only `ActionExecutor` in the codebase —
never calls `subprocess.run`/`Popen`/`os.system`, logs what it *would*
have run to a real append-only audit file, returns results explicitly
marked `is_simulated=True`. The single most load-bearing test of this
phase, `test_dry_run_never_calls_subprocess`, patches all three
process-spawning primitives and asserts none are ever called.
`RealActionExecutor` does not exist anywhere in this codebase — still
true as of this changelog.

### Phase 4 — Polish / Release readiness
Three planning documents, no code: `PACKAGING.md` (portable one-folder
PyInstaller build recommended over an installer, since Verdict doesn't
need to register itself as an installed program to do read-only
reporting), `PUBLIC_REPO_READINESS.md` (a checklist, not a
recommendation — that decision stays the user's), `FIRST_TIME_USER_GUIDE.md`
(written for an actual end user, not an AI assistant working on the
codebase).

**All four phases complete for this run's scope** by end of session:
`python -m pytest tests/` — 205/205 passing.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (public)*
*See also: [ROADMAP.md](./ROADMAP.md), [BACKLOG.md](./BACKLOG.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
