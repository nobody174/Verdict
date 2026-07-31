<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Verdict — Blockers

Things the autonomous run got stuck on (3+ fix attempts failed) or
deliberately skipped/deferred rather than guess at. Review these together
when back. Nothing here blocks the rest of the roadmap — the run pivots
to the next task per the workflow rules in CLAUDE.md.

---

## Deferred (not a stuck blocker — a scoped-out gap, logged per CLAUDE.md's "no silent TODOs" rule)

### Poetry-style `pyproject.toml` dependency tables not parsed
`verdict/project_scanner/parsers.py::parse_pyproject_toml` only reads
PEP 621's `[project.dependencies]` / `requires-python`. Poetry's legacy
`[tool.poetry.dependencies]` table uses different constraint syntax
(e.g. `python = "^3.10"` with Poetry's own caret semantics inside a table
value rather than a PEP 508 string) and was not implemented rather than
guessed at half-correctly. A Poetry-only project will currently produce
zero pins from its pyproject.toml. Not a Phase 1 blocker — flagging so a
future pass adds a dedicated `[tool.poetry.dependencies]` branch.

---

*(no active stuck-blockers — see Deferred section above for scoped-out gaps)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
