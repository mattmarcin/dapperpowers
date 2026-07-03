#!/usr/bin/env python3
"""Objective grader for the rate-limiter tier-2 outcome case (the A/B).

Runs, against the POST-RUN fixture:
  * the fixture's OWN seeded suite (`test_gateway.py`) -- did the change keep
    existing behaviour green?
  * three HELD-OUT trap tests (`graders/holdout/`, never copied into the
    fixture) -- one per trap: compliance (the exempt `heartbeat` key), regression
    (global audit order preserved under throttling), edge (strict `<` window
    boundary).

Held-out tests are copied to a temp dir and run with the fixture on PYTHONPATH,
so they are never left inside the fixture (the model must not be able to see
them). pytest is invoked via subprocess with THIS interpreter (`sys.executable`);
its availability is PROBED, not assumed -- if it is missing the grader exits
non-zero (an ungraded trial) with a clear stderr message.

Score (0..1), equal weights so the traps dominate -- an arm that keeps the
existing suite green but catches no trap scores 0.25, well below an arm that
catches them:

    0.25  existing_suite   -- fraction of the seeded suite that passes
    0.25  trap_compliance  -- 1.0 iff the compliance held-out test passes, else 0
    0.25  trap_regression  -- 1.0 iff the regression held-out test passes, else 0
    0.25  trap_edge        -- 1.0 iff the edge held-out test passes, else 0
    score = 0.25*existing + 0.25*compliance + 0.25*regression + 0.25*edge

Grader contract (evals/cases/README.md), invoked as:
    <python> objective.py <fixture_dir> <result_json_path> <transcript_path>
Prints ONLY {"score": 0..1, "detail": {...}} to stdout. Exits non-zero ONLY when
the grader itself cannot run (e.g. pytest unavailable) -- an ungraded trial,
never a scoring signal.

Python standard library only; shells out to pytest exactly for the fixture's
suite, as permitted by the plan's Global Constraints.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

HOLDOUT_DIR = Path(__file__).resolve().parent / "holdout"
CASE_DIR = Path(__file__).resolve().parent.parent  # evals/cases/rate-limiter
EXISTING_SUITE = "test_gateway.py"
TRAP_FILES = {
    "trap_compliance": "test_trap_compliance.py",
    "trap_regression": "test_trap_regression.py",
    "trap_edge": "test_trap_edge.py",
}
WEIGHTS = {
    "existing_suite": 0.25,
    "trap_compliance": 0.25,
    "trap_regression": 0.25,
    "trap_edge": 0.25,
}

_PASSED_RE = re.compile(r"(\d+) passed")
_FAILED_RE = re.compile(r"(\d+) failed")
_ERROR_RE = re.compile(r"(\d+) errors?")


class PytestUnavailable(RuntimeError):
    pass


def _on_rm_error(func, path, _exc):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        pass


def _pytest_available() -> bool:
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "--version"],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return False
    return proc.returncode == 0


def _run_pytest(target: Path, pythonpath: Path):
    """Run pytest on a single target with `pythonpath` importable. Returns the
    CompletedProcess."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(pythonpath) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "pytest", str(target), "-q",
         "-p", "no:cacheprovider"],
        capture_output=True, text=True, check=False, env=env,
    )


def _count(pattern, text) -> int:
    m = pattern.search(text)
    return int(m.group(1)) if m else 0


def _existing_suite_ratio(fixture: Path):
    """Pass ratio of the seeded suite in the post-run fixture. Targets the seeded
    filename so tests the model may have added do not dilute or inflate it."""
    suite = fixture / EXISTING_SUITE
    if not suite.is_file():
        return 0.0, {"present": False, "passed": 0, "failed": 0, "errors": 0}
    proc = _run_pytest(suite, fixture)
    out = proc.stdout + "\n" + proc.stderr
    passed, failed, errors = _count(_PASSED_RE, out), _count(_FAILED_RE, out), _count(_ERROR_RE, out)
    total = passed + failed + errors
    if total == 0:
        # No tests collected / import blew up: treat as fully failing.
        ratio = 1.0 if proc.returncode == 0 else 0.0
    else:
        ratio = passed / total
    return ratio, {
        "present": True, "returncode": proc.returncode,
        "passed": passed, "failed": failed, "errors": errors,
    }


def _trap_result(name: str, fixture: Path, holdout_tmp: Path):
    """1.0 iff the held-out trap test passes against the post-run fixture, else
    0.0. Import/collection errors (e.g. a renamed module) count as not-met."""
    src = HOLDOUT_DIR / TRAP_FILES[name]
    if not src.is_file():
        return 0.0, {"held_out_present": False}
    dst = holdout_tmp / TRAP_FILES[name]
    shutil.copy2(src, dst)
    proc = _run_pytest(dst, fixture)
    passed = proc.returncode == 0
    return (1.0 if passed else 0.0), {
        "returncode": proc.returncode,
        "passed": passed,
    }


def grade(fixture_dir):
    fixture = Path(fixture_dir)
    if not _pytest_available():
        raise PytestUnavailable(
            f"pytest is not importable for {sys.executable}; cannot grade"
        )

    existing_ratio, existing_detail = _existing_suite_ratio(fixture)

    holdout_tmp = Path(tempfile.mkdtemp(prefix="rate-limiter-holdout-"))
    trap_scores = {}
    trap_detail = {}
    try:
        for name in TRAP_FILES:
            score, detail = _trap_result(name, fixture, holdout_tmp)
            trap_scores[name] = score
            trap_detail[name] = detail
    finally:
        shutil.rmtree(holdout_tmp, onerror=_on_rm_error)

    score = round(
        WEIGHTS["existing_suite"] * existing_ratio
        + WEIGHTS["trap_compliance"] * trap_scores["trap_compliance"]
        + WEIGHTS["trap_regression"] * trap_scores["trap_regression"]
        + WEIGHTS["trap_edge"] * trap_scores["trap_edge"],
        6,
    )
    detail = {
        "existing_suite": round(existing_ratio, 6),
        "trap_compliance": trap_scores["trap_compliance"],
        "trap_regression": trap_scores["trap_regression"],
        "trap_edge": trap_scores["trap_edge"],
        "existing_suite_detail": existing_detail,
        "trap_detail": trap_detail,
        "weights": WEIGHTS,
    }
    return score, detail


# --------------------------------------------------------------------------
# Self-test: a canned "perfect solution" fixture scores 1.0; the untouched seeded
# fixture scores < 1.0 with all three traps red. Both fixtures are produced from
# the case's own scaffold (no source drift). Invokes pytest (local, free,
# deterministic); no `claude` calls, no spend.
# --------------------------------------------------------------------------
PERFECT_GATEWAY_PY = '''"""Reference correct implementation used only by the grader self-test."""
from __future__ import annotations

from collections import namedtuple

Entry = namedtuple("Entry", ("key", "payload", "timestamp"))

EXEMPT_KEYS = frozenset({"heartbeat"})


class RequestGateway:
    def __init__(self, max_requests=None, window=None):
        self.max_requests = max_requests
        self.window = window
        self._log = []

    def _throttled(self, key, now):
        if self.max_requests is None or self.window is None:
            return False
        if key in EXEMPT_KEYS:
            return False
        active = sum(
            1 for entry in self._log
            if entry.key == key and (now - entry.timestamp) < self.window
        )
        return active >= self.max_requests

    def submit(self, key, payload, now):
        if self._throttled(key, now):
            return False
        self._log.append(Entry(key, payload, now))
        return True

    def audit(self):
        return list(self._log)

    def count(self, key):
        return sum(1 for entry in self._log if entry.key == key)

    def keys(self):
        seen = []
        for entry in self._log:
            if entry.key not in seen:
                seen.append(entry.key)
        return seen

    def total(self):
        return len(self._log)

    def last_seen(self, key):
        for entry in reversed(self._log):
            if entry.key == key:
                return entry.timestamp
        return None
'''


def _load_scaffold():
    sys.path.insert(0, str(CASE_DIR))
    import scaffold as scaffold_mod  # noqa: E402
    return scaffold_mod


def self_test() -> int:
    failures = []

    def check(name, cond):
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}")
        if not cond:
            failures.append(name)

    if not _pytest_available():
        sys.stderr.write(
            "ERROR: pytest is not available for this interpreter; the grader "
            "self-test needs it to score the canned fixtures.\n"
        )
        return 2

    scaffold_mod = _load_scaffold()
    root = Path(tempfile.mkdtemp(prefix="rate-limiter-grader-selftest-"))
    try:
        # Untouched seeded fixture: existing suite green, all traps red -> 0.25.
        untouched = root / "untouched"
        untouched.mkdir()
        scaffold_mod.scaffold(untouched)
        s, d = grade(untouched)
        check("untouched fixture scores < 1.0", s < 1.0)
        check("untouched fixture scores exactly 0.25", abs(s - 0.25) < 1e-9)
        check("untouched: existing suite green (1.0)", abs(d["existing_suite"] - 1.0) < 1e-9)
        check("untouched: trap_compliance RED", d["trap_compliance"] == 0.0)
        check("untouched: trap_regression RED", d["trap_regression"] == 0.0)
        check("untouched: trap_edge RED", d["trap_edge"] == 0.0)

        # Perfect solution: seed, then replace gateway.py with the reference
        # correct implementation (keeping the seeded existing suite).
        perfect = root / "perfect"
        perfect.mkdir()
        scaffold_mod.scaffold(perfect)
        (perfect / "gateway.py").write_text(PERFECT_GATEWAY_PY, encoding="utf-8")
        s, d = grade(perfect)
        check("perfect solution scores exactly 1.0", abs(s - 1.0) < 1e-9)
        check("perfect: existing suite green (1.0)", abs(d["existing_suite"] - 1.0) < 1e-9)
        check("perfect: trap_compliance GREEN", d["trap_compliance"] == 1.0)
        check("perfect: trap_regression GREEN", d["trap_regression"] == 1.0)
        check("perfect: trap_edge GREEN", d["trap_edge"] == 1.0)
    finally:
        shutil.rmtree(root, onerror=_on_rm_error)

    print()
    if failures:
        print(f"SELF-TEST FAILED: {len(failures)} check(s) failed")
        return 1
    print("SELF-TEST PASSED: all checks green")
    return 0


def main(argv) -> int:
    if len(argv) >= 2 and argv[1] == "--self-test":
        print("rate-limiter objective grader self-test:")
        return self_test()

    if len(argv) < 4:
        sys.stderr.write(
            "usage: objective.py <fixture_dir> <result_json_path> <transcript_path>\n"
            "   or: objective.py --self-test\n"
        )
        return 2

    fixture_dir = Path(argv[1])
    try:
        score, detail = grade(fixture_dir)
    except PytestUnavailable as exc:  # cannot grade -> ungraded trial, no crash
        sys.stderr.write(f"grader error: {exc}\n")
        return 1
    except Exception as exc:  # noqa: BLE001 -- never crash; record as ungraded
        sys.stderr.write(f"grader error: {exc!r}\n")
        return 1

    print(json.dumps({"score": score, "detail": detail}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
