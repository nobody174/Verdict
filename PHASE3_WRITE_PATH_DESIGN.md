<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Phase 3 — Act (Write-Path) Design Proposal

Owned by: Technical Lead / Architect (proposes). **Requires explicit
Security-hat approval from the user before any of this is built for
real** — per TEAM.md's Decision Rights: "Security has veto power over
the Act phase... reviewed at design time, before Engineering builds it,
not only before release."

Status: **Software write-path built and shipped, 2026-08-08.**
`RealActionExecutor` (`verdict/act/action_executor.py`) exists,
implements exactly the approved flow (Section 4) plus the timeout/
verbatim-output requirement (Section 9), and is wired into the UI via
a real "Review update" button on offerable software verdict cards
(`verdict/ui/act_view.py`, `verdict/ui/report_view.py`). Driver/
firmware write-paths remain unapproved and unimplemented, gated behind
a separate future Security review (Section 8, Q3).

---

## 1. Why this document exists before any Act code ships

CLAUDE.md's hard rule is unambiguous: "Phase 1 and Phase 2 have no Act
step, period... that's Phase 3 territory, which per ARCHITECTURE.md
cannot begin until a specific write-path design has been explicitly
approved by the user acting as Security." This document is that
specific design — the artifact TEAM.md's process requires to exist
*before* Engineering writes a single line of real-install code.

Everything past this point is written in the voice of a proposal to be
reviewed, not a decision already made.

## 2. What Verdict would actually be asked to do

Three distinct write-path categories, each with a different risk
profile — treated separately rather than as one generic "update" action:

| Category | Example | Risk profile |
|---|---|---|
| **Software update via winget** | `winget upgrade --id Piriform.CCleaner` | Lowest — winget itself already handles most of the installer mechanics; Verdict's job is choosing *when* to invoke it, not reimplementing an installer. |
| **Driver update** | Installing a new NVIDIA/AMD driver package | Higher — a bad GPU/chipset driver can cause a black screen or boot failure, a materially worse failure mode than a bad software update. |
| **Firmware/BIOS update** | Motherboard/SSD firmware flash | Highest — interruption mid-flash can brick hardware. Per the roadmap this exists in scope ("driver, firmware changes" named explicitly in the run's hard exception), but nothing in this proposal recommends building this first, or perhaps at all without a much higher bar than the other two categories. |

This proposal's concrete recommendation: **build software-update
write-path first, if any, and treat driver/firmware write-paths as a
separate, later Security review** — they are not the same risk category
and should not be approved as a bundle.

## 3. Non-negotiable minimum bar (already established, not new)

Per ARCHITECTURE.md 5 and TEAM.md, these are not proposed — they are
already the stated minimum bar this design must meet or exceed:

- **No bulk "update all."** Every action is a per-item, explicit user
  confirmation. There is no code path anywhere in this proposal that
  acts on more than one item from a single confirmation.
- **Dry-run mode exists and is the default posture during development.**
  Section 6 covers what ships in this pass.
- **Rollback/restore-point support before any driver write.** Section 5.
- **Every write action is logged** (what, when, from what verdict) so a
  user can audit what Verdict did, matching the "technical advisor, not
  blind updater" promise even in the one phase where Verdict does act.

## 4. Proposed write-path flow (software, winget-backed)

```
User views a "Safe to Update" or "Proceed with Caution" verdict card
                        │
                        ▼
     User clicks a per-item "Review update" affordance
     (NOT "Update" — see Section 7's UX framing note)
                        │
                        ▼
        Confirmation dialog shows:
        - exact command that will run (winget upgrade --id X)
        - installed version -> target version
        - the verdict's own reason text, repeated here
        - explicit checkbox: "I understand this will modify my system"
                        │
                        ▼
              User explicitly confirms
                        │
                        ▼
        Pre-action log entry written (what's about to happen)
                        │
                        ▼
        winget upgrade --id X invoked as a subprocess,
        output streamed back to the UI (not hidden)
                        │
                        ▼
        Post-action log entry written (exit code, new version
        detected via a fresh System Scan)
                        │
                        ▼
        UI shows success/failure explicitly — a failed update
        must never be silently swallowed or shown as if it
        succeeded (Trust Model, unchanged in Phase 3)
```

Nothing here is implemented as a real subprocess call in this pass —
`verdict/act/dry_run.py` (Section 6) implements this exact flow with the
final "invoke winget upgrade" step replaced by a simulated/logged
no-op, specifically so the flow, confirmation UX, and logging can be
built and tested for real without the one step that requires Security
sign-off.

## 5. Rollback / restore-point support — design only, not built

**Software (winget) path:** winget has no built-in "rollback" primitive.
The realistic design is: before invoking `winget upgrade`, snapshot the
current `DisplayVersion` and `InstallLocation` from the registry (data
Verdict's System Scanner already collects), and offer a documented
manual path ("reinstall version X via winget install --id Y --version
X") if the user reports a problem — not an automated one-click revert,
which would itself be a second write-path action needing its own review.
Proposed for approval as: **no automated rollback for software updates
in the first Act release; a manual "what version were you on" record is
sufficient, given winget upgrades are themselves usually just another
forward install.**

**Driver path:** Windows' own System Restore / Driver Rollback
(`pnputil /restore-point`, or the Device Manager "roll back driver"
mechanism) is the existing, already-trusted OS primitive for this — the
proposal is that Verdict creates a named System Restore point
immediately before any driver write (`Checkpoint-Computer` /
equivalent), and does **not** attempt to reimplement rollback logic
itself. This is explicitly a **hard requirement, not optional,** before
any driver write-path ships, per ARCHITECTURE.md 5's stated minimum bar
— no driver write code should be written until this restore-point step
is implemented and its own dry-run tested.

Neither of these is implemented in this pass — this section is the
design Security would need to approve before Engineering builds either.

## 6. What's actually built in this pass: dry-run scaffold

`verdict/act/` (new package) implements the confirmation-flow and
logging shape from Section 4 end-to-end, with the actual system-modifying
step replaced by a `DryRunActionExecutor` that:

- Never calls `subprocess.run` with an install/upgrade command.
- Never writes to the registry, WMI, or any driver store.
- Logs exactly what it *would* have run (the literal command line) to
  both an in-memory record (for the UI/tests) and — real behavior — an
  actual append-only local log file, so dry-run activity itself is
  auditable.
- Returns a result shape identical to what a real executor would return
  (success/failure, exit code, "new version" placeholder), so the UI
  layer and confirmation flow can be built and tested against the real
  interface today, with a live executor as a drop-in replacement later
  — same swappable-adapter principle used everywhere else in this
  project (VersionSource, DriverVersionSource).

See `verdict/act/README.md` (module-level docstring) for the concrete
interface. **`RealActionExecutor` does not exist in this codebase.**
Building it is explicitly out of scope until this document is approved.

## 7. UX framing note (Product/Design hat)

Per TEAM.md, Product UX owns wording. One framing recommendation worth
flagging to the user/Product-Owner explicitly before Phase 3 UX work
begins: the confirmation affordance should say "Review update," not
"Update," as its label — the click that opens the confirmation dialog
should not itself read as the action-triggering click, so a user
scanning the report quickly doesn't fire off an install by reflex. This
is a recommendation, not a decision — Product should weigh in.

## 8. Explicit open questions for Security review

These are the specific yes/no decisions this proposal is asking for,
rather than bundling them into "approve Phase 3" as one vague ask:

1. Is per-item `winget upgrade` (no bulk) an acceptable software
   write-path to build for real, with the confirmation flow in Section 4?
2. Is "no automated rollback, manual version record only" an acceptable
   answer for software updates specifically (Section 5)?
3. Should driver/firmware write-paths be reviewed as a fully separate,
   later proposal rather than approved alongside software updates? (This
   document's recommendation: yes.)
4. Does the restore-point-before-driver-write requirement in Section 5
   need anything beyond `pnputil`/System Restore, or is that primitive
   trusted as sufficient? — **Not answered in this pass**, since Q3 was
   approved (driver/firmware deferred to its own future review); this
   question is only live once that separate review happens.

---

## 9. Security sign-off — 2026-08-08

The user, acting as Security per TEAM.md's Decision Rights, reviewed
this proposal and answered the Section 8 questions as follows:

- **Q1 — approved.** Per-item `winget upgrade --id X` (no bulk, full
  confirmation dialog showing the exact command before it runs, per
  Section 4) is approved as a real write-path.
- **Q2 — approved.** "No automated rollback for software updates —
  record the pre-update version, offer a manual `winget install --id Y
  --version X` reinstall command if something goes wrong" is accepted
  as-is (Section 5), on the reasoning that winget itself performs the
  actual install and a bad forward-install is usually just another
  forward install, not a scenario needing Verdict to reimplement
  rollback logic.
- **Q3 — approved.** Driver and firmware write-paths are explicitly
  **not** approved by this sign-off and remain gated behind a fully
  separate, later Security review — see `DRIVER_SOURCING.md` and
  Section 2's risk-tiering table. Nothing in this approval extends to
  those categories.
- **Q4 — not answered**, correctly out of scope given Q3 (see Section
  8's note).

**One additional hard requirement attached to this approval, raised
during Security review and not originally spelled out in Section 4's
flow**: the real executor must set an explicit timeout on the
`winget upgrade` subprocess call (winget has no default timeout of its
own), and on any failure — timeout, non-zero exit, or unclear output —
the UI must show winget's raw output verbatim, never a generic
"update failed" message. This is a Trust Model requirement (never
present less information than is actually available), not optional
polish, and is a precondition of this approval, not a nice-to-have for
`RealActionExecutor`'s implementation.

**What this sign-off unblocked, and what was built from it (same
day, 2026-08-08)**: `RealActionExecutor` for the `software_update`
action kind, implementing exactly the flow in Section 4 plus the
timeout/failure-output requirement above —
`verdict/act/action_executor.py`. It refuses (raises
`UnapprovedActionKindError`, never silently attempts) any
`ActionKind` other than `software_update`, since `ActionKind` is
currently a closed `Literal["software_update"]` — this is defensive
against a future widening of that type without a matching Security
sign-off recorded the same way this section was.

**Real fix made during implementation, not anticipated by the
original proposal**: `confirmation_flow.py`'s `command_preview` only
included `--id`/`--exact`, which would hang on an interactive
license-agreement prompt for a real `winget upgrade` call — confirmed
via `winget upgrade --help` that `--disable-interactivity`,
`--accept-package-agreements`, and `--accept-source-agreements` are
required for a genuinely unattended call. The confirmation dialog now
shows (and the real executor runs) the complete command including
these flags — Section 4's "exact command" requirement is upheld
literally: what's shown is what runs, byte for byte. (Updated
2026-08-08 during the hardening gauntlet — see the new section below —
both `command_preview` and the real subprocess argv are now built from
one shared function, `verdict.act.models.build_winget_upgrade_command_tokens`,
rather than independently formatted and compared after the fact.)

**UI**: `verdict/ui/act_view.py`'s `request_update()` implements
Section 4's flow end to end — confirmation dialog with the command
shown verbatim, then (only on explicit confirm) an async-safe
execution via `page.run_task()` (same pattern
`verdict/ui/progress_view.py` established for the scan pipeline, so a
long-running `winget upgrade` call never freezes the desktop window's
render surface), then an honest result dialog showing exit code and
winget's raw output — a failed update is never presented as if it
succeeded. `is_update_offerable()` gates which cards even show the
button — only "Safe to Update"/"Proceed with Caution" verdicts with a
real `winget_id`, mirroring `confirmation_flow.py`'s own eligibility
check exactly. Wired into `verdict/ui/report_view.py`'s `_verdict_card`
as an opt-in: `build_report_view()` only renders a button when both
`page` and `on_action_finished` are explicitly supplied by the caller
— the default (no-page) call shape still renders the exact pre-Phase-3
read-only report, locked in by `test_report_view.py`.

This sign-off does **not** extend to any driver- or firmware-kind
action, and does not authorize adding new `ActionKind` values for
those categories without a separate review recorded the same way.

## 10. Hardening gauntlet findings — 2026-08-08

A full pre-release hardening pass (Project Reviewer, then a dedicated
Security Auditor pass) reviewed this write-path independently after
the Section 9 sign-off. No Critical or High findings — the per-item
enforcement, timeout, and failure-honesty guarantees all held under
direct code reading. Findings closed the same day:

- **Missing confirmation checkbox** — Section 4's approved flow
  specifies an explicit "I understand this will modify my system"
  checkbox; this had never actually been built. Fixed:
  `act_view.py`'s Confirm button now starts disabled and only enables
  once the checkbox is checked.
- **Command built/compared as independent strings** — `confirmation_flow.py`
  and `action_executor.py` each formatted the same command separately,
  only checked for agreement after the fact. Fixed: extracted
  `build_winget_upgrade_command_tokens()` in `verdict/act/models.py`,
  the single shared source of truth both call sites now use.
- **`winget_id` had no defensive sanitization before reaching a real
  subprocess call** (Security Auditor finding) — confirmed NOT an
  exploitable injection path (`winget_id` originates from local
  `winget list` output, never network/user input, and `subprocess.run`
  is always called with a list argv and `shell=False`), but
  `build_winget_upgrade_command_tokens()` now rejects any `winget_id`
  containing a control character regardless, as cheap defensive
  insurance against a bizarrely-formatted winget row.
- **`CREATE_NO_WINDOW` + a hypothetical interactive third-party
  installer** (Security Auditor finding, documented not fixed): a
  child installer winget invokes under the hood could theoretically
  still need to show its own UI, which `--disable-interactivity` (a
  winget-only flag) doesn't suppress. Under `CREATE_NO_WINDOW` this
  would hang silently until the 600s timeout fires rather than erroring
  immediately — already bounded and always surfaced honestly via the
  existing timeout-handling path, just documented explicitly
  (`action_executor.py`'s `_run_winget_upgrade`) so a future "the
  update button froze" report doesn't require rediscovering this.
- **The control-character check above was itself incomplete** (Devil's
  Advocate finding) — missed DEL, RTL override, zero-width space,
  non-breaking space, and Unicode line separator across three
  iterations of blocklist-style fixes. Fixed by replacing it with an
  allowlist of known-safe characters, plus a length bound
  (`_MAX_WINGET_ID_LENGTH = 256`) closing a DoS-shaped gap where an
  implausibly long string was previously accepted unbounded.
- **Stale-closure risk in the software report's re-verify flow**
  (Devil's Advocate finding) — `report_view.py`'s `description_length`
  was captured once and closed over across re-renders, so a mid-session
  Settings change wouldn't take effect until the next full scan. Fixed
  by re-reading `app_settings_holder[0].description_length` inside
  `render_report` on every render.

Full audit reports are not committed as separate files — see
`CHANGELOG.md`'s 2026-08-08 hardening-gauntlet entries for the
complete findings and fixes record.

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*
*See also: [ARCHITECTURE.md](./ARCHITECTURE.md) section 5, [TEAM.md](./TEAM.md), [DRIVER_SOURCING.md](./DRIVER_SOURCING.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
