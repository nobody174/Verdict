<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — First-Time User Guide

*"Know before you update."*

This is the guide a real first-time user would read — written for a
person, not for an AI assistant working on the codebase (that's
CLAUDE.md's job). If a public README ever gets written, this document's
"Getting Started" and "Understanding your report" sections are meant to
be a ready source to draw from.

---

## What Verdict is (and isn't)

Verdict looks at the software installed on your Windows PC, checks
whether newer versions exist, and tells you — in plain English — whether
updating looks safe, whether you should be careful, whether something
you have is intentionally held back (e.g. a coding project depends on
the exact version you have), or whether there's nothing to say at all.

**Verdict never updates anything without asking you first.** Scanning is
always 100% read-only. For software specifically, a "Review update"
button can run a real `winget upgrade` — but only for one app at a time,
only after you review the exact command it's about to run, and only
after you explicitly click Confirm. There is no bulk "Update All" and
there never will be. Driver and firmware updates aren't offered at all
yet — that write-path is still unapproved. Every verdict you see is
advice first; nothing happens on your system without your explicit,
per-item say-so.

## Before you run it

- **Windows only.** Verdict reads Windows-specific data (the registry,
  WMI, and the `winget` command) — it has no meaning on other operating
  systems.
- **`winget` should be installed.** Most modern Windows PCs already have
  it (it comes with the "App Installer" from the Microsoft Store). If
  it's missing, Verdict still runs — it just won't be able to tell you
  the latest version of anything, and will say so honestly rather than
  guessing.
- **No special permissions needed to run a scan.** Reading installed-app
  and driver information doesn't require administrator rights.

## Running Verdict

From a checkout of the project with Python 3.12+ installed:

```
pip install -e .
python -m verdict.app
```

This opens Verdict's home screen — it does **not** scan automatically.
Click **Scan Software** or **Scan Drivers** to run a scan; you'll see a
live progress bar and log while it works. The first scan can take a
little while — it's checking every installed app's latest version one at
a time (see "Why is scanning slow?" below).

## Understanding your report

Your report has two sections: **Software** and **Drivers**.

Each item you see is a card with:

- **An icon** — for software, Verdict shows the app's own real icon,
  pulled straight from its installed program files. If it can't find one
  (a broken/orphaned install, for example), you'll see a plain generic
  icon instead — never a blank space.
- **The name** of the app or driver.
- **A colored label** — one of four:
  - **Safe to Update** (green) — a newer version exists, nothing is
    holding it back, and the version jump looks small enough that
    Verdict has no particular reason for concern.
  - **Proceed with Caution** (amber) — a newer version exists, but it's
    a bigger jump (a major version), or Verdict couldn't tell how big
    the change is, or (for drivers) the driver's signing status is a
    concern. Worth reading the vendor's release notes before updating.
  - **Hold** (blue-grey) — something on your system depends on the
    version you currently have. Verdict found a project folder (that
    you configured it to look at) with a file that pins this exact
    version. Updating could break that project.
  - **Dismissed** (grey) — nothing to do. Either you're already on the
    latest known version, or Verdict genuinely couldn't check (the app
    isn't tracked by `winget`, or the lookup failed) — these two cases
    look the same color deliberately, because in both cases there's no
    action for you to take, but the reason text always tells you which
    one it actually is.
- **A plain-English reason.** Every single card has one — this is not
  optional or sometimes-present. If a card doesn't make sense to you,
  that's a bug worth reporting, not a case where you're supposed to
  just trust the color.
- **Evidence** underneath the reason — the actual installed and latest
  version numbers, and (for Hold verdicts) exactly which project file is
  pinning the version, so you can go check it yourself.

## Why "Dismissed" isn't a bad sign

A lot of apps will show up as Dismissed with "no version source
available." This isn't Verdict failing — it means the app isn't tracked
in the `winget` package catalog, so there's genuinely nothing to compare
against. Verdict will never guess at a version status it doesn't
actually have data for; an honest "we don't know" is the whole point of
this project, even when it's a less satisfying answer than a green or
orange badge.

## Why is scanning slow?

Verdict checks each app's latest version via a separate `winget`
lookup, one at a time — there's no bulk "check everything" API `winget`
offers. On a machine with 200+ apps, this can take a noticeable amount
of time. This is a known characteristic, not a bug — see
`ARCHITECTURE.md`'s "Open Questions" section for context.

## Telling Verdict about your coding projects (optional)

If you want Verdict to detect "this app is pinned by one of my
projects," you need to tell it which folders to look in — Verdict never
scans folders you haven't explicitly told it about, on purpose, as a
privacy/safety choice. From the home screen, click **Settings**, then
add each project folder under "Scan Folders" (browse for it or type the
path) and click **Save**. Folders take effect on your next scan — no
restart needed. (Under the hood this is stored in
`%APPDATA%\Verdict\project_scanner_config.json`, if you ever want to
inspect or hand-edit it.)

## What Verdict will never do

- It will never install, update, or uninstall anything automatically —
  every software update requires you to review the exact command and
  click Confirm yourself, every single time.
- It will never scan a folder you didn't explicitly list.
- It will never show you a version number it isn't confident about
  without also telling you it couldn't verify.
- There is no "Update All" button, and there never will be — every
  update is meant to be a deliberate, individual, reviewed decision,
  never a bulk one-click.
- It will never offer to update a driver or firmware — that write-path
  remains unapproved and unbuilt.

## Getting help / reporting a problem

This project is still early (Phase 1-4 of its roadmap complete as of
this writing — software scanning, driver scanning, a Security-approved
software write-path, and a real packaged build; see `CHANGELOG.md` for
exactly what's built). If a verdict
looks wrong, or the reasoning in a card's text doesn't match what you'd
expect, that's useful signal — this project explicitly treats "does the
verdict actually hold up" as an ongoing concern, not something that gets
finished once and left alone.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
