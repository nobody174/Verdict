<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — Backlog

Things we've decided are worth doing, or worth revisiting, but not right
now. Not a roadmap, not prioritized — just a place so a real idea or a
known gap doesn't get lost between sessions. When something here becomes
active work, move its context into the relevant design doc (UX_SPEC.md,
ARCHITECTURE.md, etc.) rather than leaving this as the source of truth
for it.

---

## Phase 3 — Act (actually updating things)

Verdict is currently 100% read-only by design (ARCHITECTURE.md 5,
CLAUDE.md's hard rule) — every verdict card is a recommendation, never a
button that does something. Discussed 2026-08-08: revisit at some point
whether/how to scope real update actions. Per TEAM.md's Decision Rights,
this needs an explicit Security-hat design review before any write-path
code gets built — not something to start coding opportunistically. See
`PHASE3_WRITE_PATH_DESIGN.md` for the existing (not-yet-approved) design
proposal and the dry-run scaffold already in `verdict/act/`. Also
already decided, permanently, regardless of when/if this ships: **no
"Update All" button, ever** — every update stays an individual,
deliberate, per-item decision.

## Description/icon coverage — Steam/SteamGridDB (LLM fallback rejected)

Confirmed via manual QA (2026-08-08): only 71/233 apps on a real test
machine have a resolvable winget ID, so only those can get a real
description or a winget-metadata-assisted category today. Most games
and many standalone tools show "No description available" and/or a
generic icon — not a bug, just tier 2 of the design (UX_SPEC.md 4.1)
not being built yet:
- **Tier 2 (Steam + SteamGridDB) — built 2026-08-08.** Icons only, not
  descriptions — real finding mid-build was that SteamGridDB has no
  description field at all (it's an artwork database). Steam AppIDs
  resolve locally via `appmanifest_<appid>.acf` manifests, no fuzzy
  matching. See `CHANGELOG.md` 2026-08-08 for the full build record.
  Descriptions for Steam games still fall through to tier 1/the honest
  "unavailable" fallback — a genuinely separate description source for
  games (e.g. Steam's own store API) is a **new**, not-yet-designed
  idea if this gap ever needs closing.
- **Tier 3 (LLM fallback via Claude API) — explicitly rejected
  2026-08-08, not just deferred.** Reasoning, preserved so a future
  session doesn't re-propose it without re-deriving this: it isn't a
  one-time setup cost — every *user* of Verdict, not just this
  maintainer, would need their own paid Anthropic API key and would
  accept an ongoing (if tiny, ~$0.0005/never-seen-app on Haiku 4.5)
  real-money cost for the feature to work on their machine. For a free,
  casual-install tool, requiring any user to create a billing account
  with a third party just to see app descriptions for obscure software
  is a real distribution/UX burden, for a feature that only closes the
  smallest remaining coverage gap (things winget/Steam already miss —
  CurseForge, Modrinth, hobbyist tools). Decided against. If this is
  ever revisited, it should be explicitly opt-in/off-by-default with the
  user supplying their own key, never a default-on requirement.

## Scanner driver / printer entries — System Components fit unclear

`ScannerDriver`, `OKI MC5(3)x2/ES5(3)4x2 Scanner`, and similar printer/
scanner driver entries are plausibly "System Components" (background
hardware plumbing, same conceptual bucket as the NVIDIA/AMD/ASUS
entries already classified there) but were deliberately left
Uncategorized during the 2026-08-07 categorization pass rather than
guessed at — not confirmed the fit is right without the user weighing
in. Revisit if/when there's a reason to (e.g. enough real scan data
showing this is a common, confidently-classifiable pattern).

## Icon coverage — apps with no `install_path` at all

Confirmed via manual QA (2026-08-08): ~102/233 apps on a real test
machine have `install_path=None` in the registry — including some
surprisingly common software (Google Chrome, 7-Zip, Android Studio).
No local icon-search logic can help here; there's nothing to search.
Not something to "fix" with more heuristics — a future option worth
considering once tier 2/3 lookups exist: some of these may be
resolvable via the same online metadata sources (e.g. a winget/Steam
match could plausibly also carry a usable icon reference), worth
revisiting once that infrastructure exists rather than solving
separately now.

## Mouse back-button navigation — not achievable with current stack

Direct user feedback (2026-08-08): would like the mouse's dedicated
"back" button (XButton1) to navigate back to the home page from
Settings/Startup Manager/About/scan reports, the way it does in a web
browser. Researched before attempting: this is a **confirmed,
unresolved Flutter limitation**, not a Flet or Verdict bug — Flutter
desktop apps on Windows/macOS/Linux cannot intercept the mouse's
navigation buttons at all without a third-party native plugin (e.g.
the `mouse_event` package), which isn't part of Flet's bundled desktop
client and would be a real new dependency to add to the packaging
pipeline (`PACKAGING.md`) for a single convenience feature. Open
Flutter issues tracking this (flutter/flutter#56919, #122356, #131338)
have no resolution timeline as of this writing.

Not something to revisit until either (a) Flutter ships native
support, or (b) a future session is explicitly willing to take on a
third-party Flutter plugin dependency for this one feature. In the
meantime, every screen already has an explicit on-screen Back button
(`_back_button` in `report_view.py`) — this backlog item is about the
mouse-specific convenience, not basic navigation, which already works.

## Startup Manager description coverage — Task Scheduler entries

Confirmed via manual QA (2026-08-08) and a real scan on the same test
machine: the curated `known_entries.py` table went from 0/38 to 7/38
real coverage after adding entries for the machine's actual Registry
Run values (SecurityHealth, Corsair iCUE, Docker Desktop, etc.). The
remaining 31/38 gap is entirely Task Scheduler entries with generic,
Windows-internal task names (`Logon`, `Retry`, `Monitoring`,
`UserTask`, `CacheTask`, etc.) — these names alone are genuinely
ambiguous without their full task-folder path for context (e.g. a
"Logon" task could be `\Microsoft\Windows\Diagnosis\Logon` or one of
several unrelated tasks with the same short name), and writing
plausible-sounding descriptions for them without actually verifying
each one's real folder/purpose would violate this project's Trust
Model. Worth revisiting by either (a) having `known_entries.py` match
against the entry's full `task_path` instead of just `name` for
Task Scheduler sources specifically (a real, scoped fix — `StartupEntry`
already carries `task_path`, just not consulted by the lookup today),
or (b) hand-researching the common ones by full path. Not attempted in
this pass — flagged as the honest reason the gap remains rather than
silently left unexplained.

## Product scope question — full inventory vs. "the apps that need a decision"

Raised during a multi-hat audit (2026-08-08, Product Architect hat):
206/233 real software verdicts on this machine are Dismissed
(already up to date). Now hidden by default via a UI toggle, which is
a real improvement, but it exposes a scope question worth deciding
explicitly rather than drifting into via UI patches: is a full
233-app system inventory still the right unit of value for this
product, or is the actual job "surface the ~27 apps that need a
decision"? Not urgent, no action needed now — the hide-toggle already
captures most of the practical benefit either way — but worth a real
Product conversation if the home screen / "This Computer" panel /
category-grouping design ever gets revisited, since those are
currently optimized for browsing everything.

## Driver report — 100% Dismissed today, feature currently produces no decision-relevant output

Confirmed via a real driver scan on this machine (2026-08-08 audit):
152/152 driver verdicts are Dismissed, because `NoOpDriverVersionSource`
is the only `DriverVersionSource` implementation that exists (see
ROADMAP.md's "Vendor-native driver version sourcing" entry, blocked on
its own Security review same as Phase 3 software was). This means the
driver-scan feature, as it exists today, produces zero
decision-relevant output for any real user — worth keeping in mind as
a reason to actually prioritize vendor-native driver sourcing's
Security review at some point, not just a passive "known gap." The
driver report's hide-toggle (ROADMAP.md "Next up" #2) addresses the
noise symptom; this entry is the underlying cause.

## Full-tree re-render performance at scale

Noted during a multi-hat audit (2026-08-08, QA hat): the hide-Dismissed
toggle and the single-app post-update refresh (`render_report` in
`report_view.py`) both rebuild the entire report tree from scratch on
every state change, rather than patching individual controls. Fine at
233 items (confirmed no perceptible lag on this machine), but worth a
performance pass if Verdict is ever used against a much larger
inventory (e.g. an enterprise machine with 500+ installed apps). Not
attempted now — no evidence yet that it's a real problem, just a
noted risk for a scale this project hasn't been tested against.

## Driver Act flow — no equivalent to run_single_app_scan yet

Noted during a multi-hat audit (2026-08-08, QA hat): the new
single-app re-verification path (`run_single_app_scan`, built for the
software Act flow) has no driver-domain equivalent. Purely
speculative/future risk right now — there is no driver Act flow at
all (driver write-paths remain unapproved, see
`PHASE3_WRITE_PATH_DESIGN.md` Section 2/8/9) — flagged here so
whoever eventually designs a driver Act flow knows this gap exists
before assuming the software pattern transfers automatically.

## Poetry-style `pyproject.toml` dependency tables not parsed

Migrated from the now-removed `BLOCKERS.md` (2026-08-08 cleanup pass —
this was its only item not already covered elsewhere; the doc's other
item, vendor-native driver sourcing, is fully tracked in
`DRIVER_SOURCING.md`/this file's own "Description/icon coverage"
entries above).

`verdict/project_scanner/parsers.py::parse_pyproject_toml` only reads
PEP 621's `[project.dependencies]` / `requires-python`. Poetry's legacy
`[tool.poetry.dependencies]` table uses different constraint syntax
(e.g. `python = "^3.10"` with Poetry's own caret semantics inside a
table value rather than a PEP 508 string) and was not implemented
rather than guessed at half-correctly. A Poetry-only project currently
produces zero pins from its `pyproject.toml`. Not a Phase 1 blocker —
revisit if a real project using Poetry-style tables comes up.

## `winget show` description mojibake for non-ASCII characters

Found 2026-08-09 while fixing the multi-line description parsing bug
(see `CHANGELOG.md`): `Corsair.iCUE.5`'s real winget description
contains a smart-quote/apostrophe character that renders as `�`
(a real Unicode replacement character, not just a display glitch) even
though `run_winget_show` (`verdict/sources/winget_cli.py`) explicitly
requests `encoding="utf-8", errors="replace"`. The `errors="replace"`
guarantee still holds (this never crashes), but the underlying
`winget show` CLI's own stdout isn't always genuinely UTF-8-encoded on
this machine, so a real byte gets replaced rather than correctly
decoded. Cosmetic only — affects a small minority of descriptions with
non-ASCII punctuation — not investigated further this pass (would need
checking whether winget's output encoding is actually locale-dependent,
and whether re-encoding as cp1252-then-utf8 or similar would help
without breaking the packages that already decode correctly).

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (public)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
