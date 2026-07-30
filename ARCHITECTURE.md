<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — Architecture

Owned by: Technical Lead / Architect (per TEAM.md)
Status: Phase 1 (Software-only MVP) design

---

## 1. Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Language | **Python** | Deep project scanning (parsing `requirements.txt`, `pyproject.toml`, `package.json`, `.csproj`, etc.) is the hardest and most valuable part of this app. Python's parsing ecosystem is the deciding factor — far less glue code than the alternative. |
| Registry / system access | `winreg`, `subprocess` (winget), `wmi` / `pywin32` | Sufficient for HKLM Uninstall enumeration, winget CLI calls, and future WMI/PnP driver queries in Phase 2. |
| Desktop UI | **Flet** (tentative) | Modern rendering, good fit for status-badge/verdict-card layouts. Revisitable later — this is a smaller decision than the language choice, not foundational. |
| Software version source | **winget subprocess** (`winget list`, `winget show`, JSON output) | Decided over native COM API for MVP simplicity. Revisit if output parsing proves fragile across winget versions. |

---

## 2. Data Flow

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  SYSTEM SCAN     │     │  PROJECT SCAN     │     │  VERSION SOURCE  │
│  (registry +     │     │  (explicit folder │     │  (winget         │
│   winget list)   │     │   list, parses    │     │   manifests)     │
│                  │     │   manifest files) │     │                  │
└────────┬─────────┘     └────────┬──────────┘     └────────┬─────────┘
         │                        │                          │
         │   "what's installed,   │   "what pins this        │  "what's the
         │    what version"       │    version, and why"     │   latest stable"
         │                        │                          │
         └────────────┬───────────┴──────────────────────────┘
                      ▼
              ┌───────────────┐
              │  COMPARISON    │
              │  ENGINE        │
              │  installed vs. │
              │  latest vs.    │
              │  pins          │
              └───────┬───────┘
                      ▼
              ┌───────────────┐
              │  VERDICT LOGIC │
              │  Safe to Update│
              │  Caution       │
              │  Hold          │
              │  Dismissed     │
              └───────┬───────┘
                      ▼
              ┌───────────────┐
              │  UI / REPORT   │
              │  (read-only    │
              │   in Phase 1 — │
              │   no Act step) │
              └───────────────┘
```

**Phase 1 has no "Act" step.** The pipeline ends at reporting. This is deliberate — see Section 5 (Rollout Phases) and the Security policy in TEAM.md. Nothing in Phase 1 writes to disk, registry, or installs anything.

---

## 3. Component Responsibilities

### 3.1 System Scanner
- Enumerates installed applications via `HKLM\SOFTWARE\...\Uninstall\*` and `HKLM\SOFTWARE\WOW6432Node\...\Uninstall\*` (both 64-bit and 32-bit views — confirmed necessary from manual testing earlier this project, e.g. CPU-Z appeared only under WOW6432Node).
- Cross-references against `winget list` output where possible, since winget already solved app-identity matching (package ID) more reliably than raw registry `DisplayName` string matching.
- Output: a list of `{name, installed_version, install_path, winget_id (if matched), last_used (if determinable)}`.

### 3.2 Project Scanner
- Operates **only** on the explicit folder list you configure (Security-mandated — see TEAM.md, no auto-discovery).
- Walks each configured folder, looking for known manifest files: `requirements.txt`, `pyproject.toml`, `package.json`, `.csproj`, `Gemfile`, `Pipfile`, etc.
- Parses each for version pins/constraints (e.g. `python_requires = ">=3.10,<3.13"`, `"node": "20.x"`).
- Output: a list of `{dependency_name, pinned_by_project(s), constraint}` — this is what lets the Verdict logic later say "you're on Python 3.12.7 because Project X pins `<3.13`."

### 3.3 Version Source Adapter
- Phase 1: winget manifests only, queried via subprocess (`winget show --id <id>`).
- Interface is designed to be swappable — a future adapter could query a vendor-specific source for apps winget doesn't cover, without changing the Comparison Engine's contract.

### 3.4 Comparison Engine
- Pure logic, no I/O. Takes System Scan + Project Scan + Version Source outputs, produces a per-app comparison record: `{installed, latest, is_pinned, pin_reason, breaking_change_risk (unknown/low/med/high — Phase 2+ enrichment)}`.
- This is the component QA should attack hardest (per TEAM.md) — it's where "confidently wrong" verdicts would originate.

### 3.5 Verdict Logic
- Maps comparison records to one of four labels: **Safe to Update / Proceed with Caution / Hold / Dismissed**.
- Rules-based for Phase 1 (no ML/inference) — e.g.:
  - `Dismissed`: installed == latest
  - `Hold`: a project pin constrains the version below latest
  - `Safe to Update`: no pin, no known breaking-change signal, version delta is patch/minor
  - `Proceed with Caution`: no pin, but version delta is major, or breaking-change data is unavailable
- Every verdict must carry a **plain-English reason string** — this is non-negotiable per the product promise ("technical advisor, not blind updater"). No verdict ships without a reason.

### 3.6 UI / Reporting
- Read-only report view in Phase 1. Renders the verdict cards (see TEAM.md's "Evidence / Ruling" language).
- No update-triggering buttons exist in Phase 1 — the Act phase doesn't exist yet, so there's nothing for the UI to trigger.

---

## 4. Trust Model

This section exists because the entire product promise depends on it — see the "Data/Trust Steward" concern raised during planning.

| Question | Answer |
|---|---|
| What's the source of truth for "installed version"? | Windows registry (Uninstall keys), cross-checked against winget where the app is winget-tracked. |
| What's the source of truth for "latest stable version"? | winget's manifest repo — chosen specifically because it's hash-pinned and community-reviewed via PR, not a black-box vendor claim (see prior research this project). |
| What happens when a source is stale or unreachable? | The UI must show an explicit "unknown / couldn't verify" state — **never** silently fall back to a cached guess presented with the same confidence as a fresh result. A stale "Safe to Update" badge is worse than no badge. |
| What happens when winget doesn't track an app? | Phase 1: the app is listed with installed version only, no verdict — explicitly labeled "no version source available," not silently omitted. |
| Who reviews recommendation logic before it ships? | QA / Adversarial Reviewer, per TEAM.md — no verdict-generating code ships without an adversarial pass on real edge cases (orphaned registry entries, conflicting pins across two project files, etc.). |

---

## 5. Rollout Phases

### Phase 1 — Software-only MVP (current)
- System Scanner + Project Scanner + winget Version Source + Comparison Engine + Verdict Logic + read-only UI.
- **No Act step.** Nothing installs or modifies anything. The deliverable is trustworthy reporting, full stop.
- Success criterion: you can open Verdict, see your actual installed software, see accurate verdicts with reasons you agree with, and catch at least one real "this is pinned, don't touch it" case correctly.

### Phase 2 — Drivers
- Systems/Endpoint Engineer role becomes active (per TEAM.md).
- Adds hardware/driver scanning (PnP/WMI) and vendor-native version sourcing (NVIDIA App data, ASUS support pages) — explicitly avoiding third-party driver-catalog aggregation, per the research conclusions earlier in this project.
- Still read-only. Act phase still does not exist.

### Phase 3 — Act (guarded)
- The only phase where Verdict is allowed to write to disk/registry/drivers.
- **Cannot begin until Security has approved a specific design** for the write-path, per TEAM.md's Decision Rights. This is not a scheduling milestone — it's a gate.
- Expected minimum bar (subject to Security's actual review, not decided unilaterally here): explicit per-item user confirmation (no bulk "update all"), restore-point/rollback support before any driver write, dry-run mode.

---

## 6. Open Questions / Not Yet Decided

- Exact UI framework (Flet vs. alternatives) — tentative, low-cost to revisit.
- "Last used" detection for installed apps — feasible via file access timestamps or prefetch data, not yet designed.
- Breaking-change risk signal for Comparison Engine — Phase 1 rules are conservative/simple; richer changelog analysis is a later enrichment, not a Phase 1 blocker.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*
*See also: [TEAM.md](./TEAM.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
