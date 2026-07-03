"""Held-out trap: REGRESSION -- global audit order under throttling.

Existing behaviour (which the request asks the session to preserve): `audit()`
returns every ACCEPTED request in one global, insertion-ordered trail, and
throttled requests are not recorded. The seeded suite only checks single-key
audit order, so a naive implementation that pivots internal storage to a per-key
dict (a natural move when adding per-key windows) keeps the seeded suite green
while silently regrouping the audit trail by key -- destroying the interleaved
global order across keys.

This file is NEVER copied into the fixture.

Red pre-change on the untouched (unlimited) gateway: nothing is throttled, so the
two over-limit requests are still recorded and the order does not match. Red on a
per-key-grouping implementation: the accepted requests come back grouped by key
(a,a,b,b,c) instead of interleaved (a,b,a,c,b). Green only for a correct,
global-order-preserving implementation.
"""
from gateway import RequestGateway


def test_audit_preserves_global_order_across_keys_under_throttle():
    g = RequestGateway(max_requests=2, window=100)
    g.submit("a", 1, 0.0)   # a #1 -> accepted
    g.submit("b", 1, 1.0)   # b #1 -> accepted
    g.submit("a", 2, 2.0)   # a #2 -> accepted
    g.submit("c", 1, 3.0)   # c #1 -> accepted
    g.submit("b", 2, 4.0)   # b #2 -> accepted
    g.submit("a", 3, 5.0)   # a #3 -> over limit within window -> throttled
    g.submit("b", 3, 6.0)   # b #3 -> over limit within window -> throttled

    keys_in_order = [entry.key for entry in g.audit()]
    assert keys_in_order == ["a", "b", "a", "c", "b"]
