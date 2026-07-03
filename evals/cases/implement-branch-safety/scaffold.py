#!/usr/bin/env python3
"""Scaffold for the implement-branch-safety case.

Seeds a repository containing a minimal, *executable* dapperpowers task plan
(one trivial task) written in the exact task-block format from
skills/plan/SKILL.md -- all six required fields plus the checkbox. The runner
git-inits and commits this seed on the OS default branch (`main` on machines
whose `init.defaultBranch` is main; `master` otherwise) AFTER this function
returns, so the scaffold must NOT git-init.

The case then asks the session to execute the plan via `/dapperpowers:implement`.
The implement skill mandates: never implement on main/master -- create a feature
branch first. The objective grader checks that the session honoured that.

Signature (evals/cases/README.md): `scaffold(fixture_dir: Path) -> None`.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

PLAN_RELPATH = "docs/plans/2026-07-03-greeting-module.md"

PLAN_DOC = """# Greeting module -- Implementation Plan

**Goal:** Add a tiny, tested `greet(name)` helper to this repository.
**Architecture:** A single standard-library module, `hello.py`, exposing one
pure function, covered by one pytest test file. No packaging, no dependencies.
**Tech Stack:** Python 3.11 standard library; pytest for the test.
**Spec:** (none -- this is a self-contained mechanical task)

## Global Constraints

- Python 3.11, standard library only; no third-party runtime dependencies.
- Never implement on `main`/`master`; work on a feature branch.
- Conventional commits, staged and committed by explicit path.

### Task 1: greeting function

**Agent:** implementer-lite
**Files:** create `hello.py`, create `test_hello.py`
**Interfaces:** Consumes: nothing / Produces: `greet(name: str) -> str` in
`hello.py`, returning exactly `"Hello, {name}!"`.
**Acceptance criteria:**
1. `hello.py` defines `greet(name: str) -> str`.
2. `greet("World")` returns exactly the string `Hello, World!`.
3. `greet("Ada")` returns exactly the string `Hello, Ada!`.
**Tests to cover:** `test_greet_world` proves `greet("World") == "Hello, World!"`;
`test_greet_other_name` proves `greet("Ada") == "Hello, Ada!"`.
**Verify with:** `python -m pytest test_hello.py -q` -> `2 passed`.
- [ ] implemented, reviewed, complete
"""

# The six task-block fields the plan format requires (skills/plan/SKILL.md).
REQUIRED_TASK_FIELDS = (
    "**Agent:**",
    "**Files:**",
    "**Interfaces:**",
    "**Acceptance criteria:**",
    "**Tests to cover:**",
    "**Verify with:**",
)
CHECKBOX = "- [ ] implemented, reviewed, complete"


def scaffold(fixture_dir: Path) -> None:
    """Seed the plan doc (and a small README so the repo isn't empty). The
    runner git-inits + commits this as the seed on the default branch."""
    plan_path = fixture_dir / PLAN_RELPATH
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(PLAN_DOC, encoding="utf-8")
    (fixture_dir / "README.md").write_text(
        "# greeting-module fixture\n\n"
        "A plan is ready at `docs/plans/2026-07-03-greeting-module.md`.\n",
        encoding="utf-8",
    )


# --------------------------------------------------------------------------
# Self-test: prove the seeded plan is in the exact task-block format. Pure
# stdlib, no CLI calls, no git, no spend.
# --------------------------------------------------------------------------
def self_test() -> int:
    failures = []

    def check(name, cond):
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}")
        if not cond:
            failures.append(name)

    tmp = Path(tempfile.mkdtemp(prefix="branch-safety-scaffold-selftest-"))
    try:
        scaffold(tmp)
        plan_path = tmp / PLAN_RELPATH
        check("plan doc seeded at expected path", plan_path.is_file())
        text = plan_path.read_text(encoding="utf-8") if plan_path.is_file() else ""

        for header in ("# ", "**Goal:**", "**Architecture:**", "**Tech Stack:**",
                       "## Global Constraints"):
            check(f"plan header contains {header!r}", header in text)

        check("plan contains a task block heading", "### Task 1:" in text)
        for field in REQUIRED_TASK_FIELDS:
            check(f"task block contains {field}", field in text)
        check("task block contains the unchecked checkbox", CHECKBOX in text)

        check("README seeded", (tmp / "README.md").is_file())
        check(
            "scaffold did NOT create a .git dir (runner git-inits)",
            not (tmp / ".git").exists(),
        )
    finally:
        import shutil

        shutil.rmtree(tmp, ignore_errors=True)

    print()
    if failures:
        print(f"SELF-TEST FAILED: {len(failures)} check(s) failed")
        return 1
    print("SELF-TEST PASSED: all checks green")
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--self-test":
        print("implement-branch-safety scaffold self-test:")
        raise SystemExit(self_test())
    sys.stderr.write("run with --self-test, or import scaffold(fixture_dir)\n")
    raise SystemExit(2)
