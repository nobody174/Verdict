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

Status: **Proposal only. Nothing in this document has been approved.**
No code in this pass performs a real install, driver write, or firmware
change against the live machine — per the standing hard exception
carried into this autonomous run (see PROGRESS.md's run-start note).
Everything described below is either a design decision awaiting
sign-off, or a dry-run/simulated scaffold that never touches the real
system (see `verdict/act/` — Section 6).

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
   trusted as sufficient?

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*
*See also: [ARCHITECTURE.md](./ARCHITECTURE.md) section 5, [TEAM.md](./TEAM.md), [DRIVER_SOURCING.md](./DRIVER_SOURCING.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
