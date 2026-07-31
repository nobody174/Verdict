<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — Visual Design Direction

Owned by: Product UX / Designer (per TEAM.md). Locked reference for the
Flet theme implementation — supersedes default Flet styling used in the
first working build.

**Reference image:** [`mockups/Verdict_Main.png`](./mockups/Verdict_Main.png)
is the locked layout + palette target for the whole app, including the
verdict card (which gets re-themed to match this palette rather than
following `mockups/card.png`'s different muted-teal palette — decided
explicitly in favor of a single coherent direction rather than mixing
two AI-generated mockups' color schemes).

`mockups/Main.png` was considered and rejected — same rough layout idea,
but weaker logo treatment and, notably, the AI generator hallucinated
garbled spec text ("Cvri-Core CPU," "GeForet 5000," "Windows 11
Prantier"). **General rule for working from these mockups going forward:
any text/values in an AI-generated mockup are placeholder noise, never
real signal — only layout, spacing, color, and iconography should be
treated as intentional design direction.**

---

## Palette

- Background: near-black (`#0A0E14`-ish — sample exact value from the
  reference image when implementing, don't eyeball a new one)
- Accent: bright blue (the shield icon / button border / active-state color)
- Text: white (headings), muted gray-blue (secondary/body text)
- Status colors (for verdict badges, not yet shown in Verdict_Main but
  established in card.png and UX_SPEC.md 4): green (Safe to Update),
  yellow/amber (Proceed with Caution), red (Hold), gray (Dismissed)

## Layout (front page)

Matches `Verdict_Main.png` structure exactly:

1. Custom title bar: shield-checkmark logo + "Verdict" wordmark (top-left), window controls (top-right)
2. Centered hero: large shield-checkmark icon, "Verdict" wordmark (large), tagline "Know before you update." beneath
3. "This Computer" info card: icon-label-value rows (Device, CPU, RAM, GPU, Storage, OS), subtle row dividers
4. Two primary buttons, side by side, visually heavier (bordered/filled, larger text, icon + subtitle): Scan Software, Scan Drivers
5. Three secondary buttons, side by side, visually lighter (flatter, smaller): Settings, Startup Manager, About

## Verdict card (re-themed from card.png's layout onto Verdict_Main's palette)

Layout structure to keep from `card.png`: icon-left / name+description-center / status-badge-right header row, version-comparison row beneath (`old → new`), reason text row at the bottom. Recolor entirely to the blue-on-near-black palette rather than card.png's teal.

## Explicitly not carried over from the mockups

- The decorative sparkle/star icon (bottom-right in `Main.png` and `card.png`) — an AI-generator flourish, not a requested UI element. Do not implement.
- Any specific spec values/text baked into the mockup images — layout only, never literal copy.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*
*See also: [UX_SPEC.md](../UX_SPEC.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
