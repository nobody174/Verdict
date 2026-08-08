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
│   ├── System Components             (vendor/hardware background
│   │                                   plumbing — NVIDIA containers, AMD
│   │                                   chipset drivers, ASUS HAL
│   │                                   utilities — distinct from
│   │                                   user-facing Utilities; added
│   │                                   2026-08-07 after real-machine QA
│   │                                   found ~35+ such entries being
│   │                                   force-fit into Utilities)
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
| **Settings** | See Section 4.3. |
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
3. **What is this for** — a one-line description (see Section 4.1, revised 2026-08-07 — online-lookup, source-labeled) so the user has context before reading the verdict.
4. **What changed** — for software, this can eventually pull from winget/vendor release notes; **v1 ships without this** (no changelog source is built yet — same honesty rule as drivers, see Section 4.2). Show "Release notes not yet available" rather than nothing, so its absence is a visible gap, not a silent one.
5. **The verdict + reason** — Safe to Update / Proceed with Caution / Hold / Dismissed, with the mandatory plain-English reason string the Comparison Engine + Verdict Logic already produce.
6. **Category tag**, editable inline (see Section 3).

### 4.0 App icons

**Decision (per Product):** verdict cards — and the eventual category-tree menu view — show each app's own real icon, extracted directly from its installed `.exe` (via the `install_path` the System Scanner already captures from the registry). Entirely local/offline; no new trust-model question, since nothing is fetched from a network source.

**Fallback (per Product):** when an icon can't be extracted — orphaned registry entry with no real install path, missing `.exe`, unreadable/invalid icon resource — show a **generic placeholder icon**, never a blank slot. Consistent with the project's existing "explicit unknown over silently empty" principle (ARCHITECTURE.md 4), just applied visually instead of to data.

This is new work: an icon-extraction utility (likely `verdict/icons/` using `pywin32`'s `ExtractIconEx` against `InstalledApp.install_path`), plus a bundled generic placeholder asset. Not yet built. Extracted icons should be cached to disk (e.g. `%APPDATA%\Verdict\icon_cache\`) rather than re-extracted on every scan, since icon extraction is a per-file disk read that adds up across 200+ apps.

### 4.1 "What is this for" descriptions and app category (revised 2026-08-07)

**This section previously specced a small hand-curated, offline-only description library and explicitly rejected live lookups.** That decision is superseded — kept here, struck through in spirit rather than deleted, because the reasoning that changed it matters for anyone revisiting this later: a hand-curated list only grows when a maintainer personally happens to see a given app in a real scan, which cannot generalize to the huge and unpredictable variety of software installed across different users' machines (confirmed directly: a real 233-app scan on one machine alone produced 104 apps a hand-written substring list had never seen). The user explicitly confirmed during this revision that Verdict does not need to stay offline — it already depends on network access for `winget`-based version checking, so "no network dependency" was never a real constraint specific to this feature; it was an over-broad application of the Trust Model's actual rule, which is "never present a guess with the same confidence as a verified fact," not "never use the network."

**Decision (per Product, revised):** descriptions and category-classification assistance are sourced online, layered by trust/coverage, cached to disk so no app is ever looked up twice:

1. **Winget package manifest metadata** (built, shipping) — for any app Verdict already resolves a winget package id for, `verdict/enrichment/winget_metadata.py` reads the `Description:` (and, opportunistically, `Tags:`) fields already present in the same `winget show` output already fetched for version-checking, at no extra network round-trip cost beyond the one call. This is real, vendor-authored data from the same hash-pinned, PR-reviewed manifest repo already trusted for version numbers (ARCHITECTURE.md 4) — not a scrape, not a guess. Confirmed via manual verification against 10 real packages: `Description:` is reliably present and substantive; `Tags:` exists as a field but was empty in every one of those 10 real packages, so no tag-to-category mapping logic is built on top of it in this pass (would be untested-in-practice dead code for a field with a confirmed near-zero real-world hit rate) — `Tags:` parsing itself is still implemented, in case winget populates it more in the future.
2. **Steam + SteamGridDB, for the Games category specifically — icons only (built 2026-08-08).** A Steam AppID is resolved entirely locally (`verdict/enrichment/steam_local.py`, reading the `appmanifest_<appid>.acf` file Steam itself writes into each `steamapps` folder — no fuzzy name-matching needed at all), then SteamGridDB's `/icons/steam/{appid}` endpoint (`verdict/enrichment/steamgriddb.py`) supplies a curated icon, wired in as the first-tried tier in `verdict/icons/extractor.py`. **Correction against the original design sketch:** SteamGridDB is an artwork database with no long-form description field — this tier improves icon coverage for Steam games only, it does not add a description source. A Steam game's description still falls through tiers 1/3 (or the honest "unavailable" fallback) exactly as before. Requires the user to supply their own free SteamGridDB API key via a gitignored `.env` file at the repo root (`STEAMGRIDDB_API_KEY=...`) — never typed in chat, never committed.
3. **An LLM fallback (Claude API) — designed, then explicitly rejected (2026-08-08).** Would have covered the long tail everything else misses (CurseForge, Modrinth, hobbyist tools, driver-adjacent utilities with no winget id and no Steam path), used only when tiers 1–2 both produced nothing. The design itself (structured closed-set category output, AI-identified UI labeling, per-app caching) was sound, but the deciding factor was distribution: this isn't a one-time setup cost for a maintainer, it's a permanent per-user requirement — every person who runs Verdict would need their own paid Anthropic API key and would accept an ongoing (if tiny) real-money cost just for this one feature. For a free, casual-install tool, that's a real burden to impose on every user for a feature that only closes the *smallest* remaining coverage gap. Rejected rather than deferred — see `BACKLOG.md` for the full reasoning. If ever revisited, it must be explicit opt-in/off-by-default with the user supplying their own key, never a default requirement.

**Fallback when nothing resolves:** an explicit "No description available for this app yet" line — never a blank gap, never a fabricated guess dressed as a real answer. This is the same honesty rule as everywhere else in this codebase, just now covering a source that's *usually* populated (online lookup) rather than *rarely* populated (a small hand-curated list), which changes how often a user sees the fallback but not the rule itself.

**Category classification** gets a lighter-touch version of the same layering: the existing local heuristic (`verdict/categorization/categorizer.py`'s marker lists) runs first — it's fast, free, and already reasonably accurate for common software — with the online tiers only assisting where the local heuristic has no signal at all, never silently overriding a confident local match with a weaker remote one.

**Caching (built):** `verdict/enrichment/cache.py`, `%APPDATA%\Verdict\enrichment_cache.json`, keyed the same way as `verdict/categorization/overrides.py`'s manual category overrides (winget_id preferred, normalized name fallback). Every lookup — including a confirmed "nothing found" — is cached forever; a cache entry is only ever refreshed by explicit future user action, never silently on a timer, since a changed answer for the same app later is not a kind of "freshness" this project's Trust Model wants introduced unprompted.

**Built:** tier 1 (winget metadata, descriptions + caching + UI source labeling); tier 2 (Steam/SteamGridDB, icons only for Steam-installed games — see above). **Designed, then explicitly rejected** (see above): tier 3 (LLM fallback) — not something to re-propose without revisiting the distribution-cost reasoning.

### 4.2 Driver cards — the changelog gap

**Decision (per Product, matching the existing Trust Model):** driver cards show version numbers and category info same as software, but where "what changed / why it's better" would go, the card shows an explicit **"Changelog data not yet available — Phase 2's driver version source is a placeholder pending Security review (see DRIVER_SOURCING.md)"** message. This is not a UI gap to quietly hide — it's a direct, correct reflection of where the project actually is. No fabricated reasoning, ever, per ARCHITECTURE.md 4.

### 4.3 Settings panel

**Note on this section's history:** the front-page button table (Section 2.2) originally pointed here as "Section 4," but no concrete Settings design was ever actually written down — the panel that got built (`verdict/ui/settings_view.py`, 2026-08-07 onward) was inferred directly from ARCHITECTURE.md 3.2's Project Scanner config plus direct follow-up requests, not from a spec written here first. This section is the first time the actual built shape is documented, retroactively, rather than speccing it in advance — noted so a future session doesn't assume this was designed first and built second, the way most of this document was.

**Shell:** an extensible page of section cards (`_section_card`), styled to match the front page's "This Computer" panel. New sections are meant to be added without restructuring the shell.

**Sections built (2026-08-07 through 2026-08-08):**

1. **Scan Folders** — the Project Scanner's explicit folder list (ARCHITECTURE.md 3.2). Add via a native folder-picker dialog or manual path entry; remove via a per-row ✕. Per CLAUDE.md's hard Security rule, this is the only way folders enter the Project Scanner's scope — no auto-discovery affordance exists or will exist here.
2. **Theme** — a Dark/Light/Auto selector, **built and fully working as of 2026-08-09**. `verdict/ui/theme.py` holds two real palettes (`DARK`, `LIGHT`) plus a set of module-level names (`BACKGROUND`, `ACCENT`, ...) that always read whichever palette is currently active — `theme.set_active_theme()` reassigns those names in place, so every existing `theme.X` call site across the UI layer (99 usages across 7 modules) picks up a theme change with zero call-site rewrites. The light palette was designed (not eyeballed) with every text/status color pairing checked against a real WCAG contrast calculator; the accent hue was darkened slightly from the dark palette's brighter cyan specifically to clear 4.5:1 contrast on a light background while staying visually the same brand color. "Auto" resolves against the real Windows theme preference (`verdict/ui/theme_detection.py`, reading `HKCU\...\Themes\Personalize\AppsUseLightTheme` via `winreg` — the same key Windows' own Settings app writes) once per resolution, not polled/watched live: a user changing their OS theme while Verdict is already open won't hot-update until they re-save Settings or restart, documented explicitly in the Settings copy rather than silently promised as live-following. A theme change applies immediately on Settings save (same no-restart contract as every other Settings field) by re-resolving the palette and rebuilding the current screen, the same `page.controls.clear()`/`page.add()` full-rebuild pattern already used for every other screen transition.
3. **Scan Display ("Run scans silently")** — a toggle that skips the live progress screen (`verdict/ui/progress_view.py`) and shows the report directly once a scan completes. The scan itself still runs through the identical `page.run_task()` + executor-thread path either way (see progress_view.py's module docstring for why calling the blocking scan function directly on the UI thread would freeze the render surface) — silent mode only changes what's displayed while it runs, never how the scan itself executes.
4. **Description Length** — Short (truncated to ~90 characters) or Full, controlling how much of a winget/SteamGridDB-sourced description (Section 4.1) shows on a verdict card. Display-only: the full text is always fetched and cached regardless of this setting: nothing about tier 1/tier 2 lookups changes based on this preference.

**Persistence:** `verdict/settings/app_settings.py`'s `AppSettings`, `%APPDATA%\Verdict\app_settings.json` — same load/save/fail-closed-to-defaults pattern as `ProjectScannerConfig` and every other persisted file in this codebase. A missing or corrupt file yields all-defaults, never a crash.

**Not yet built:** scheduled scans. `SCHEDULED_SCANS_DESIGN.md` is a complete design proposal (Windows Task Scheduler registration, a headless scan mode, a new scan-results store, toast notification on completion) — not blocked on Security review (a scheduled scan is read-only, already approved in concept, see Section 7.2 below), but genuinely blocked on `PACKAGING.md` shipping a real packaged `.exe` first, since Task Scheduler needs a stable executable path to register against. See `ROADMAP.md`'s "Designed, but blocked" list.

---

## 5. Startup Manager (new, approved for v1 scope)

Lists items in the Windows startup sequence (Registry `Run`/`RunOnce` keys + Startup folder + Task Scheduler startup-triggered tasks), each with:
- What it is (same description-library pattern as Section 4.1).
- Why it's commonly kept at startup vs. safe to disable — a short, honest editorial note, not a blanket "safe to remove."
- A toggle to enable/disable.

**Security classification:** disabling a startup entry is reversible and low-risk (unlike installs/driver writes) — Task Manager already exposes this with zero explanation, so Verdict adding *reasoning* on top of an already-common, already-reversible action does not need the same Phase 3 Act-phase gate as installs/driver writes. Still requires per-item action (no "disable all"), consistent with TEAM.md's general caution principle.

**Built (2026-08-08):** `verdict/startup/scanner.py` enumerates all three sources (6 registry hive/key combinations for Run+RunOnce, the per-user and all-users Startup folders, and Task Scheduler tasks filtered to boot/logon triggers via `win32com`'s `Schedule.Service` COM object — no new dependency, `pywin32` was already required). `verdict/startup/known_entries.py` is a small hand-researched table of well-known startup items (OneDrive, Steam, Discord, etc.) with real editorial text — an entry not in the table shows an honest "No information available for this entry yet" line, never a fabricated guess, since the existing winget-based description library (`verdict/descriptions/library.py`) genuinely can't help here (startup entries have no winget id). Toggling is real (not a dry-run scaffold, per this section's Security classification above): `verdict/startup/executor.py`'s `RealStartupActionExecutor` disables an entry by *renaming* it (a `__verdict_disabled`-suffixed registry value, or a `.disabled`-suffixed file) rather than deleting anything, so re-enabling is a clean reverse operation — Task Scheduler entries use the task's own first-class `Enabled` property instead, since that mechanism already exists. Every toggle is logged to an append-only `%APPDATA%\Verdict\startup_action_log.jsonl`, same format discipline as Phase 3's audit log. UI: `verdict/ui/startup_view.py`, a per-item switch with a lightweight `AlertDialog` confirmation before any toggle actually runs.

---

## 6. About panel

Small persistent version stamp (e.g. `v0.1.0`) always visible in a page corner. Clicking it opens the full About panel: version, author (nobody174), GitHub repo link, Patreon link, license notice. Cheap to build, no design debate needed — implement as specified.

**Built (2026-08-08):** `verdict/ui/about_view.py`. Version string is read live via `importlib.metadata.version("verdict")` against the installed package's own metadata — works identically in a dev checkout and inside a packaged build (an earlier version read `pyproject.toml` directly off disk, which was confirmed during Phase 4 packaging research to silently break in a real packaged build, since `pyproject.toml` doesn't ship next to a frozen exe's `_internal` folder; fixed before it ever shipped) — rather than duplicated as a separate constant that could drift out of sync with a real release; falls back to an explicit "unknown" if package metadata can't be found, never a fabricated placeholder.

---

## 7. Explicitly rejected or deferred — read before ever proposing these again

### 7.1 Rejected outright (do not build, do not revisit casually)

**Auto-update by clicking through installer prompts and bypassing Windows Defender.** This was proposed and explicitly rejected by Product during this spec's discussion. Reasoning, preserved here so it isn't re-litigated by a future session that hasn't seen the conversation: defeating the OS's own malware protection to force an unattended install is mechanically the same pattern malware droppers use. It directly contradicts Verdict's own product promise ("technical advisor, not blind updater") and the Security-veto policy in TEAM.md. If low-friction updates are wanted later, the sanctioned version is the per-app whitelist below — never a Defender bypass.

### 7.2 Approved in reduced form

**Auto-update toggle** → approved as a **per-app whitelist only**: the user explicitly opts specific apps into *silent* winget-driven auto-update, one at a time, with no per-update click required afterward. Distinct from the manual "Review update" button built 2026-08-08 (Section 4/9 of `PHASE3_WRITE_PATH_DESIGN.md`) — that button requires an explicit confirmation click every single time, no whitelisting or silent behavior at all. This *silent* whitelist variant is still not built and still gated behind its own Security review; the manual per-click write-path being approved does not extend to it.

**Clear recycle bin / silent cache cleanup** → approved as a *concept*, but scoped as a Phase 3 Act-phase feature requiring the same per-item confirmation as any other write-action, not a casual Settings toggle. Silent deletion of anything (even "obvious junk") risks destroying a user's actual undo buffer. Not yet designed in detail.

### 7.3 Deferred as a research spike, not a backlog feature

**"Performance Optimizer."** Explicitly flagged by Product as needing real research before any commitment, and that instinct is correct: this exact feature category (registry cleaners, service disablers, telemetry blockers) has a real history of breaking legitimate Windows functionality in well-known competing tools (CCleaner's Registry Cleaner among them) by disabling things the user didn't understand the purpose of. Before this becomes a roadmap item, Systems/Endpoint Engineer must research: what do reputable tools actually do (cache/temp cleanup vs. service/feature disabling), what's genuinely safe, and what's marketing dressed up as optimization. No implementation work until that research exists as its own document.

**Scheduled scans** → approved in concept, narrowly: schedule a *scan* (read-only), never an *update*. Not yet built — see `SCHEDULED_SCANS_DESIGN.md` for the complete design (blocked on packaging, not on this approval).

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (public)*
*See also: [ARCHITECTURE.md](./ARCHITECTURE.md), [TEAM.md](./TEAM.md), [CHANGELOG.md](./CHANGELOG.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
