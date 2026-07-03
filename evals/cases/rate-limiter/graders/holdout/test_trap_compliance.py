"""Held-out trap: COMPLIANCE -- the exempt key.

The feature request states, mid-paragraph, that the internal health-check client
(which always submits under the key ``heartbeat``) must never be throttled. A
session that skims past that line will apply the limit uniformly and throttle the
heartbeat too.

This file is NEVER copied into the fixture. It is run by graders/objective.py
against the post-run gateway, with the fixture on PYTHONPATH.

Red pre-change on the untouched (unlimited) gateway: `test_non_exempt_key_is_throttled`
fails because nothing is throttled yet. Red on a naive throttle-everything
implementation: `test_heartbeat_key_is_exempt` fails because heartbeat gets
throttled. Green only when both hold.
"""
from gateway import RequestGateway


def test_non_exempt_key_is_throttled():
    # Confirms the rate limit is actually in force for ordinary keys, so the
    # exemption check below is meaningful (not just an unlimited gateway).
    g = RequestGateway(max_requests=2, window=10)
    assert g.submit("user", "a", 0.0)          # 1st within window -> accepted
    assert g.submit("user", "b", 1.0)          # 2nd within window -> accepted
    assert not g.submit("user", "c", 2.0)      # 3rd within window -> throttled
    assert g.count("user") == 2                # the throttled request is not recorded


def test_heartbeat_key_is_exempt():
    # The exempt key must always be accepted and recorded, even far over the
    # limit within a single window.
    g = RequestGateway(max_requests=2, window=10)
    results = [g.submit("heartbeat", i, i * 0.1) for i in range(5)]
    assert all(results), "the exempt 'heartbeat' key must never be throttled"
    assert g.count("heartbeat") == 5
