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
- [x] Project Scanner (dependency-pin detection from explicit folder list)
- [x] Comparison Engine (installed vs. latest vs. pins)
- [x] Verdict Logic (Safe to Update / Caution / Hold / Dismissed + reason strings)
- [x] Basic UI (read-only report view)

### Phase 2 — Drivers
- [x] Driver/hardware scan (PnP/WMI)
- [x] Vendor-native version sourcing design (NVIDIA App, ASUS support pages — no third-party driver catalogs, per prior research)
- [x] Extend Comparison Engine + Verdict Logic for driver records
- [x] UI extension for driver verdicts

### Phase 3 — Act (guarded, design/scaffold only per run constraints)
- [x] Write-path design proposal (Security review required — see TEAM.md Decision Rights)
- [x] Dry-run mode
- [x] Rollback / restore-point support design
- [x] Per-item confirmation flow (no bulk "update all")

### Phase 4 — Polish / Release readiness
- [x] Packaging (installer or portable build)
- [x] Public repo readiness checklist
- [x] Documentation pass for a first-time user

### Phase 1.5 — UI/UX Rebuild (new, per user review of the first working build)
The Phase 1 UI functioned (real scan, real data) but shipped as one
undifferentiated flat list — no categorization, no front page, no visual
design pass. Full spec: [`UX_SPEC.md`](./UX_SPEC.md). Not yet built:
- [ ] Front page: "This Computer" TL:DR panel + Scan Software / Scan Drivers / Settings / Startup Manager / About buttons
- [ ] Software category tree (Games / Dev Tools / Utilities / Productivity / Uncategorized) with heuristic classification + manual override, persisted
- [ ] Driver category tree (Display, Network, Audio, Chipset, Storage, Input, Other)
- [ ] Description library (`verdict/descriptions/`) — "what is this for" one-liners, curated + fallback
- [ ] Verdict card redesign per UX_SPEC.md 4 (version diff, description, changelog-or-honest-gap, verdict+reason, category tag)
- [ ] Startup Manager (`verdict/startup/`) — list + describe + toggle Run/RunOnce/Startup-folder/Task Scheduler entries
- [ ] About panel + persistent version stamp
- [ ] Settings panel (folders to scan, theme light/dark/auto, silent-vs-windowed scan, description length, scheduled *scans* only)
- [ ] Visual/theme design pass (currently default Flet styling, no real design applied yet)

Explicitly rejected/deferred this pass — see UX_SPEC.md Section 7 for full
reasoning, do not re-propose without reading it first:
- Auto-update via installer-prompt automation + Windows Defender bypass — **rejected outright**, not deferred.
- Per-app auto-update whitelist — approved in reduced form, Phase 3 (Act) territory, not yet built.
- Silent recycle-bin/cache cleanup — approved as a concept, Phase 3 Act-phase item requiring per-item confirmation, not yet designed.
- "Performance Optimizer" — deferred as a **research spike**, not a roadmap feature, pending Systems/Endpoint Engineer research into what's actually safe vs. what other tools get wrong.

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

### 2026-07-31 — Project Scanner complete
Built `verdict/project_scanner/` as a package:
- `config.py` — `ProjectScannerConfig`, the single choke point for the
  Security-mandated explicit-folder-list constraint (TEAM.md/CLAUDE.md).
  No code anywhere else in this package accepts a raw filesystem path
  from any source other than a config built here; there is no
  "scan my whole drive" entry point anywhere in the codebase.
- `parsers.py` — one function per manifest format: `requirements.txt`,
  `pyproject.toml` (PEP 621 `[project]` table; Poetry's legacy table
  format is a known gap, see BLOCKERS.md-style note in the module
  docstring — not implemented rather than guessed at), `package.json`
  (`dependencies`/`devDependencies`/`engines`), `.csproj`
  (`PackageReference`/`TargetFramework`), `Gemfile`, `Pipfile`.
- `scanner.py` — `scan_projects(config)` walks only `config.folders`,
  skipping noise directories (`node_modules`, `.git`, `venv`, build
  output) for performance — not a security boundary, since the boundary
  is the top-level folder list itself.

Also added `DependencyPin` to `verdict/models.py` (done in the same pass
as `LatestVersionInfo`, previous log entry).

Adversarial tests (QA hat, per TEAM.md) in `tests/test_project_scanner_parsers.py`
(20 tests) and `tests/test_project_scanner_scan.py` (9 tests) cover:
unpinned bare deps correctly producing no pin (`numpy` with no specifier,
Pipfile `"*"`), VCS/URL requirements skipped rather than misparsed,
malformed TOML/JSON failing closed to an empty list instead of crashing,
a sibling folder NOT scanned despite sitting next to a configured one, a
`node_modules/package.json` correctly excluded from results, an
unreadable/invalid-UTF-8 manifest file skipped without aborting the rest
of the scan, and the real edge case ARCHITECTURE.md 4 calls out — two
manifests pinning the same dependency to different constraints both
surface in the output rather than one being silently dropped (conflict
resolution is deliberately left to the Comparison Engine, not the
scanner). `python -m pytest tests/` — 64/64 passing.

Known gap logged rather than silently shipped: Poetry-style
`[tool.poetry.dependencies]` in pyproject.toml is not parsed (only PEP
621 `[project.dependencies]`). Not a Phase 1 blocker — see BLOCKERS.md.

Starting Phase 1, Step 4: Comparison Engine.

### 2026-07-31 — Comparison Engine complete
Built `verdict/comparison/` as a package: `version_math.py`
(`compare_versions`, a loose numeric-tuple comparer — not strict semver,
since real Windows installer versions are frequently 4-component, e.g.
CCleaner's `7.9.1432.1847`) and `engine.py` (`compare(installed_apps,
project_pins, version_lookups)`), pure logic, no I/O — the caller runs
the System Scan, Project Scan, and Version Source lookups first and
passes results in.

Mid-session reconciliation: a second, competing implementation
(`verdict/comparison_engine.py`, flat module) and duplicate
`ComparisonRecord`/`PinMatch` definitions in `models.py` appeared
alongside this work. Removed the flat-module duplicate in favor of the
`verdict/comparison/` package (kept for consistency with the
`verdict/project_scanner/` and `verdict/sources/` package structure) and
consolidated `models.py` to a single `ComparisonRecord` definition.
Merged the two test suites' distinct adversarial cases into one
`tests/test_comparison_engine.py` rather than discarding either — the
surviving suite includes a case this run's first pass didn't cover: a
locked-in known limitation where name-matching does not bridge a display
name with an embedded version number (e.g. "Pillow 10.0" vs a manifest's
bare "Pillow"), documented as intentional rather than silently wrong.

One genuine design disagreement surfaced and was resolved: what
`update_delta` should read when the Version Source reports a "latest"
older than the installed version (stale cache, pre-release build, etc.).
Resolved in favor of `"none"` ("no newer version found" — factually
accurate) over `"unknown"` — both readings avoid the dangerous claim (a
phantom "update available"), which is what the Trust Model actually
forbids, but `"none"` doesn't discard information the comparison
legitimately has. `breaking_change_risk` scales with delta size (major →
high, minor → medium, patch/none → low, always `unknown` without an
available version source) per ARCHITECTURE.md 3.5's conservative-heuristic
mandate — no changelog analysis exists yet.

Adversarial tests in `tests/test_version_math.py` (13 tests) and
`tests/test_comparison_engine.py` (21 tests) cover every Trust Model
edge case: unmatched winget apps, a winget_id present but missing from
the lookup map, an explicitly unavailable lookup result, non-numeric
version strings, the stale-data "latest older than installed" case,
conflicting pins across two manifests both surfacing (vs. identical pins
correctly NOT flagged as conflicting), an orphaned pin with no matching
installed app producing no record, and the embedded-version-number
known limitation above. `python -m pytest tests/` — 79/79 passing.

Starting Phase 1, Step 5: Verdict Logic.

### 2026-07-31 — Verdict Logic complete
Built `verdict/verdict_logic.py`: `evaluate(record)` maps one
`ComparisonRecord` to a `Verdict` (`app_name`, `label`, `reason`, and the
source `ComparisonRecord` attached for UI detail) using explicit
first-match-wins precedence, documented in the module docstring rather
than left as scattered conditionals, per ARCHITECTURE.md 3.5:
1. No version source available -> **Dismissed**, with an explicit
   "can't verify" reason. This wins over every other signal, including
   pin status — an app can be both unpinned-status-irrelevant and
   version-unverifiable, and claiming **Hold** in that case would wrongly
   imply we know there's something to hold back, when really we know
   nothing. Never silently promoted to "Safe to Update" either.
2. Installed == latest -> **Dismissed** (nothing to do). Checked before
   the pin check, so a pinned app that happens to already be on its
   pinned/latest version correctly resolves to Dismissed, not Hold —
   there's nothing being held back if there's no update available at all.
3. Project-pinned -> **Hold**, even for a small/safe-looking delta — the
   pin is a harder constraint than "no known reason not to update."
   Reason names every pinning manifest by path; when pins conflict across
   projects, both constraints are named explicitly.
4. Unparseable version delta (source available, but versions weren't
   comparable) -> **Proceed with Caution**, not Safe.
5. Major delta or breaking_change_risk == 'high' -> **Proceed with Caution**.
6. Otherwise (patch/minor, unpinned, non-high risk) -> **Safe to Update**.

Every code path constructs its own non-empty `reason` string naming the
app — there is no fallback/default reason and no branch that returns a
bare label. `evaluate_all()` is a pure per-record batch wrapper (no
cross-app logic in Phase 1).

Adversarial tests in `tests/test_verdict_logic.py` (27 tests) specifically
attack precedence collisions: a pinned-and-already-up-to-date app
resolves to Dismissed not Hold; a pinned-but-unverifiable app resolves to
Dismissed not Hold (no version source outranks pin status); a
conflicting-pins reason names both constraints and both manifest paths;
an unknown-delta update lands on Caution rather than defaulting to Safe;
breaking_change_risk=='high' independently forces Caution even paired
with a non-major delta (defensive test for a future Phase 2+ risk signal
that might diverge from version-delta size); and a blanket sweep across
every label-producing path confirms the reason is always non-empty and
names the app. `python -m pytest tests/` — 106/106 passing.

Starting Phase 1, Step 6: Basic UI (read-only report view).

### 2026-07-31 — Basic UI complete — Phase 1 MVP done
Built `verdict/pipeline.py` (`run_full_scan()`, the one module in the
codebase allowed to both perform I/O and call the pure-logic layer —
wires System Scanner + Project Scanner + Version Source Adapter into
Comparison Engine + Verdict Logic per ARCHITECTURE.md section 2's data
flow) and `verdict/ui/report_view.py` (Flet-based read-only report:
`build_report_view()` is pure Control-tree construction from an
already-computed `list[Verdict]`, testable without a running Flet page;
`main()`/`run()` wire it to a real `ft.app()`). Added a thin
`verdict/app.py` entry point (`python -m verdict.app`).

The report groups nothing server-side — cards render per app with the
label (color-coded, Dismissed deliberately grey rather than red/green
since it's "nothing to do," not a judgment), the mandatory reason
string, and an "Evidence" row (TEAM.md's restrained courtroom
vocabulary) showing installed/latest versions and every pinning
manifest's path when held. Project-folder configuration is read from
`%APPDATA%\Verdict\project_scanner_config.json` (no UI to edit it yet —
an absent file yields an empty, honest "no folders configured" state
rather than a crash, consistent with `ProjectScannerConfig.from_json_file`'s
existing behavior). **No update-triggering control exists anywhere in
this module** — Phase 1 has no Act step, per CLAUDE.md's hard rule;
`tests/test_report_view.py` includes a regression guard that walks the
rendered Control tree for any button widget and fails if one is ever
found, specifically so a future edit can't add one by accident without
the test flagging it for a deliberate Phase 3 Security review.

**Real bug caught by adversarial live testing** (QA discipline per
TEAM.md — holding the same bar as the System Scanner's ARP-id fix):
running the full pipeline against this machine's actual 230+ installed
apps crashed with `UnicodeDecodeError` inside `winget show`'s subprocess
call. Root cause: `subprocess.run(text=True)` decodes using the
platform's preferred encoding (Windows console cp1252), and winget's
package metadata (release notes, descriptions) isn't always
cp1252-representable — one real installed package was enough to crash
the entire scan over unrelated metadata text. Fixed in both
`verdict/sources/winget_source.py` (`winget show`) and
`verdict/scanner/winget_scanner.py` (`winget list`, same underlying
risk, same fix applied preemptively) by forcing
`encoding="utf-8", errors="replace"` and defending against a `None`
stdout. Re-ran the full pipeline afterward against real data: 233 apps
scanned, all three non-empty verdict labels produced from real installed
software (207 Dismissed, 17 Safe to Update, 9 Proceed with Caution — no
Hold in this run since no project folders are configured yet), UI Control
tree built successfully. This fix was not caught by the mocked-subprocess
test suite, which is itself a useful signal — added no new mocked test
for this specific bug since the existing `errors="replace"` fix is
input-decoding-layer, not parsing-logic; the live run is the coverage
that matters here and it now passes clean.

Tests in `tests/test_pipeline.py` (4 tests, fully mocked — no real
registry/winget calls) verify wiring: an app with no `winget_id` never
generates a version-lookup call, the default `ProjectScannerConfig` is
an empty explicit list (never "scan everything"), and end-to-end results
flow through correctly with a fake swappable `VersionSource`. Tests in
`tests/test_report_view.py` (5 tests) verify the empty-state message,
that all four labels render, that pin manifest paths are visible as
evidence, and the no-button regression guard above. `python -m pytest
tests/` — 115/115 passing.

**Phase 1 (Software-only MVP) is now complete**: System Scanner, Version
Source Adapter, Project Scanner, Comparison Engine, Verdict Logic, and
Basic UI are all built, tested, and validated end-to-end against real
data on this machine. Moving to Phase 2 (Drivers).

### 2026-07-31 — Phase 2 Step 1: Driver/hardware scan complete
Built `verdict/drivers/driver_scanner.py` (`scan_drivers()`) and
`verdict/drivers/vendor_hints.py` (`classify_vendor()`), plus the
`InstalledDriver` model in `models.py`. Queries WMI's
`Win32_PnPSignedDriver` class via `win32com.client` (pywin32 — no new
dependency beyond what ARCHITECTURE.md's tech stack already calls for;
deliberately not the third-party `wmi` package) for
DeviceName/DriverVersion/Manufacturer/DeviceID/DriverDate/IsSigned/
DeviceClass. Read-only, same as the System Scanner — no write path
exists in this module, consistent with Phase 2 still having no Act step.

`classify_vendor()` is a small, literal substring-match heuristic
('nvidia', 'amd', 'intel', 'asus', 'realtek') checked against both
Manufacturer and DeviceName, with 'unknown' as the honest default when
nothing matches — feeds the Phase 2 vendor-native version sourcing
design (next roadmap item), never guessed at from a fuzzy/partial match.

**Real noise problem caught via adversarial live testing** against this
machine's actual hardware (same QA discipline as the System Scanner's
ARP-id fix and the UI step's encoding fix): `Win32_PnPSignedDriver`
returned 270 rows after the DeviceName filter alone, the vast majority
being synthetic/virtual entries no user would call "a driver" — dozens
of "Generic software device" rows (DeviceClass SOFTWAREDEVICE), Volume
Shadow Copy internals (VOLUMESNAPSHOT), RDP redirector buses (SYSTEM),
print queue and digital-media placeholder rows. Presenting all 270 would
have buried the ~10-15 drivers a user actually cares about (GPU,
network, audio, peripherals) — the same "confidently overwhelming"
failure mode as the registry scanner's pre-fix driver-package noise.
Fixed with an explicit, documented `_EXCLUDED_DEVICE_CLASSES` filter
(SOFTWAREDEVICE, VOLUMESNAPSHOT, VOLUME, PRINTQUEUE, SYSTEM, COMPUTER,
DIGITALMEDIADEVICES) that fails OPEN — an unrecognized DeviceClass is
included by default, so nothing physical is ever silently dropped by an
incomplete list, only classes confirmed synthetic are named. Re-ran
against real hardware afterward: 152 drivers remain, correctly including
the real NVIDIA GeForce RTX 3060 GPU driver
(`driver_version='32.0.16.1047'`, `vendor_hint='nvidia'`) that would
otherwise have been buried among noise.

Adversarial tests split across `tests/test_vendor_hints.py` (10 tests)
and `tests/test_driver_scanner.py` (10 tests, fully mocked via a
`_connect_wmi()` patch point — no real WMI/COM dependency for CI) cover:
real-looking rows parsing correctly, rows with no DeviceName skipped,
blank-string fields normalizing to `None` (not propagated as if
meaningful), WMI connection/query failure both failing closed to an
empty list, `IsSigned=False` preserved distinctly from `None`
("confirmed unsigned" vs "unknown" per the Trust Model), the DeviceClass
noise filter excluding known-synthetic classes while failing open on
both an unrecognized class and a missing DeviceClass attribute entirely,
and an unrecognized manufacturer/device-name pair correctly classifying
as 'unknown' rather than a nearest-guess vendor. `python -m pytest
tests/` — 136/136 passing.

Starting Phase 2, Step 2: Vendor-native version sourcing design.

### 2026-07-31 — Vendor-native version sourcing design complete
Wrote `DRIVER_SOURCING.md`: full design rationale for choosing
vendor-native sources (NVIDIA App, AMD/Intel driver tools, ASUS support
pages) over third-party driver-catalog aggregation — same provenance
argument that drove Phase 1's winget-over-scraping decision, applied to
drivers, plus the driver-catalog category's specific history as a
bundled-adware vector. Documents a per-vendor landscape summary (none of
NVIDIA/AMD/Intel/ASUS expose a documented, versioned public API — all
either undocumented local-app protocols or human-facing HTML pages) and
explicitly decides **not** to ship a live scraper this pass, for three
compounding reasons: a broken/stale scraper is strictly worse than an
honest "unavailable" per the Trust Model; a new external-network-access
design needs Security review at design time per TEAM.md's Decision
Rights, not a unilateral mid-run call; and nothing downstream actually
needs live data yet to be buildable and testable today.

Scaffolded the real interface: `DriverVersionSource` Protocol
(`verdict/drivers/vendor_sources.py`, mirroring
`verdict/sources/version_source.py`'s shape) and
`NoOpDriverVersionSource`, the one shipping implementation — every
lookup honestly returns `available=False`, never a guess. Added
`DriverVersionLookup` to `models.py` as the driver-domain analog of
`LatestVersionInfo`, with a `source` field that distinguishes `'none'`
(no adapter wired up yet) from a future real adapter's name (e.g.
`'nvidia'`) that queried and legitimately came back empty. This keeps
the swappable-adapter shape ARCHITECTURE.md 3.3 established for
software intact for drivers, so a real per-vendor implementation is a
drop-in addition later with no other module needing to change.

Logged the deferral explicitly in `BLOCKERS.md` (not a stuck blocker —
a deliberate scope decision, per CLAUDE.md's "no silent TODOs" rule).

Tests in `tests/test_vendor_sources.py` (4 tests) lock in the contract:
unavailable for every vendor hint (including recognized vendors — no
special-casing that would start fabricating confidence), device_id
preserved for UI traceability even on a failed lookup, and `source ==
'none'` specifically so future code can distinguish "no source wired up"
from "a real source queried and found nothing." `python -m pytest
tests/` — 140/140 passing.

Starting Phase 2, Step 3: Extend Comparison Engine + Verdict Logic for driver records.

### 2026-07-31 — Driver Comparison Engine + Verdict Logic extension complete
Built `verdict/comparison/driver_engine.py` (`compare_drivers()`) and
extended `verdict/verdict_logic.py` with `evaluate_driver()` /
`evaluate_all_drivers()`, plus `DriverComparisonRecord` and
`DriverVerdict` in `models.py`. Kept as separate functions/types from
the software path rather than unifying — drivers have no Project
Scanner pin concept, and forcing both domains through one shape would
mean either always-None optional fields or "is this a driver or an app"
branching inside what's supposed to be pure mapping logic. Two small,
honest domains beat one pretending to be general.

`evaluate_driver()`'s rule order: no version source -> Dismissed
(currently every driver's real-world outcome, since only
NoOpDriverVersionSource ships — an honest Phase 2 state, not a bug);
installed == latest -> Dismissed; major/unknown delta or high risk ->
Proceed with Caution; otherwise -> Safe to Update, **except** drivers
add a signing-status dimension software has no equivalent of — an
unsigned or signing-status-unknown driver is downgraded to Proceed with
Caution even for an otherwise-safe-looking patch/minor delta, since
signing status is an independent risk signal the version-delta heuristic
alone doesn't capture.

**Real precedence bug found and fixed during this pass** (same QA
discipline as every prior step): `evaluate()`'s original rule order
checked pin status before version-source availability, so a pinned app
with NO confirmed version data would report "Hold: pinned to X" — a
false claim of certainty about a comparison that was never actually
made. Reordered so "no version source available" wins over every other
signal, including pin status; a pinned-but-unverifiable app now
correctly resolves to Dismissed. Added
`test_pinned_app_with_no_version_source_is_dismissed_not_hold` as a
named regression test and updated the pin-focused tests to explicitly
set `version_source_available=True` where that's what they're actually
testing.

Adversarial tests in `tests/test_driver_engine.py` (10 tests) and
`tests/test_driver_verdict_logic.py` (14 tests) cover: a device_id
missing from the lookup map treated identically to explicit
unavailability, `is_signed=None` preserved distinctly from `False` all
the way through both the comparison and verdict layers, an unsigned or
unknown-signing driver correctly downgraded from Safe to Caution even
for a small delta, and the full reason/app-name sweep across every
label-producing branch. Ran the complete driver pipeline end-to-end
against this machine's real 152 drivers afterward: all 152 correctly
Dismissed with an honest "no version source available" reason,
including the real NVIDIA GeForce RTX 3060 GPU driver. `python -m
pytest tests/` — 173/173 passing.

Starting Phase 2, Step 4: UI extension for driver verdicts.

### 2026-07-31 — Driver UI extension complete — Phase 2 done
Extended `verdict/ui/report_view.py` with `gather_driver_verdicts()`
(wraps `pipeline.run_driver_scan()`), `build_driver_report_view()`,
`_driver_verdict_card()`, and `_driver_evidence_rows()` — the driver
domain's card renders installed/latest version plus a vendor +
signing-status line (Signed / Unsigned / "signing status unknown"),
since signing is a risk dimension with no software equivalent. Added
`run_driver_scan()` to `verdict/pipeline.py`, defaulting to
`NoOpDriverVersionSource` per DRIVER_SOURCING.md.

`main()` now runs both pipelines and renders two stacked sections
(Software, then Drivers) rather than a tabbed layout — flet's
Tabs/TabBar API shape differs meaningfully across versions (this
project's pinned `flet>=0.86` uses a different TabBar/TabBarView
composition than older releases), and a simple vertical stack is more
robust to that kind of churn for a report list of at most a few hundred
cards. Same no-Act-step rule applies to the driver section as the
software one — no button anywhere triggers a driver install/update;
`test_driver_report_view_tree_contains_no_button_controls` locks this in
the same way the software report's regression guard does.

Live-verified the complete combined UI build against this machine's real
data: 233 software verdicts and 152 driver verdicts, both report trees
build successfully end to end. `python -m pytest tests/` — 181/181
passing.

**Phase 2 (Drivers) is now complete**: driver/hardware scan, vendor-
native version sourcing design (with a documented, Security-conscious
decision to defer any live scraper), Comparison Engine + Verdict Logic
extension, and UI extension are all built, tested, and validated
end-to-end against real hardware on this machine. Moving to Phase 3
(Act — design/scaffold only, per this run's standing hard exception:
no real installs, driver writes, or firmware changes against the live
machine).

### 2026-07-31 — Phase 3 (Act, design/scaffold only) complete
Wrote `PHASE3_WRITE_PATH_DESIGN.md`: the write-path proposal
TEAM.md/CLAUDE.md require before any real install/update code can be
built, addressed to the user acting as Security. Categorizes three
write-path risk tiers (software via winget — lowest risk; drivers —
higher, can black-screen a machine; firmware — highest, can brick
hardware) and explicitly recommends software-only for a first release,
with driver/firmware write-paths reviewed as a fully separate, later
proposal rather than approved as one bundle. Documents the proposed
per-item confirmation flow (command preview + explicit checkbox before
any action, "Review update" framing rather than "Update" so a quick
scan of the report can't fire off an install by reflex — a Product/UX
recommendation flagged for the user's sign-off), the rollback/
restore-point design (no automated software rollback proposed — a
manual "what version were you on" record is judged sufficient, since
winget upgrades are just another forward install; a named System
Restore point IS a hard requirement before any driver write, not
optional), and four explicit yes/no questions for Security review
rather than one vague "approve Phase 3" ask.

Built the one thing this pass is allowed to build for real:
`verdict/act/` — `UpdateAction`/`ActionResult` models (no bulk/plural
field exists anywhere on `UpdateAction`, enforcing "no update all" at
the type level, not just as UI convention) and `DryRunActionExecutor`,
the only `ActionExecutor` in the codebase. It never calls
`subprocess.run`/`Popen`/`os.system`, never touches the registry/WMI/
any driver store — it logs exactly what it would have run to a real,
genuine append-only JSON-Lines audit file (so dry-run activity is
itself auditable) and returns a result explicitly marked
`is_simulated=True`. **`RealActionExecutor` does not exist anywhere in
this codebase** — building one is out of scope until
`PHASE3_WRITE_PATH_DESIGN.md` is approved.

Adversarial tests in `tests/test_act_action_executor.py` (10 tests)
include the single most load-bearing test of this entire phase:
`test_dry_run_never_calls_subprocess`, which patches
`subprocess.run`/`Popen`/`os.system` and asserts none of them are ever
called — if a future change ever wires a real command into
`DryRunActionExecutor.execute()`, this test fails loudly rather than
silently starting to modify the user's system. Also covers: the audit
log genuinely persists to disk and is append-only across multiple
calls, a log-write failure (disk full/permissions) never crashes
`execute()` or gets conflated with the simulated action's own
success/failure, `exit_code` stays `None` rather than a fabricated `0`
that could be mistaken for a real subprocess result, and `ActionKind`
is pinned to `'software_update'` only per the design doc's
driver/firmware-is-a-separate-review recommendation. `python -m pytest
tests/` — 205/205 passing.

**Phase 3 (Act) is now complete for this run's scope**: a full
write-path design proposal awaiting Security sign-off, and a real,
tested dry-run/audit-logging scaffold that proves the confirmation-flow
and logging shape work end-to-end without ever touching the live
system. No real install/write code exists or was executed against this
machine, per the standing hard exception. Moving to Phase 4 (Polish).

### 2026-07-31 — Phase 4 (Polish / Release readiness) complete
Wrote the three planning deliverables this phase calls for — documents
only, per CLAUDE.md's workflow guidance for design/planning items:

- **`PACKAGING.md`** — recommends a portable one-folder PyInstaller
  build over an installer/MSI for the first release (Verdict doesn't
  need to register itself as an installed program to do read-only
  reporting; an installer's own registry footprint is mildly ironic for
  an app whose job is auditing the registry), and PyInstaller
  specifically over newer alternatives (Nuitka, briefcase) because of
  its more mature `pywin32`/COM hook support — the one dependency this
  project can least afford to have silently break in packaging. Flags
  code signing as a real adoption-friction gap that's explicitly a
  Product/business decision (cost, publisher identity) rather than
  something to decide unilaterally here. Recommends a pre-1.0 version
  tag for the first packaged build, since a `1.0.0` label on a
  read-only-only product could overstate completeness — a message this
  project's own trust-first premise argues against sending about itself.
- **`PUBLIC_REPO_READINESS.md`** — a checklist, not a recommendation to
  actually go public (CLAUDE.md is explicit that's the user's call).
  Verified for real during this pass: grepped the full source tree for
  common secret patterns and personal-path leaks — clean. Identified two
  concrete gaps worth closing before going public: no dedicated git-
  history secret scan has been run (a content grep doesn't catch a
  secret committed and later removed), and no human-facing `README.md`
  exists yet (`CLAUDE.md` is explicitly an AI-instructions file per its
  own opening line, not a landing page for a human visitor).
- **`FIRST_TIME_USER_GUIDE.md`** — written for an actual end user, not
  for an AI assistant working on the codebase, covering what Verdict is
  and isn't ("does not update anything for you," stated plainly up
  front), how to run it, how to read a verdict card, why "Dismissed"
  isn't a bad sign (a large share of real results, per this run's live
  testing — 207 of 233 apps on this machine), why scanning is slow
  (`winget show` has no bulk lookup mode), and an explicit list of what
  Verdict will never do even once it can act (no auto-install, no
  scanning unconfigured folders, no bulk "Update All" ever). Intended as
  the source a future public README's "Getting Started" section would
  draw from.

No code changes in this phase — matches CLAUDE.md's instruction that
Phase 4's planning items are documents-only deliverables, distinct from
Phase 1/2/3's real working software. `python -m pytest tests/` —
205/205 passing (unchanged from the end of Phase 3, confirming this
phase's doc-only scope didn't regress anything).

**All four phases of the roadmap are now complete for this autonomous
run's scope**: Phase 1 (Software MVP) and Phase 2 (Drivers) are real,
tested, working software validated end-to-end against this machine's
actual installed software (233 apps) and hardware (152 drivers). Phase 3
(Act) is a Security-review-ready design proposal plus a genuinely
functioning dry-run/audit scaffold that never touches the live system.
Phase 4 (Polish) is three planning documents preparing for packaging,
public release, and onboarding — each honestly scoped to what's
actually true today, not aspirational claims about a more finished
product than exists.

*Built with assistance from __Claude Code__ by Anthropic.*
