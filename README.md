<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict

*"Know before you update."*

Verdict is a local Windows desktop app that scans the software (and
drivers) installed on your PC and tells you — in plain English — whether
updating looks safe, whether you should be careful, whether something is
intentionally held back (e.g. a coding project depends on the exact
version you have), or whether there's nothing to say at all.

**Verdict never acts without your explicit, per-item confirmation.** Every
scan is 100% read-only. For software updates specifically, Verdict can
now run a real `winget upgrade` — but only after a Security-design review
(see [PHASE3_WRITE_PATH_DESIGN.md](./PHASE3_WRITE_PATH_DESIGN.md)), only
one app at a time, only after you review the exact command and click
Confirm. There is no bulk "Update All" button and there never will be —
driver and firmware updates remain gated behind a separate, not-yet-approved
review.

---

## Status

This project is under active development. Phase 1 (software) and Phase 2
(drivers) are real, working, tested software with a designed UI. Phase 3's
software write-path is Security-approved and built — a "Review update"
button runs a real, per-item `winget upgrade` after explicit confirmation
(see [PHASE3_WRITE_PATH_DESIGN.md](./PHASE3_WRITE_PATH_DESIGN.md) Section 9
for the sign-off record). Driver and firmware write-paths remain
unapproved and unimplemented, gated behind their own separate Security
review. Packaging is real too — a portable build is produced by
`scripts/build_package.py` (see [PACKAGING.md](./PACKAGING.md)). See
[ARCHITECTURE.md](./ARCHITECTURE.md) section 5 for the full rollout plan
and [CHANGELOG.md](./CHANGELOG.md) for the detailed build history.

## Why Verdict

Most "update checkers" either nag you with no context or silently assume
updating is always safe. Verdict is built around one rule: **every
verdict comes with a reason you can read and verify**, never just a
badge you're expected to trust. If a version can't be verified, Verdict
says so explicitly instead of guessing.

## Features

- **Software scan** — enumerates installed apps (registry + `winget`
  cross-reference), compares installed vs. latest version, flags
  anything pinned by a project you've configured.
- **Driver scan** — enumerates installed drivers via WMI, with the same
  reasoning approach (vendor-native version sourcing is a documented,
  not-yet-built next step — see [DRIVER_SOURCING.md](./DRIVER_SOURCING.md)).
- **Four honest verdicts** — Safe to Update, Proceed with Caution, Hold,
  Dismissed — each with a plain-English reason and supporting evidence
  (installed/latest version, which project file is pinning a version,
  etc.).
- **Category grouping** — results organized into collapsible sections
  (Games, Development Tools, Utilities, Productivity, and so on) instead
  of one long flat list.
- **Real app icons** — each software card shows the app's own icon,
  extracted directly from its installed program files, cached locally.
- **Project-aware** — tell Verdict which project folders to watch (via
  Settings), and it will flag dependencies pinned by
  `requirements.txt`/`pyproject.toml`/`package.json`/etc., so it won't
  suggest updating something that would break your build.
- **Live scan progress** — a real progress bar and log while scanning,
  not a frozen window.
- **Real software updates, on your explicit confirmation only** — for
  apps Verdict says are safe (or worth caution) to update, a "Review
  update" button shows the exact `winget upgrade` command before it
  runs, and only runs after you click Confirm. No bulk actions, no
  silent auto-update. Verdict re-verifies just that one app afterward
  rather than re-scanning everything.
- **Startup Manager** — lists what runs at login (Registry Run/RunOnce,
  Startup folder, Task Scheduler), with plain-English notes on common
  entries and a reversible per-item enable/disable toggle.

## Screenshots

*(coming soon)*

## Getting started

**Requirements:** Windows, Python 3.12+. `winget` (ships with modern
Windows via the "App Installer") is recommended but not required — if
it's missing, Verdict still runs and says so honestly rather than
guessing at version data.

```
git clone https://github.com/nobody174/Verdict.git
cd Verdict
pip install -e .
python -m verdict.app
```

This opens Verdict's home screen. Click **Scan Software** or **Scan
Drivers** to run a scan — nothing runs automatically on launch. Nothing
requires administrator rights.

For a full walkthrough of the report, the four verdict labels, and how
to configure project folders, see the
**[First-Time User Guide](./FIRST_TIME_USER_GUIDE.md)**.

## Running the tests

```
python -m pytest tests/
```

508+ tests, fully local (no network calls; a small number of tests
exercise real local registry/filesystem reads on purpose — never a
real system write). Runs in a few seconds.

## Project documents

This repo documents its own design reasoning in detail — useful if
you're curious how or why something works the way it does:

| Document | What it covers |
|---|---|
| [ARCHITECTURE.md](./ARCHITECTURE.md) | Tech stack, data flow, trust model, rollout phases |
| [TEAM.md](./TEAM.md) | How this project is run — roles, decision rights, the security-veto policy |
| [UX_SPEC.md](./UX_SPEC.md) | UI/UX design decisions, including features explicitly rejected or deferred |
| [FIRST_TIME_USER_GUIDE.md](./FIRST_TIME_USER_GUIDE.md) | The user-facing guide to running and reading Verdict |
| [DRIVER_SOURCING.md](./DRIVER_SOURCING.md) | Design rationale for driver version sourcing |
| [PHASE3_WRITE_PATH_DESIGN.md](./PHASE3_WRITE_PATH_DESIGN.md) | The Act-phase write-path design, including the real Security sign-off record |
| [PACKAGING.md](./PACKAGING.md) | How Verdict is built into a standalone app |
| [SCHEDULED_SCANS_DESIGN.md](./SCHEDULED_SCANS_DESIGN.md) | Design for background/scheduled scans (blocked, not yet built) |
| [PUBLIC_REPO_READINESS.md](./PUBLIC_REPO_READINESS.md) | The pre-public-release checklist and its current status |
| [CHANGELOG.md](./CHANGELOG.md) | Detailed build history — what shipped, real bugs found, in the order it happened |
| [ROADMAP.md](./ROADMAP.md) | What's planned/designed but not yet built, and what's explicitly rejected |
| [BACKLOG.md](./BACKLOG.md) | Parked ideas and known gaps, with the reasoning for why they're parked |

## Trust model, in short

- An unverifiable version is shown as explicitly unverifiable — never
  presented with the same confidence as a real result.
- Verdict never scans a project folder you haven't explicitly told it
  about.
- No verdict ships without a plain-English reason string.
- There is no "Update All" button, and there won't be one — every update
  decision is meant to stay yours.
- A software update always shows the exact command before it runs, and
  never runs without your explicit confirmation — a failed update is
  shown as failed, with the real error, never disguised as success.

See [ARCHITECTURE.md](./ARCHITECTURE.md) section 4 for the full trust
model.

## License

All rights reserved © 2026 nobody174. See [LICENSE](./LICENSE).

## Links

- Patreon: https://www.patreon.com/c/Nobody174

---

*Built with assistance from __Claude Code__ by Anthropic.*
