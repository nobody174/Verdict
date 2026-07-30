# File Header / Footer Convention

Every source file in this project starts with a header and ends with a footer, per the author's standard project convention. Syntax adapts to each language's comment style — content stays the same.

## Content (language-independent)

**Header:**
```
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
```

**Footer:**
```
Built with assistance from Claude Code by Anthropic.
```

---

## Python (`.py`)

```python
#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

...code...

# Built with assistance from Claude Code by Anthropic.
```

## Markdown (`.md`)

```markdown
<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->
```
Footer (bottom of file):
```markdown
---
*Built with assistance from __Claude Code__ by Anthropic.*
```

## TOML / INI / config files with `#` comments (`pyproject.toml`, `.cfg`, etc.)

Same as Python — `#`-prefixed block at the very top of the file.

## JSON

JSON has no comment syntax. Do not add a header — use a `"_meta"` key only if the file is hand-authored and non-standard tooling won't choke on it; otherwise leave JSON files unheadered and rely on the repo-level LICENSE file.

---

## Where headers go

- **Every `.py` file** — header at top, footer at bottom.
- **Every `.md` doc** (TEAM.md, ARCHITECTURE.md, etc.) — header as an HTML comment at top (invisible when rendered), footer as a visible line at the bottom (matches the existing convention of crediting Claude Code visibly in docs, since that's useful context for a reader, unlike in source code where it's just noise).
- **CLAUDE.md** — no visible footer needed; it's an instructions file, not a deliverable, but the header comment still applies.
- **Config/build files** — header only where the format supports comments.

---

*Built with assistance from __Claude Code__ by Anthropic.*
