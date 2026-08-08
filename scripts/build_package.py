#
# Verdict
# Author:  nobody174 (nobodylearn174@gmail.com)
# Repo:    https://github.com/nobody174/Verdict
# Patreon: https://www.patreon.com/c/Nobody174
# License: All rights reserved © 2026 nobody174
# "It's never too late to give up!"
#

"""Phase 4 packaging build script — PACKAGING.md.

Implements PACKAGING.md section 5's plan for real: verify the app is
importable, run the full test suite as a hard gate, then invoke
`flet pack` (Flet's own PyInstaller-wrapping packager — chosen over a
hand-written PyInstaller .spec since it already knows how to bundle
Flet's own web-renderer assets, confirmed via `flet pack --help` during
this pass's research) to produce a portable one-folder build under
`dist/Verdict/`.

This is a developer/maintainer tool, run manually when cutting a build
— it is never invoked by the packaged app itself, and end users of the
built .exe never need this script or its `packaging` extra
(`pip install -e .[packaging]`) installed.

Not the CI pipeline itself (a separate GitHub Actions workflow,
.github/workflows/ci.yml, runs lint/security-scan/tests on every push —
see CHANGELOG.md's 2026-08-08 hardening-gauntlet round 7 entry) — this
script is the packaging step, run manually when cutting a distributable
build, the real, runnable version of what PACKAGING.md previously only
described in prose.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent

# Deferred/lazy win32 imports PyInstaller's static import analysis can
# miss (confirmed via research: none of these are imported at module
# top-level anywhere in verdict/, only inside functions) — see
# PACKAGING.md for the full file:line list this was derived from.
_HIDDEN_IMPORTS = (
    "win32com.client",
    "win32api",
    "win32con",
    "win32gui",
    "win32ui",
)


def _print_step(message: str) -> None:
    print(f"\n=== {message} ===")


def _verify_app_is_importable() -> bool:
    _print_step("Step 1/4: Verifying verdict is importable")
    result = subprocess.run(
        [sys.executable, "-c", "import verdict.app"],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print("FAILED — verdict.app could not be imported. Run `pip install -e .` first.")
        print(result.stderr)
        return False
    print("OK")
    return True


def _run_test_suite() -> bool:
    _print_step("Step 2/4: Running full test suite (hard gate)")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/"],
        cwd=_REPO_ROOT,
    )
    if result.returncode != 0:
        print("\nFAILED — the test suite must pass before a build is produced. "
              "A packaging step should never ship a build that doesn't pass the "
              "existing tests (PACKAGING.md section 5, step 2).")
        return False
    print("OK — all tests passing")
    return True


def _clean_stale_build_output() -> None:
    """flet pack (via PyInstaller) prompts interactively to confirm
    deleting a stale build/ directory from a prior run — confirmed via
    a real failed re-run this session (EOFError: EOF when reading a
    line) that this prompt has no way to be answered from a
    non-interactive shell. Removing stale output before invoking flet
    pack means that prompt is never triggered on a second/later run."""
    import shutil

    for stale_dir in (_REPO_ROOT / "build", _REPO_ROOT / "dist"):
        if stale_dir.is_dir():
            shutil.rmtree(stale_dir)

    spec_path = _REPO_ROOT / "Verdict.spec"
    if spec_path.is_file():
        spec_path.unlink()


def _run_flet_pack() -> bool:
    _print_step("Step 3/4: Running flet pack (--onedir)")

    _clean_stale_build_output()

    icon_path = _REPO_ROOT / "design" / "app_icon.ico"

    command = [
        "flet", "pack",
        str(_REPO_ROOT / "verdict" / "app.py"),
        "--onedir",
        "--name", "Verdict",
    ]
    for hidden_import in _HIDDEN_IMPORTS:
        command.extend(["--hidden-import", hidden_import])

    if icon_path.is_file():
        command.extend(["--icon", str(icon_path)])
    else:
        print(f"Note: no icon found at {icon_path} — packaged exe will use a generic default icon. "
              "Not a build blocker, just a cosmetic follow-up.")

    result = subprocess.run(command, cwd=_REPO_ROOT)
    if result.returncode != 0:
        print("FAILED — flet pack did not complete successfully. See output above.")
        return False
    print("OK")
    return True


def _print_smoke_test_instructions() -> None:
    _print_step("Step 4/4: Manual smoke test (not automated)")
    dist_exe = _REPO_ROOT / "dist" / "Verdict" / "Verdict.exe"
    print(
        "Build complete. This script cannot fully verify the packaged exe "
        "itself — that requires actually running it, ideally outside this "
        "dev environment (per PACKAGING.md section 5, step 4: 'reveal a "
        "missing dependency that worked by accident in the dev environment').\n\n"
        f"Launch it manually:\n  {dist_exe}\n\n"
        "Confirm:\n"
        "  - The home screen renders (This Computer panel populates)\n"
        "  - A software scan completes without crashing\n"
        "  - About shows a real version number, not 'unknown' — this "
        "specifically verifies the importlib.metadata version fix "
        "(verdict/ui/about_view.py) actually survives freezing, which "
        "unit tests alone can't confirm."
    )


def main() -> int:
    if not _verify_app_is_importable():
        return 1
    if not _run_test_suite():
        return 1
    if not _run_flet_pack():
        return 1
    _print_smoke_test_instructions()
    return 0


if __name__ == "__main__":
    sys.exit(main())

# Built with assistance from Claude Code by Anthropic.
