<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — UX Specification

Owned by: Product UX / Designer (per TEAM.md)
Status: v1 — supersedes the flat-list Phase 1 UI (`verdict/ui/report_view.py`), which shipped functional but unorganized (single long scroll, no categorization, no front page).

This document exists because the first UI build proved the pipeline works but is not a usable product yet. It defines what the front page actually looks like, how results are organized, and what's explicitly deferred — so the next build pass has a real target instead of guessing.

---

## 1. Information Architecture

The Phase 1 UI's core flaw: software and drivers were rendered as one undifferentiated scrolling list. The fix is a **two-axis split**, not a flat category list:

```
Verdict
├── Software                          (Phase 1 pipeline)
│   ├── Games
│   ├── Development Tools
│   ├── Utilities
│   ├── Productivity
│   └── Uncategorized                 (heuristic couldn't classify)
│
└── Drivers                           (Phase 2 pipeline)
    ├── Display / GPU
    ├── Network
    ├── Audio
    ├── Chipset / System
    ├── Storage
    ├── Input
    └── Other / Unclassified
```

**Why this shape, not the original six-category list (Games, Software, Windows, System, Display, Coding Programs):** the original list mixed a type axis (Software vs. hardware) with a purpose axis (Games vs. Dev Tools) into one flat set, which made placement ambiguous — e.g. "Display" and "Software" aren't mutually exclusive. Splitting Software/Drivers first, then subcategorizing *within* each by the axis that actually applies to it (purpose for software, hardware class for drivers) removes that ambiguity. Software categorization is inherently fuzzy (see Section 3); driver categorization is not — a GPU driver is unambiguously Display/GPU.

---

## 2. Front Page Layout

```
┌──────────────────────────────────────────────────────────┐
│  Verdict — Know before you update.              [≡ Menu]  │
├──────────────────────────────────────────────────────────┤
│                                                            │
│  ┌─ This Computer ─────────────────────────────────────┐ │
│  │ Device: DESKTOP-XXXXX          OS: Windows 11 Pro    │ │
│  │ CPU: AMD Ryzen ...              Build: 26100.xxxx    │ │
│  │ RAM: 32 GB (18 GB used)                               │ │
│  │ GPU: NVIDIA GeForce RTX 3060                          │ │
│  │ Storage: 1 TB NVMe (420 GB free)                      │ │
│  └────────────────────────────────────────────────────────┘ │
│                                                            │
│   [ 🔍 Scan Software ]      [ 🔍 Scan Drivers ]           │
│                                                            │
│   [ ⚙ Settings ]  [ 🚀 Startup Manager ]  [ ℹ About ]     │
│                                                            │
│  ── Results appear below after a scan, organized by the  │
│     category tree in Section 1 ──                        │
│                                                            │
└──────────────────────────────────────────────────────────┘
```

### 2.1 "This Computer" panel (TL:DR)

**Included** (per Product decision — "core specs only," explicitly rejecting Device ID / Product Key):
- Device name, CPU model, RAM (total, and used if cheap to query), GPU model, primary storage (model + free space), OS version + build number.

**Explicitly excluded, and why:**
- **Device ID** (PNP hardware ID string) — internal identifier for driver-matching, meaningless to a human reading a dashboard.
- **Product ID / Windows license key** — security-sensitive, no reason to surface it casually. Available via `slmgr`/Settings for anyone who actually needs it.
- **Health signals** (disk-space warnings, "N drivers outdated" summary, last-scan time) — considered and deferred, not rejected. Real value, but couples the TL:DR panel to scan results, which adds state-management complexity. Revisit once the two scan buttons are wired to real category-grouped output — v1 ships the static panel only.

### 2.2 Top-level buttons

Two scan actions, plus three secondary actions — this is a deliberate, narrow set:

| Button | Behavior |
|---|---|
| **Scan Software** | Runs the Phase 1 pipeline (System Scanner → Project Scanner → Comparison Engine → Verdict Logic), renders results grouped by Software subcategory. |
| **Scan Drivers** | Runs the Phase 2 pipeline, renders results grouped by driver hardware class. |
| **Settings** | See Section 4. |
| **Startup Manager** | See Section 5 — new, approved for v1 scope. |
| **About** | Version number, GitHub link, Patreon link, credits. See Section 6. |

**Deliberately not on the front page:** category browsing without scanning first (no cached "last scan" state in v1 — every category view is scan-triggered), and anything from the rejected/deferred feature list in Section 7.

---

## 3. Software Categorization

**Decision (per Product):** heuristic-first with manual override, not fully manual and not fixed-forever.

- On first classification, guess from known signals: install path (Steam/Epic/GOG path → Games), publisher (JetBrains, Microsoft VS/VC tooling, Python.org, Node.js → Development Tools), and a small curated keyword list.
- Every app card has a category label the user can change; a correction is persisted (stored keyed by winget_id where available, otherwise by normalized app name) and wins over the heuristic on every future scan.
- Apps the heuristic can't confidently place land in **Uncategorized**, not a wrong guess — consistent with the project's existing "explicit unknown over silent wrong guess" principle (ARCHITECTURE.md 4).

This is Backend/Implementation work, not yet built: a small `categorizer.py` module plus a persisted override store (JSON file, same `%APPDATA%\Verdict\` location pattern as `ProjectScannerConfig`).

---

## 4. Verdict Card Content (Software)

Per Product's spec, each software card must show, in this order:

1. **App icon**, extracted from the app's own executable (see Section 4.0) — matches the Verdict_Main mockup's icon-left card anatomy.
2. **Version comparison** — installed version, latest version, side by side.
3. **What's in the description library entry** — a one-line "what is this for" description (see Section 4.1) so the user has context before reading the verdict.
4. **What changed** — for software, this can eventually pull from winget/vendor release notes; **v1 ships without this** (no changelog source is built yet — same honesty rule as drivers, see Section 4.2). Show "Release notes not yet available" rather than nothing, so its absence is a visible gap, not a silent one.
5. **The verdict + reason** — Safe to Update / Proceed with Caution / Hold / Dismissed, with the mandatory plain-English reason string the Comparison Engine + Verdict Logic already produce.
6. **Category tag**, editable inline (see Section 3).

### 4.0 App icons

**Decision (per Product):** verdict cards — and the eventual category-tree menu view — show each app's own real icon, extracted directly from its installed `.exe` (via the `install_path` the System Scanner already captures from the registry). Entirely local/offline; no new trust-model question, since nothing is fetched from a network source.

**Fallback (per Product):** when an icon can't be extracted — orphaned registry entry with no real install path, missing `.exe`, unreadable/invalid icon resource — show a **generic placeholder icon**, never a blank slot. Consistent with the project's existing "explicit unknown over silently empty" principle (ARCHITECTURE.md 4), just applied visually instead of to data.

This is new work: an icon-extraction utility (likely `verdict/icons/` using `pywin32`'s `ExtractIconEx` against `InstalledApp.install_path`), plus a bundled generic placeholder asset. Not yet built. Extracted icons should be cached to disk (e.g. `%APPDATA%\Verdict\icon_cache\`) rather than re-extracted on every scan, since icon extraction is a per-file disk read that adds up across 200+ apps.

### 4.1 "What is this for" descriptions

**Decision (per Product):** short built-in description library, e.g. `{"Piriform.CCleaner": "System cleaning and junk-file removal utility."}`, falling back to publisher/category info when an app isn't in the library, rather than an empty field or a live-fetched/scraped description.

**Why not live-fetched:** a scraped description is another thing that can be wrong, stale, or from an untrustworthy source, and it adds a network dependency to what should be a fast local scan. A small curated library is honest about its own limits (some apps just won't have an entry yet) without introducing a new trust question.

This is new work: `verdict/descriptions/library.py` (or a JSON data file) + fallback logic in the Comparison Engine or UI layer. Not yet built.

### 4.2 Driver cards — the changelog gap

**Decision (per Product, matching the existing Trust Model):** driver cards show version numbers and category info same as software, but where "what changed / why it's better" would go, the card shows an explicit **"Changelog data not yet available — Phase 2's driver version source is a placeholder pending Security review (see DRIVER_SOURCING.md)"** message. This is not a UI gap to quietly hide — it's a direct, correct reflection of where the project actually is. No fabricated reasoning, ever, per ARCHITECTURE.md 4.

---

## 5. Startup Manager (new, approved for v1 scope)

Lists items in the Windows startup sequence (Registry `Run`/`RunOnce` keys + Startup folder + Task Scheduler startup-triggered tasks), each with:
- What it is (same description-library pattern as Section 4.1).
- Why it's commonly kept at startup vs. safe to disable — a short, honest editorial note, not a blanket "safe to remove."
- A toggle to enable/disable.

**Security classification:** disabling a startup entry is reversible and low-risk (unlike installs/driver writes) — Task Manager already exposes this with zero explanation, so Verdict adding *reasoning* on top of an already-common, already-reversible action does not need the same Phase 3 Act-phase gate as installs/driver writes. Still requires per-item action (no "disable all"), consistent with TEAM.md's general caution principle.

Not yet built — new Phase 1/2-adjacent component, own module (`verdict/startup/`).

---

## 6. About panel

Small persistent version stamp (e.g. `v0.1.0`) always visible in a page corner. Clicking it opens the full About panel: version, author (nobody174), GitHub repo link, Patreon link, license notice. Cheap to build, no design debate needed — implement as specified.

---

## 7. Explicitly rejected or deferred — read before ever proposing these again

### 7.1 Rejected outright (do not build, do not revisit casually)

**Auto-update by clicking through installer prompts and bypassing Windows Defender.** This was proposed and explicitly rejected by Product during this spec's discussion. Reasoning, preserved here so it isn't re-litigated by a future session that hasn't seen the conversation: defeating the OS's own malware protection to force an unattended install is mechanically the same pattern malware droppers use. It directly contradicts Verdict's own product promise ("technical advisor, not blind updater") and the Security-veto policy in TEAM.md. If low-friction updates are wanted later, the sanctioned version is the per-app whitelist below — never a Defender bypass.

### 7.2 Approved in reduced form

**Auto-update toggle** → approved as a **per-app whitelist only**: the user explicitly opts specific apps into silent winget-driven auto-update, one at a time. Every non-whitelisted app still produces a verdict and waits for a manual click. This is Phase 3 (Act) territory — still gated behind the write-path Security review in `PHASE3_WRITE_PATH_DESIGN.md`, not built yet.

**Clear recycle bin / silent cache cleanup** → approved as a *concept*, but scoped as a Phase 3 Act-phase feature requiring the same per-item confirmation as any other write-action, not a casual Settings toggle. Silent deletion of anything (even "obvious junk") risks destroying a user's actual undo buffer. Not yet designed in detail.

### 7.3 Deferred as a research spike, not a backlog feature

**"Performance Optimizer."** Explicitly flagged by Product as needing real research before any commitment, and that instinct is correct: this exact feature category (registry cleaners, service disablers, telemetry blockers) has a real history of breaking legitimate Windows functionality in well-known competing tools (CCleaner's Registry Cleaner among them) by disabling things the user didn't understand the purpose of. Before this becomes a roadmap item, Systems/Endpoint Engineer must research: what do reputable tools actually do (cache/temp cleanup vs. service/feature disabling), what's genuinely safe, and what's marketing dressed up as optimization. No implementation work until that research exists as its own document.

**Scheduled scans** → approved in concept, narrowly: schedule a *scan* (read-only), never an *update*. Not yet built.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*
*See also: [ARCHITECTURE.md](./ARCHITECTURE.md), [TEAM.md](./TEAM.md), [PROGRESS.md](./PROGRESS.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
