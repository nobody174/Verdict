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

Status: plan only — no packaging has been built or tested yet. This is
a proposal for how Verdict would go from "runs via `python -m
verdict.app` in a dev environment" to "something a non-technical user
can download and run," not a claim that this exists today.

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

## 5. What a build script would need to do (not yet written)

1. `pip install -e .` the project into a clean venv (verifies
   `pyproject.toml`'s declared dependencies are actually sufficient — a
   real gap-check, not just documentation).
2. Run the full test suite (`python -m pytest tests/`) as a build gate —
   a packaging step should never ship a build that doesn't pass the
   existing 205+ tests.
3. `pyinstaller` with an explicit `--add-data` / hook config for Flet's
   asset bundling (Flet apps need their web-renderer assets bundled;
   Flet's own `flet build windows` command may be the more direct path
   than raw PyInstaller — worth evaluating both when this is actually
   built, not assumed here).
4. Smoke-test the built .exe launches and renders a report on a clean
   Windows VM/machine without the dev Python environment present — this
   is the step most likely to reveal a missing dependency that worked
   by accident in the dev environment.

None of this is implemented in this pass — Phase 4's roadmap item is a
plan, and per CLAUDE.md's workflow this is exactly the kind of
"documents only" deliverable appropriate for a design/planning item
rather than an executable build pipeline.

## 6. Versioning

`pyproject.toml` already declares `version = "0.1.0"`. Recommendation:
bump to `0.1.0` -> first packaged build gets tagged `v0.1.0-alpha` (or
similar pre-1.0 marker) rather than `1.0.0`, reflecting that Phase 3's
real Act step doesn't exist yet — a `1.0.0` label on a read-only-only
build could misleadingly imply more completeness than the product
actually has yet, which is not a message this project's whole premise
(trustworthy, non-oversold reporting) wants to send about itself.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*
*See also: [ARCHITECTURE.md](./ARCHITECTURE.md), [PROGRESS.md](./PROGRESS.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
