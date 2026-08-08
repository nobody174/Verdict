<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Packaging Plan (Phase 4)

Owned by: Technical Lead / Architect, with Backend/Implementation
Engineer for the actual build scripting.

Status: **built and verified 2026-08-08** — a real packaged build
exists (`dist/Verdict/Verdict.exe`, ~121MB one-folder build), produced
by `scripts/build_package.py`. The sections below are kept largely
as-originally-written (the plan's own reasoning held up), with real
outcomes noted where the actual build diverged from or confirmed the
original plan.

**The packaged exe is a snapshot, not live code — it does not
auto-rebuild.** Confirmed as a real gap 2026-08-09: a user ran the
existing `dist/Verdict/Verdict.exe` after a source change had shipped
(the Light/Auto theme feature) and saw the OLD behavior, because the
exe was built before that change and `git pull`/a source edit alone
never touches `dist/`. Re-run `python scripts/build_package.py`
whenever the packaged exe needs to reflect the current source —
there is no CI step or git hook that does this automatically, and none
is planned; this is a manual, maintainer-run step by design (see
`scripts/build_package.py`'s own docstring).

**Real decision made when this was actually built**: Section 3 below
originally framed "PyInstaller vs. Flet's own `flet build`" as an open
evaluation. The real answer: Flet ships `flet pack` (via a separate
`flet-cli` package) which wraps PyInstaller directly and is
Flet-aware — it already knows how to bundle Flet's own Flutter/web-
renderer assets, which a hand-written PyInstaller `.spec` would have
had to replicate manually with no prior art in this codebase. Used
`flet pack --onedir`, not a raw `.spec` file. See Section 3 below for
the reasoning that still applies (`--onedir` over `--onefile`,
PyInstaller's pywin32 hook maturity) and Section 5 for what the real
build script actually does.

**Two real bugs found and fixed during this first build, not
anticipated by the original plan**:
1. `verdict/ui/about_view.py`'s version display read `pyproject.toml`
   directly off disk relative to its own file location — this would
   have silently broken (shown "unknown") in the packaged build, since
   `pyproject.toml` doesn't ship next to the frozen exe. Fixed to use
   `importlib.metadata.version("verdict")` instead — verified this
   resolves correctly both in the dev checkout and would survive
   freezing (package metadata is bundled automatically by PyInstaller
   for an installed package).
2. `pip install -e .` started failing with "Multiple top-level
   packages discovered in a flat-layout: ['design', 'verdict']" the
   moment `scripts/` was added alongside `design/` and `verdict/` as a
   third top-level folder — setuptools' auto-discovery correctly
   refused to guess. Fixed with an explicit
   `[tool.setuptools.packages.find]` `include = ["verdict*"]` in
   `pyproject.toml`, rather than relying on flat-layout auto-discovery
   going forward.

Also found: `flet-cli`'s own dependency declaration does not actually
pull in `pyinstaller` as a real transitive dependency even though
`flet pack` requires it at runtime — `pyinstaller>=6.0` is listed
explicitly alongside `flet-cli` in `pyproject.toml`'s `packaging`
optional-dependency group, not assumed.

---

## 1. Constraints that shape the plan

- **Windows-only, desktop, local.** Per ARCHITECTURE.md, Verdict has no
  server component and no reason to ever need one for Phases 1-3. This
  simplifies packaging enormously compared to a web app — no hosting, no
  backend deploy, just "one executable a user double-clicks."
- **Depends on `winget` and WMI being present.** Both ship with modern
  Windows (winget via App Installer, WMI since forever) — Verdict should
  not bundle or install either; it should detect their absence
  gracefully (which the scanners already do — `scan_winget()` and
  `scan_drivers()` both fail closed to an empty list rather than
  crashing, per the Trust Model) and say so in the UI rather than fail
  silently or crash at startup.
- **Depends on `pywin32`.** A compiled dependency with native DLLs
  (`win32com`, etc.) — this affects which packaging tool is viable (see
  Section 3).
- **No installer-driven system changes in Phase 1-3's scope.** The
  packaged app itself doesn't need admin/elevated install rights for
  anything Verdict currently does (all reads); this may change if/when
  Phase 3's real write-path ships and needs elevation for certain
  installs — that's a packaging *implication* of the Phase 3 design, not
  solved here.

## 2. Distribution shape: portable-first, installer later

**Recommendation: ship a portable, single-folder (or single-.exe)
build first.** Not an MSI/installer.

Reasoning:
- Verdict reads system state; it doesn't need to register itself as an
  installed program, create Start Menu entries, or claim a file
  association to do its job. An installer adds real complexity (uninstall
  path, upgrade-in-place logic, registry entries of its own — mildly
  ironic for an app whose entire purpose is auditing what's in the
  registry) for no functional benefit at this stage.
- A portable build is also simply less work to get right for a private,
  not-yet-public repo at this stage of the project (per CLAUDE.md: repo
  visibility is not this run's decision to make).
- An installer becomes worth it specifically when/if Phase 3's real
  write-path ships and Verdict needs to run with consistent elevated
  permissions across sessions, or when public distribution makes
  "how do I even get this file safely" a real trust question worth an
  installer's code-signing story addressing. Revisit then, not now.

## 3. Build tooling: PyInstaller

**Recommendation: PyInstaller**, one-folder mode (`--onedir`) rather
than one-file mode (`--onefile`) initially.

Reasoning:
- `pywin32`'s native COM/WMI bindings are exactly the kind of dependency
  PyInstaller has mature, well-tested hooks for (this is a common,
  solved case in the PyInstaller ecosystem — `win32com`, `pythoncom`,
  etc. all have existing hook support). Newer/lighter alternatives
  (Nuitka, briefcase) have less mileage specifically with pywin32's COM
  registration quirks, which is a real risk for exactly the dependency
  this project can least afford to have silently break.
- Flet's own documentation and community usage lean on PyInstaller (and
  Flet's own `flet build` command, which itself wraps a similar
  packaging approach) as the standard path — less friction fighting the
  UI framework's packaging expectations.
- `--onedir` over `--onefile`: a one-file build unpacks to a temp
  directory on every launch, which is slower to start and has historically
  been more likely to trip antivirus heuristics (a self-extracting single
  exe is a classic malware-adjacent pattern AV heuristics key on) — a
  real risk for a young, unsigned app from a small publisher trying to
  build trust, which is Verdict's entire premise. A one-folder build
  starts faster and is less likely to be flagged.

## 4. Code signing — flagged, not solved

An unsigned .exe will trigger Windows SmartScreen "unknown publisher"
warnings on first run. This is a real adoption friction point but not
something this plan can solve unilaterally — code signing certificates
cost money and require identity verification, which is a Product/
business decision (cost, whether "nobody174" as a publisher identity is
what should appear in the signing cert) for the user to make, not an
autonomous engineering call. **Flagged as a known gap, not solved here.**

## 5. The build script — `scripts/build_package.py` (built 2026-08-08)

Real, runnable implementation of the original 4-step plan:

1. Verifies `verdict.app` is importable (fast check — assumes
   `pip install -e .` has already been run as part of normal dev
   setup, rather than re-running it every build for speed).
2. Runs the full test suite (`python -m pytest tests/`) as a hard
   gate — the script exits non-zero and refuses to build if any test
   fails. Real, not just documented: confirmed by reading the script's
   control flow (each step returns `bool`, `main()` short-circuits on
   the first failure).
3. Deletes any stale `build/`/`dist/`/`Verdict.spec` from a prior run
   before invoking `flet pack` — found necessary via a real second
   consecutive build attempt: `flet pack` otherwise prompts
   interactively to confirm deleting the stale `build/` folder, which
   hangs forever from a non-interactive shell. Then invokes
   `flet pack verdict/app.py --onedir --name Verdict` with explicit
   `--hidden-import` flags for every win32 submodule imported lazily
   inside function bodies (`win32com.client`, `win32api`, `win32con`,
   `win32gui`, `win32ui` — confirmed via research these are never
   imported at module top-level, which is exactly the case
   PyInstaller's static analysis can miss). Pillow needs no manual
   hidden-import — it ships its own PyInstaller hook, confirmed by the
   real build log (`Processing standard module hook 'hook-PIL.py'`).
4. Prints manual smoke-test instructions (launching the real exe and
   checking the home screen, a real scan, and the About panel's
   version string specifically — the one thing unit tests can't verify
   survived freezing) — this step is **not** automated, per the
   original plan's own framing; a human still needs to actually launch
   the built exe once per real build.

**Real output from the first build**: `dist/Verdict/Verdict.exe`,
~121MB one-folder build (`dist/Verdict/` total). Confirmed
`build/`/`dist/`/`*.spec` do not appear in `git status` after a real
build (added to `.gitignore` as part of this same pass).

**Real bug found only by the user actually running the built exe**:
every winget call during a scan flashed a visible console window
open/closed (Windows still briefly surfaces a console per
child-process launch even under a `--noconsole` parent unless
`creationflags=CREATE_NO_WINDOW` is set) — never visible in dev mode,
only in the real packaged build. Fixed in
`verdict/sources/winget_cli.py` and `verdict/scanner/winget_scanner.py`.
This is exactly the class of bug Section 5 step 4's manual smoke test
exists to catch — confirms that step is load-bearing, not a formality.

**Downstream dependency, added 2026-08-08, now resolved**:
`SCHEDULED_SCANS_DESIGN.md` (Windows Task Scheduler integration) was
blocked on this section producing a real packaged `.exe` — it now
exists. Scheduled Scans itself is still a separate, not-yet-started
implementation task (see ROADMAP.md), but the packaging blocker
specifically no longer applies.

## 6. Versioning

`pyproject.toml` already declares `version = "0.1.0"`. Recommendation:
bump to `0.1.0` -> first packaged build gets tagged `v0.1.0-alpha` (or
similar pre-1.0 marker) rather than `1.0.0`, reflecting that Phase 3's
real Act step doesn't exist yet — a `1.0.0` label on a read-only-only
build could misleadingly imply more completeness than the product
actually has yet, which is not a message this project's whole premise
(trustworthy, non-oversold reporting) wants to send about itself.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (public)*
*See also: [ARCHITECTURE.md](./ARCHITECTURE.md), [CHANGELOG.md](./CHANGELOG.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
