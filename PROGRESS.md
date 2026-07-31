<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — Progress

Autonomous build log. Updated after every completed step. See also
[`BLOCKERS.md`](./BLOCKERS.md) for anything skipped/stuck, and
[`CLAUDE.md`](./CLAUDE.md) for behavioral rules governing this run.

**Autonomous run started:** 2026-07-31, per user directive to run the full
roadmap unattended, self-resolving hat conflicts using TEAM.md's decision
model, treating all output as reviewable/revisable. Hard exception carried
over from that conversation: this run designs and scaffolds Phase 3/4
(Act/write-path) but does not execute real installs, driver writes, or
firmware changes against the live machine without the user present.

---

## Roadmap

### Phase 1 — Software-only MVP
- [x] System Scanner (registry + winget cross-reference) — done prior session
- [x] Version Source Adapter (winget "latest available" lookup)
- [ ] Project Scanner (dependency-pin detection from explicit folder list)
- [ ] Comparison Engine (installed vs. latest vs. pins)
- [ ] Verdict Logic (Safe to Update / Caution / Hold / Dismissed + reason strings)
- [ ] Basic UI (read-only report view)

### Phase 2 — Drivers
- [ ] Driver/hardware scan (PnP/WMI)
- [ ] Vendor-native version sourcing design (NVIDIA App, ASUS support pages — no third-party driver catalogs, per prior research)
- [ ] Extend Comparison Engine + Verdict Logic for driver records
- [ ] UI extension for driver verdicts

### Phase 3 — Act (guarded, design/scaffold only per run constraints)
- [ ] Write-path design proposal (Security review required — see TEAM.md Decision Rights)
- [ ] Dry-run mode
- [ ] Rollback / restore-point support design
- [ ] Per-item confirmation flow (no bulk "update all")

### Phase 4 — Polish / Release readiness
- [ ] Packaging (installer or portable build)
- [ ] Public repo readiness checklist
- [ ] Documentation pass for a first-time user

---

## Log

### 2026-07-31 — Autonomous run begins
Starting Phase 1, Step 2: Version Source Adapter.

### 2026-07-31 — Version Source Adapter complete
Built `verdict/sources/winget_source.py`: `get_latest_version()` /
`get_latest_versions()` shell out to `winget show --id <id> --exact` and
parse the top-level `Version:` line. Fails closed (found=False,
latest_version=None) on: missing winget binary, timeout, nonzero
returncode, "No package found" text, missing Version line, or a
synthetic `ARP\...` id (rejected before ever shelling out, consistent
with the winget_scanner.py false-match fix). Adversarial tests in
`tests/test_winget_source.py` (11 tests) cover a nested "Version:"-like
string inside Release Notes text that must not be mistaken for the real
field, plus every fail-closed path above, using mocked subprocess calls
(no live winget/network dependency for CI). `python -m pytest tests/` —
18/18 passing.

Starting Phase 1, Step 3: Project Scanner.

*Built with assistance from __Claude Code__ by Anthropic.*
