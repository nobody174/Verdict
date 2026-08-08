<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Public Repo Readiness Checklist (Phase 4)

Per CLAUDE.md: "Do not suggest making it public; that happens only when
the user explicitly decides it's ready for CI/CD and the perks of a
public repo." This checklist does not recommend going public — it exists
so that *when* the user decides to, there's a concrete list to work
through rather than a vague sense of "probably fine," and so gaps are
visible now rather than discovered after the repo is already public.

Status of each item reflects this codebase's actual current state, not
aspirational completeness.

---

## Code & Secrets

- [x] No API keys, tokens, or credentials committed anywhere in the
      codebase (verified by grep across all source/doc files during this
      pass — nothing matching common secret patterns found; standard
      caveat that this is not a substitute for `git log` history
      scanning tools like `gitleaks`/`trufflehog`, which have not been
      run against full history).
- [x] Full git history checked (`git log --all --full-history -p`
      grepped for a real key-shaped SteamGridDB value, plus
      `git log --all --full-history --name-only` for `.env`/
      `secrets.json` ever having been added as a file) — zero hits.
      `.env` was never committed at any point in this repo's history.
      A dedicated tool (gitleaks/trufflehog) would still catch a wider
      class of secret shapes than this targeted grep did, but the one
      secret this project actually has (the SteamGridDB key) is
      confirmed never to have been committed.
- [x] `.gitignore` exists and covers Python build artifacts
      (`__pycache__`, `.pytest_cache`) — verified present in repo root.
- [x] Grepped all tracked source (`verdict/`, `tests/`, `scripts/`) for
      the personal machine path/username (`D:\Claude AI Projects`,
      `Vartd`) — the only hit is an unrelated test fixture string in
      `tests/test_categorizer.py` (`"Roblox Player for Vartd"`, a
      per-user Roblox install-name pattern used to test category
      guessing, not a real path leak). No committed file, docstring, or
      error-message format string leaks the actual local folder
      structure or username.

## Licensing

- [x] `LICENSE` file exists, all-rights-reserved per CLAUDE.md — this is
      a deliberate choice already made, not a gap; "public repo" and
      "open source license" are explicitly independent decisions per
      CLAUDE.md ("do not suggest switching to an open-source license
      without the user raising it first"). A public *private-license*
      repo is a valid, common choice (portfolio/demonstration purposes)
      and this checklist does not treat license permissiveness as a
      blocker.

## Documentation quality (would a stranger understand this repo)

- [x] `CLAUDE.md`, `TEAM.md`, `ARCHITECTURE.md` are all thorough and
      would give an external reader real insight into the design
      reasoning — arguably a strength of this repo, not a gap.
- [x] `README.md` written (2026-08-07) — human-facing landing page:
      what Verdict is, feature list, getting-started steps, links to
      the deeper design docs and FIRST_TIME_USER_GUIDE.md. Written ahead
      of the actual public-repo decision specifically so it stays
      current as a living doc rather than being drafted in a rush at
      publish time — update it whenever a user-visible feature lands.
      Still missing: real screenshots (placeholder section left in
      README.md, marked "coming soon").

## Build & CI

- [x] `.github/workflows/ci.yml` built (2026-08-08, hardening gauntlet
      round 7) — lint (ruff, focused F+B ruleset), security scan
      (pip-audit, scoped to a clean install), and tests (pytest), all
      on `windows-latest`, staged so tests only run after lint and
      security both pass. Every check verified locally first, per
      CLAUDE.md's own DevOps role requirement — see CHANGELOG.md's
      round 7 entry for the two real issues found and fixed during that
      local verification (dead imports, a stale-pip CVE gate-breaker).
- [x] Test suite is real, fast (484+ tests in ~6 seconds), and passes
      cleanly — a public repo's CI, whenever it's built, has a solid
      foundation to run against.

## Issue/PR hygiene (lower priority, but worth listing)

- [ ] No `CONTRIBUTING.md` or PR template exists. Low priority given
      the all-rights-reserved license likely means this isn't accepting
      external code contributions in the traditional open-source sense
      — worth the user explicitly deciding whether "public + all rights
      reserved" means "read-only showcase" or "accepting PRs under some
      other arrangement" before writing this doc, since the doc's
      content depends entirely on that decision.

## Summary

**Updated 2026-08-08 (Release Manager pass, hardening gauntlet):** every
item on this checklist that could be closed unilaterally now is. The
history secret scan and personal-path leak check are both done and
clean. The only remaining open item, CI/CD, is explicitly the user's own
already-stated next step (per CLAUDE.md, "public repo" and "ready for
CI/CD" are a package deal) — not a gap to fill in unprompted, and it is
being built next in this same session. `CONTRIBUTING.md` remains
low-priority and depends on a licensing-intent decision only the user
can make.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
