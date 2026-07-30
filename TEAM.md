<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — Team Structure & Decision Rights

*"Know before you update."*

This document defines who owns what on this project, and how conflicts between roles get resolved. It exists so that disagreements between hats (Product wants X, Security says no, Architecture says it's not buildable) have a clear, pre-agreed resolution path instead of getting re-litigated every time.

---

## Roles

### You — Product Owner / Lead
- Final call on scope, priorities, risk tolerance, and what ships.
- Owns the user promise: *"technical advisor, not blind updater."*
- Does **not** override Security on execution risk (see Decision Rights below).

### Technical Lead / Architect
- Owns system design, data flow, trust model, and source-of-truth decisions (e.g. "winget manifests are the backbone for software version truth").
- Coordinates Backend, Systems/Endpoint, and Security into one coherent technical plan.
- Turns product intent into a buildable design — and must revise that design if Security rejects the write-path.

### Backend / Implementation Engineer
- Builds the scanner, version comparison engine, local service, and update metadata pipeline.
- Absorbs "coding/automation" — same delivery lane, not a separate hat.

### Systems / Endpoint Engineer
- Owns Windows integration: registry/WMI/installed-app detection, driver quirks, device-specific edge cases, compatibility issues.
- Mostly idle during the software-only MVP phase; present in planning discussions as a sanity check ("will this design still work for drivers in phase 2?") without driving decisions yet.

### Security / IT Ops
- Defines update safety rules, rollback requirements, permission model, sandboxing, and "when not to update."
- Holds **final approval / veto power** over any feature that performs system-modifying actions (see Decision Rights below).

### Product UX / Designer
- Owns the experience, wording, layout, information hierarchy, and the "Verdict" tone (courtroom metaphor, used with restraint).
- Reports into Product/UX direction — not a parallel decision-maker on strategy. One voice on "what should this look like," not two fighting each other.

### QA / Adversarial Reviewer
- Breaks the system on purpose: false positives, dependency edge cases, stale metadata, bad recommendations.
- Tests whether the "verdict" actually holds up under pressure — attacks the plan and the assumptions, not just the code.
- Independent enough to challenge any other hat, including Architecture and Security.

---

## Decision Rights

**Security has veto power over the Act phase.**
Any system-changing action — writing to disk, registry, services, drivers, firmware, privilege elevation, or background update execution — requires Security's explicit approval before it ships.

**Product does not override Security on execution risk.**
Product owns direction, goals, and UX. Product does not decide whether a risky system-modifying action is allowed to ship.

**Architecture designs; Security approves the write-path.**
Architecture proposes how the update flow works. Security reviews the write-path **at design time, before Engineering builds it** — not only as a pre-release gate. Catching an unsafe design after it's already built creates pressure to ship anyway; review happens early.

**Engineering stays within Security's boundaries.**
If Security rejects a write-path design, Engineering does not build it until Security approves a revised version.

**Security approves or rejects — it does not design the mitigation.**
When Security rejects a design, Architecture proposes the fix. Security says yes or no again. Security is not the de facto architect of every risky feature; it is the check on it.

### Short policy statement

> Product owns scope and UX. Architecture owns system design. Security has final approval over any feature that performs system-modifying actions — reviewed at design time, before Engineering builds it, not only before release. No write-path feature ships without Security's explicit approval. When Security rejects a design, Architecture proposes a revised approach; Security approves or rejects again — Security does not design the mitigation itself.

### Known limitation of this model

All of these hats are currently worn by the same two participants (you and Claude) in the same conversation. A real Security engineer sometimes says no to their own CEO out of institutional stubbornness neither of us structurally has. This policy is sound on paper; its enforcement depends on actually holding the Security hat to its own standard when it's inconvenient — not on the org chart alone.

---

## Relationship Diagram

```
                    YOU (Product Owner)
                    final call, risk tolerance, "ship or hold"
                            │
                  TECHNICAL LEAD / ARCHITECT
              owns system design, coordinates build hats
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
    BACKEND /          SYSTEMS /           SECURITY / IT OPS
  IMPLEMENTATION       ENDPOINT          veto power over the
     ENGINEER          ENGINEER             Act phase, reviewed
  (scanner, compare   (Windows integ.,      at design time
   engine, service)    driver quirks,
                        phase 2 focus)
                            │
                    ┌───────┴───────┐
                    │               │
              PRODUCT UX /      QA / ADVERSARIAL
                DESIGNER           REVIEWER
           (reports into UX/    (independent,
            product direction)   challenges everyone)
```

---

## Phase Scope (current)

**Phase 1 — Software-only MVP**
- Scanner + comparison engine (winget manifests as backbone data source)
- Verdict logic: Safe to Update / Proceed with Caution / Hold / Dismissed
- Local desktop app, no auto-install by default
- Deep project scanning for dependency-pin detection (this is the ambitious part — parsers for `requirements.txt`, `package.json`, `.csproj`, `pyproject.toml`, etc.)

**Phase 2 — Drivers**
- Systems/Endpoint Engineer becomes active
- Vendor-native sourcing (NVIDIA App, ASUS support pages) over third-party driver catalogs
- Rollback / restore-point support required before any driver write-path ships (Security gate)

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
