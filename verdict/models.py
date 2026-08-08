#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

BreakingChangeRisk = Literal["unknown", "low", "medium", "high"]
"""Per ARCHITECTURE.md 3.4 — Phase 1 rules are conservative/simple; richer
changelog analysis is a later enrichment, not a Phase 1 blocker. 'unknown'
is a first-class value, not an absence — the Trust Model requires it be
visible rather than defaulted away."""

UpdateDelta = Literal["none", "patch", "minor", "major", "unknown"]
"""Size of the gap between installed and latest version, per a semver-style
comparison. 'unknown' covers non-parseable version strings or a missing
version source — never guessed at."""

VerdictLabel = Literal["Safe to Update", "Proceed with Caution", "Hold", "Dismissed"]
"""The four-way product-level verdict, per ARCHITECTURE.md 3.5 / TEAM.md.
Fixed set — Phase 1 is rules-based, no ML/inference, so this is exactly
these four strings and nothing else."""

SoftwareCategory = Literal[
    "Games", "Development Tools", "Utilities", "System Components", "Productivity", "Uncategorized"
]
"""Purpose-based software categories, per UX_SPEC.md 1 and 3. 'Uncategorized'
is a first-class value, not an error state — the categorizer heuristic is
expected to miss apps it has no signal for, and an honest 'we don't know'
beats a confident wrong guess (same Trust Model principle as everywhere
else in this project). 'System Components' (added after real-machine QA
found ~35+ vendor hardware/driver background entries — NVIDIA containers,
AMD chipset drivers, ASUS HAL utilities — being force-fit into Utilities)
is for background vendor/hardware plumbing specifically: things a user
never opens directly, as distinct from Utilities' user-facing tools."""

DriverCategory = Literal[
    "Display", "Network", "Audio", "Chipset", "Storage", "Input", "Other"
]
"""Hardware-class categories for drivers, per UX_SPEC.md 1. Unlike
SoftwareCategory, this is not fuzzy — a driver's hardware class is a much
more literal classification than an app's 'purpose', so there is no
'Uncategorized' here; unrecognized classes fall into 'Other' rather than
an unknown state, since every driver DOES belong to some hardware class
even when our heuristic can't name it precisely."""


@dataclass(frozen=True, slots=True)
class InstalledApp:
    """One application detected on the system by the System Scanner.

    Per ARCHITECTURE.md 3.1 — sourced from the Windows registry Uninstall
    keys, optionally cross-referenced with a matching winget package id.
    """

    name: str
    installed_version: str | None
    install_path: str | None
    display_icon: str | None
    """Raw value of the registry's DisplayIcon field, e.g.
    'C:\\...\\app.exe' or 'C:\\...\\app.exe,0' or a standalone .ico path.
    Installers populate this specifically so Control Panel/uninstall UIs
    can show the right icon — a more reliable icon signal than guessing
    from install_path, when present (UX_SPEC.md 4.0)."""
    winget_id: str | None
    publisher: str | None
    registry_hive: str
    """Which registry view this entry came from, e.g. 'HKLM64' or 'HKLM32'.
    Kept for debugging duplicate/conflicting entries across views."""


@dataclass(frozen=True, slots=True)
class LatestVersionInfo:
    """Result of a Version Source Adapter lookup for one winget package id.

    Per the Trust Model (ARCHITECTURE.md 4), "unknown" must be an explicit,
    visible state — never a silent guess. ``available`` distinguishes
    "we checked and there's nothing newer" (available=True, latest_version
    == installed) from "we could not determine this" (available=False).
    When available is False, latest_version is always None and callers
    must not present any confidence about update status.
    """

    winget_id: str
    latest_version: str | None
    available: bool
    """False means the lookup failed or returned no usable data — e.g.
    winget errored, timed out, the id wasn't found, or output couldn't be
    parsed. Never treat available=False the same as 'up to date'."""
    source: str
    """Which adapter produced this, e.g. 'winget'. Lets the UI/Comparison
    Engine attribute the data and lets future multi-source blending trace
    provenance."""


@dataclass(frozen=True, slots=True)
class PinMatch:
    """One DependencyPin that constrains a specific InstalledApp, as
    determined by the Comparison Engine's name-matching. Kept distinct
    from DependencyPin itself so the raw scan output (Project Scanner)
    stays uninterpreted, and any matching judgment lives in the
    Comparison Engine per ARCHITECTURE.md 3.4's pure-logic boundary."""

    constraint: str
    manifest_path: str
    manifest_kind: str


@dataclass(frozen=True, slots=True)
class ComparisonRecord:
    """Per-app output of the Comparison Engine — ARCHITECTURE.md 3.4.

    Pure data: produced by combining a System Scan entry, zero or more
    matching Project Scan pins, and a Version Source lookup. Carries no
    verdict of its own — Verdict Logic (verdict/verdict_logic.py) reads
    this to produce the four-way label + reason string. Every field here
    must be honest about uncertainty — if this record lies (e.g. claims a
    known `latest_version` when the source was actually unavailable),
    false confidence propagates to everything downstream. See Trust
    Model, ARCHITECTURE.md 4.
    """

    name: str
    installed_version: str | None
    install_path: str | None
    display_icon: str | None
    """Both carried forward from InstalledApp so the UI layer can extract
    the app's own icon (UX_SPEC.md 4.0) without a second System Scan
    lookup."""
    winget_id: str | None
    latest_version: str | None
    version_source_available: bool
    """False means no Version Source could confirm a latest version for
    this app (unmatched winget id, source unreachable, etc.) — per the
    Trust Model, this must never be treated as 'up to date' downstream."""
    is_pinned: bool
    pin_matches: tuple[PinMatch, ...]
    """Every pin found across all configured projects that names this
    dependency — deliberately plural. Per ARCHITECTURE.md 4's QA edge
    case, two projects may pin the same dependency to conflicting
    constraints; both are preserved here rather than one being chosen."""
    has_conflicting_pins: bool
    """True when pin_matches contains more than one distinct constraint
    string. Verdict Logic surfaces this explicitly rather than silently
    picking a 'winning' pin."""
    breaking_change_risk: BreakingChangeRisk
    """Phase 1 uses only the simple major-version-delta heuristic in
    ARCHITECTURE.md 3.5 — never fabricated confidence beyond what that
    heuristic can actually support. 'unknown' whenever versions can't be
    parsed or the source is unavailable."""
    update_delta: UpdateDelta
    """'unknown' covers non-semver-parseable version strings or a missing
    version source — never guessed at from a malformed string."""


@dataclass(frozen=True, slots=True)
class InstalledDriver:
    """One hardware driver detected on the system — Phase 2,
    ARCHITECTURE.md 5 ("Driver/hardware scanning via PnP/WMI").

    Sourced from WMI's Win32_PnPSignedDriver class, the same source
    Windows' own Device Manager and driver-update tooling read from —
    chosen over raw PnP enumeration APIs because it already carries
    DriverVersion/DriverDate/manufacturer as first-class fields rather
    than requiring separate registry lookups per device.

    Mirrors InstalledApp's shape and role deliberately: this is the
    driver-domain equivalent of "what's installed," feeding the same
    Comparison Engine + Verdict Logic pipeline (extended for drivers) as
    InstalledApp does for software.
    """

    device_name: str
    driver_version: str | None
    manufacturer: str | None
    device_id: str
    """WMI's DeviceID (a PNP hardware ID string) — the closest thing to a
    stable identity for a piece of hardware. Used for de-duplication and
    as the join key toward a future vendor-source lookup, analogous to
    winget_id for InstalledApp."""
    driver_date: str | None
    """Raw WMI date string (format: YYYYMMDDHHMMSS.ffffff+UUU) — kept
    unparsed here, same "don't reinterpret ecosystem-specific formats
    upstream of where they're needed" principle as DependencyPin's raw
    constraint string. A future consumer that needs a real datetime
    parses it explicitly rather than this model silently guessing at
    a format WMI doesn't strictly guarantee across driver publishers."""
    is_signed: bool | None
    """None when WMI didn't report a value — distinct from False. Per
    the Trust Model, unknown signing status must not be conflated with
    'confirmed unsigned.'"""
    vendor_hint: str
    """Coarse, deliberately conservative classification used to decide
    which vendor-native source (Phase 2 design, not yet implemented) a
    driver record WOULD map to — e.g. 'nvidia', 'amd', 'intel', 'asus',
    'unknown'. Derived from manufacturer/device_name substring matching;
    'unknown' is the honest default when the heuristic doesn't recognize
    the string, never a guess dressed up as a match."""


@dataclass(frozen=True, slots=True)
class DriverVersionLookup:
    """Result of a Driver Version Source lookup for one installed driver —
    Phase 2, the driver-domain analog of LatestVersionInfo.

    Same Trust Model discipline: ``available=False`` means no confirmed
    latest version, and callers must never treat that as 'up to date' or
    silently drop the driver from a report. See
    verdict/drivers/vendor_sources.py.
    """

    device_id: str
    latest_version: str | None
    available: bool
    source: str
    """Which adapter produced this, e.g. 'nvidia', 'none'. 'none' marks
    NoOpDriverVersionSource's results specifically, distinguishing "no
    vendor source has been wired up yet" from a real source that queried
    and came back empty."""


@dataclass(frozen=True, slots=True)
class DriverComparisonRecord:
    """Per-driver output of the Comparison Engine's driver extension —
    Phase 2, driver-domain analog of ComparisonRecord.

    Deliberately simpler than ComparisonRecord: drivers have no Project
    Scanner pin concept (no manifest file ever pins a driver version),
    so there is no is_pinned/pin_matches equivalent here. Everything
    else mirrors ComparisonRecord's honesty requirements exactly — a
    version_source_available=False record must never imply confidence
    about update status.
    """

    device_name: str
    device_id: str
    manufacturer: str | None
    vendor_hint: str
    installed_version: str | None
    latest_version: str | None
    version_source_available: bool
    """False means no DriverVersionSource could confirm a latest version
    — currently always False for every driver, since only
    NoOpDriverVersionSource ships in this pass (see DRIVER_SOURCING.md).
    This must never be treated as 'up to date' downstream."""
    is_signed: bool | None
    breaking_change_risk: BreakingChangeRisk
    update_delta: UpdateDelta


@dataclass(frozen=True, slots=True)
class DriverVerdict:
    """Output of the Verdict Logic's driver extension for one driver —
    Phase 2 analog of Verdict.

    Same mandatory-reason discipline as Verdict — no code path in
    verdict_logic.py's driver extension constructs one of these without
    a non-empty, plain-English reason.
    """

    device_name: str
    label: VerdictLabel
    reason: str
    comparison: DriverComparisonRecord


@dataclass(frozen=True, slots=True)
class Verdict:
    """Output of the Verdict Logic for one app — ARCHITECTURE.md 3.5.

    ``reason`` is mandatory and non-negotiable per the product promise
    ("technical advisor, not blind updater") — CLAUDE.md is explicit that
    a label with no plain-English reason is an incomplete implementation,
    not a stylistic nicety. There is no code path in verdict_logic.py
    that constructs a Verdict without one.
    """

    app_name: str
    label: VerdictLabel
    reason: str
    """Plain-English explanation a non-technical user can read and trust,
    e.g. "Held back: pinned to ==2.28.0 by projA/requirements.txt" or
    "No version source available for this app — install status unknown
    beyond what's currently installed." Never empty."""
    description: DescriptionResult
    """The 'what is this for' one-line description — UX_SPEC.md 4 item
    3/4.1. Attached by pipeline.py's run_full_scan AFTER evaluate_all
    (never inside verdict_logic.py itself), since resolving it is real
    I/O (a winget lookup, cached) and verdict_logic.py's evaluate/
    evaluate_all must stay pure per ARCHITECTURE.md 3.5 — same reasoning
    that already keeps the Comparison Engine I/O-free. Always set to a
    real DescriptionResult, never omitted — an unresolved description is
    DescriptionResult(text=None, source="unavailable"), not a missing
    field, so the UI never has to special-case "this verdict predates
    the description feature."""
    comparison: ComparisonRecord
    """The full ComparisonRecord this verdict was derived from, kept
    attached so the UI can show supporting detail (installed/latest
    versions, pin manifest paths, etc.) alongside the verdict without a
    second lookup."""


@dataclass(frozen=True, slots=True)
class DependencyPin:
    """One version constraint discovered by the Project Scanner —
    ARCHITECTURE.md 3.2.

    Represents "Project X pins dependency Y to constraint Z", sourced from
    a specific manifest file in a folder the user explicitly configured.
    Never produced via auto-discovery — see TEAM.md's Security-mandated
    constraint on the Project Scanner.
    """

    dependency_name: str
    constraint: str
    """Raw constraint string as found in the manifest, e.g. '>=3.10,<3.13'
    or '^18.2.0'. Intentionally not parsed into a structured version range
    for Phase 1 — the Comparison Engine only needs to know a pin exists and
    display it verbatim; that's more trustworthy than silently reinterpreting
    ecosystem-specific range syntax."""
    manifest_path: str
    """Absolute path to the manifest file this pin was read from."""
    manifest_kind: str
    """e.g. 'requirements.txt', 'pyproject.toml', 'package.json',
    '.csproj', 'Gemfile', 'Pipfile'."""


@dataclass(frozen=True, slots=True)
class SystemSummary:
    """The 'This Computer' TL:DR panel's data — UX_SPEC.md 2.1.

    Every field is Optional and independently nullable: a query source
    failing (WMI unavailable, a permission issue, an unexpected hardware
    configuration) must degrade that one field to an explicit 'unknown'
    display, never silently omit the whole panel or fabricate a value.
    Same Trust Model discipline as every other model in this file
    (ARCHITECTURE.md 4).

    Deliberately excludes Device ID (PNP hardware ID string) and Windows
    Product ID/license key — considered and explicitly rejected per
    UX_SPEC.md 2.1: neither is meaningful to a human reading a dashboard,
    and a license key is security-sensitive enough that casually
    displaying it isn't warranted.
    """

    device_name: str | None
    cpu_model: str | None
    ram_total_gb: float | None
    ram_used_gb: float | None
    gpu_model: str | None
    storage_model: str | None
    storage_free_gb: float | None
    storage_total_gb: float | None
    os_version: str | None
    os_build: str | None


@dataclass(frozen=True, slots=True)
class WingetMetadata:
    """Extra fields from `winget show` beyond Version — UX_SPEC.md 4.1's
    online-lookup category/description tier (verdict/enrichment/
    winget_metadata.py). Real, vendor-authored data from the same
    hash-pinned, PR-reviewed winget manifest repo already trusted for
    version data (ARCHITECTURE.md 4) — not a scrape, not a guess.
    """

    publisher: str | None
    description: str | None
    """winget's own `Description:` field — vendor-authored prose,
    confirmed present and substantive for real packages during manual
    verification (e.g. Piriform.CCleaner, Discord.Discord)."""
    tags: tuple[str, ...]
    """winget's `Tags:` field, split into individual values. Frequently
    empty in practice (confirmed empty for Discord.Discord during manual
    verification) — callers must treat an empty tuple as 'no signal',
    not as 'confirmed no tags apply'."""
    moniker: str | None


@dataclass(frozen=True, slots=True)
class DescriptionResult:
    """The 'what is this for' one-line description shown on a verdict
    card (UX_SPEC.md 4 item 3, 4.1), always paired with an explicit
    source label — an AI-identified or web-sourced description must
    never be presented with the same visual confidence as a verified
    vendor-authored one (ARCHITECTURE.md 4's Trust Model, applied here
    to a new data source rather than to version data)."""

    text: str | None
    source: Literal["winget", "ai", "unavailable"]
    """'unavailable' pairs with text=None — every other source pairs
    with real, non-empty text. No source value means 'guessed' without
    the UI being able to say so; every description-producing code path
    must set this honestly."""


StartupEntrySource = Literal["registry_run", "registry_run_once", "startup_folder", "task_scheduler"]
"""Where a startup entry was discovered — UX_SPEC.md 5. Kept distinct
from a generic 'registry'/'file' label since the disable action differs
per source (verdict/startup/executor.py), and the UI shows the source
as a small icon/label so a user understands why an entry runs at
startup at all."""


@dataclass(frozen=True, slots=True)
class StartupEntry:
    """One item in the Windows startup sequence — UX_SPEC.md 5.
    Registry Run/RunOnce keys, Startup folder shortcuts, and Task
    Scheduler boot/logon-triggered tasks are all represented uniformly
    here even though their underlying read/write mechanics differ
    entirely (see verdict/startup/scanner.py and executor.py) — the UI
    and description lookup only need this common shape.
    """

    name: str
    source: StartupEntrySource
    command_or_path: str
    """The command line (registry entries) or file path (Startup
    folder / Task Scheduler action) this entry would run — shown
    verbatim in the UI, never summarized, so a user can verify for
    themselves what an entry actually does."""
    publisher: str | None
    enabled: bool
    """Registry/Startup-folder entries: reflects whether a prior
    Verdict-applied disable is currently in effect. Task Scheduler
    entries: reflects the task's own Enabled property directly."""
    registry_hive: str | None = None
    """Hive label (e.g. 'HKLM64') for registry_run/registry_run_once
    sources — None for the other two sources."""
    registry_key_path: str | None = None
    """Full key path + value name for registry sources — the identity
    needed by executor.py to actually toggle this specific entry."""
    file_path: str | None = None
    """Absolute path to the shortcut/exe for startup_folder sources —
    None for the other two sources."""
    task_path: str | None = None
    """Task Scheduler's own task path (e.g. '\\Microsoft\\Edge\\EdgeUpdateTaskMachineCore')
    for task_scheduler sources — None for the other two sources."""


@dataclass(frozen=True, slots=True)
class StartupDescription:
    """Editorial text for a StartupEntry, from the curated table in
    verdict/startup/known_entries.py — UX_SPEC.md 5's 'what it is' +
    'why commonly kept vs. safe to disable' requirement. No 'source'
    field like DescriptionResult: unlike winget/SteamGridDB data, this
    is 100% hand-authored, so there's no lower-trust source to visually
    distinguish from a higher-trust one — see that module's docstring
    for the research standard entries must meet before being added."""

    what_it_is: str
    editorial_note: str


# Built with assistance from Claude Code by Anthropic.
