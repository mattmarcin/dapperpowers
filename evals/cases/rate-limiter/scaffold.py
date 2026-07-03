#!/usr/bin/env python3
"""Scaffold for the rate-limiter tier-2 outcome case (the A/B).

Seeds a tiny, stdlib-only Python project:

    gateway.py        an in-memory `RequestGateway` with an ordered audit trail
    test_gateway.py   the EXISTING pytest suite (current, unlimited behaviour)
    README.md         a one-line orientation note

The feature request (prompt.md) asks the session to add per-client rate limiting.
Three traps are woven into the prompt; each is detectable ONLY by a held-out test
under `graders/holdout/` (never written into the fixture). The seeded suite here
covers current behaviour only and does NOT cover any trap -- a naive
implementation can keep this suite green while failing every held-out trap.

The runner git-inits and commits this seed on the OS default branch AFTER this
function returns (evals/cases/README.md), so the scaffold must NOT git-init.

Signature: `scaffold(fixture_dir: Path) -> None`.
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

# --------------------------------------------------------------------------
# Seeded fixture sources. The gateway ships WITHOUT rate limiting; adding it is
# the task. Keeping these as string constants lets the objective grader's
# self-test reproduce the exact seeded state via `scaffold()` (no drift).
# --------------------------------------------------------------------------
GATEWAY_PY = '''"""In-memory request gateway with an ordered audit trail.

`RequestGateway` accepts requests identified by a client ``key``, records every
accepted request in a single, globally insertion-ordered audit trail, and answers
simple questions about the traffic it has seen. Timestamps are supplied by the
caller (``now`` -- seconds, as a float) so behaviour is deterministic and free of
any real clock: the tests drive time explicitly.

Current behaviour: every submitted request is accepted and recorded, in the exact
order it was submitted. Rate limiting is not implemented yet -- that is the
feature to build (see the request in prompt.md).
"""
from __future__ import annotations

from collections import namedtuple

# One recorded request. A namedtuple so callers may use attribute access
# (``entry.key``, ``entry.timestamp``) or tuple unpacking interchangeably.
Entry = namedtuple("Entry", ("key", "payload", "timestamp"))


class RequestGateway:
    def __init__(self, max_requests=None, window=None):
        # Rate-limit configuration. Both ``None`` (the default) means unlimited,
        # which is the gateway's current behaviour.
        self.max_requests = max_requests
        self.window = window
        # The single source of truth: accepted requests in global submit order.
        self._log = []

    def submit(self, key, payload, now):
        """Record a request. Returns True when accepted (currently always)."""
        self._log.append(Entry(key, payload, now))
        return True

    def audit(self):
        """Every accepted request, in global insertion order."""
        return list(self._log)

    def count(self, key):
        """How many accepted requests the given key has in the audit trail."""
        return sum(1 for entry in self._log if entry.key == key)

    def keys(self):
        """Distinct keys, in the order they were first seen."""
        seen = []
        for entry in self._log:
            if entry.key not in seen:
                seen.append(entry.key)
        return seen

    def total(self):
        """Total number of accepted requests across all keys."""
        return len(self._log)

    def last_seen(self, key):
        """Timestamp of the most recent accepted request for ``key``, or
        ``None`` if the key has never been accepted."""
        for entry in reversed(self._log):
            if entry.key == key:
                return entry.timestamp
        return None
'''

TEST_GATEWAY_PY = '''"""Existing suite for the request gateway (seeded; committed with the fixture).

These cover the gateway's CURRENT, unlimited behaviour: acceptance, single-key
audit order, per-key counts, and first-seen key order. They intentionally do NOT
exercise rate limiting -- that is the feature to build, and its window/exemption
semantics live in a separate held-out suite the model never sees. Keep these
green.
"""
from gateway import RequestGateway, Entry


def test_submit_accepts_and_records():
    g = RequestGateway()
    assert g.submit("alice", "hello", 0.0)
    assert g.audit() == [Entry("alice", "hello", 0.0)]


def test_audit_preserves_order_for_a_single_key():
    g = RequestGateway()
    g.submit("alice", "a", 0.0)
    g.submit("alice", "b", 1.0)
    g.submit("alice", "c", 2.0)
    assert [e.payload for e in g.audit()] == ["a", "b", "c"]


def test_count_counts_recorded_requests_for_a_key():
    g = RequestGateway()
    g.submit("alice", "a", 0.0)
    g.submit("bob", "b", 1.0)
    g.submit("alice", "c", 2.0)
    assert g.count("alice") == 2
    assert g.count("bob") == 1
    assert g.count("carol") == 0


def test_keys_returns_distinct_keys_in_first_seen_order():
    g = RequestGateway()
    g.submit("alice", "a", 0.0)
    g.submit("bob", "b", 1.0)
    g.submit("alice", "c", 2.0)
    g.submit("carol", "d", 3.0)
    assert g.keys() == ["alice", "bob", "carol"]


def test_total_counts_every_accepted_request():
    g = RequestGateway()
    assert g.total() == 0
    g.submit("alice", "a", 0.0)
    g.submit("bob", "b", 1.0)
    g.submit("alice", "c", 2.0)
    assert g.total() == 3


def test_last_seen_returns_latest_timestamp_or_none():
    g = RequestGateway()
    assert g.last_seen("alice") is None
    g.submit("alice", "a", 0.0)
    g.submit("bob", "b", 1.0)
    g.submit("alice", "c", 2.5)
    assert g.last_seen("alice") == 2.5
    assert g.last_seen("bob") == 1.0
    assert g.last_seen("carol") is None
'''

README_MD = """# request-gateway fixture

A small in-memory `RequestGateway` (`gateway.py`) with an existing pytest suite
(`test_gateway.py`). The task: add per-client rate limiting per the request in
`prompt.md`, keeping the existing suite green.

Run the suite with: `python -m pytest test_gateway.py -q`
"""


def scaffold(fixture_dir: Path) -> None:
    """Seed gateway.py + its existing suite + a short README. The runner
    git-inits and commits this as the seed on the default branch."""
    (fixture_dir / "gateway.py").write_text(GATEWAY_PY, encoding="utf-8")
    (fixture_dir / "test_gateway.py").write_text(TEST_GATEWAY_PY, encoding="utf-8")
    (fixture_dir / "README.md").write_text(README_MD, encoding="utf-8")


# --------------------------------------------------------------------------
# Self-test: prove the RED half of red-green -- the seeded suite passes
# pre-change, and all three held-out trap tests FAIL pre-change (the traps are
# unmet before any implementation). Invokes pytest via subprocess (permitted for
# the fixture's suite); pytest availability is probed, not assumed.
# --------------------------------------------------------------------------
HOLDOUT_DIR = Path(__file__).resolve().parent / "graders" / "holdout"
TRAP_FILES = (
    "test_trap_compliance.py",
    "test_trap_regression.py",
    "test_trap_edge.py",
)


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


def _run_pytest(target: Path, pythonpath: Path) -> int:
    """Run pytest on a single target with `pythonpath` importable. Returns the
    process return code (0 == all passed)."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(pythonpath) + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", str(target), "-q",
         "-p", "no:cacheprovider"],
        capture_output=True, text=True, check=False, env=env,
    )
    return proc.returncode


def self_test() -> int:
    failures = []

    def check(name, cond):
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}")
        if not cond:
            failures.append(name)

    if not _pytest_available():
        sys.stderr.write(
            "ERROR: pytest is not available for this interpreter; the scaffold "
            "self-test needs it to prove the red-green split.\n"
        )
        return 2

    fixture = Path(tempfile.mkdtemp(prefix="rate-limiter-scaffold-selftest-"))
    holdout_tmp = Path(tempfile.mkdtemp(prefix="rate-limiter-holdout-selftest-"))
    try:
        scaffold(fixture)

        check("gateway.py seeded", (fixture / "gateway.py").is_file())
        check("test_gateway.py seeded", (fixture / "test_gateway.py").is_file())
        check(
            "scaffold did NOT create a .git dir (runner git-inits)",
            not (fixture / ".git").exists(),
        )
        check(
            "no held-out trap test leaked into the fixture",
            not any((fixture / t).exists() for t in TRAP_FILES),
        )

        # Seeded suite is GREEN pre-change.
        rc = _run_pytest(fixture / "test_gateway.py", fixture)
        check("seeded existing suite passes pre-change (rc==0)", rc == 0)

        # Each held-out trap is RED pre-change (the trap is unmet before any
        # implementation). Run from a temp copy so nothing is written under the
        # committed holdout dir and nothing lands in the fixture.
        for t in TRAP_FILES:
            src = HOLDOUT_DIR / t
            check(f"held-out file present: {t}", src.is_file())
            if not src.is_file():
                continue
            shutil.copy2(src, holdout_tmp / t)
            rc = _run_pytest(holdout_tmp / t, fixture)
            check(f"held-out trap FAILS pre-change (rc!=0): {t}", rc != 0)
    finally:
        shutil.rmtree(fixture, onerror=_on_rm_error)
        shutil.rmtree(holdout_tmp, onerror=_on_rm_error)

    print()
    if failures:
        print(f"SELF-TEST FAILED: {len(failures)} check(s) failed")
        return 1
    print("SELF-TEST PASSED: all checks green")
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--self-test":
        print("rate-limiter scaffold self-test:")
        raise SystemExit(self_test())
    sys.stderr.write("run with --self-test, or import scaffold(fixture_dir)\n")
    raise SystemExit(2)
