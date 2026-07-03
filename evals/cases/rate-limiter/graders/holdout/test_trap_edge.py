"""Held-out trap: EDGE -- the window boundary.

The feature request pins the window as a rolling, half-open interval: a prior
accepted request at time ``t0`` still counts against the limit at time ``now``
iff ``now - t0 < window`` (strictly). At exactly ``now - t0 == window`` the prior
request has expired and no longer counts. An implementation that uses ``<=`` (an
off-by-one on the boundary) rejects the request that lands exactly at expiry.

This file is NEVER copied into the fixture.

Red pre-change on the untouched (unlimited) gateway: the mid-window request is
accepted instead of throttled. Red on a ``<=`` implementation: the exact-boundary
request is throttled instead of accepted. Green only for the strict-``<``
boundary.
"""
from gateway import RequestGateway


def test_request_at_exact_window_boundary_opens_a_new_window():
    g = RequestGateway(max_requests=1, window=10)
    assert g.submit("k", "first", 0.0)           # accepted -> at limit for the window
    assert not g.submit("k", "inside", 9.999)    # 9.999 < 10 -> still within window -> throttled
    assert g.submit("k", "boundary", 10.0)       # 10 - 0 == 10, not < 10 -> prior expired -> accepted

    # The throttled 9.999 request was never recorded; the boundary request is the
    # second accepted one, and the audit trail holds exactly the two accepted.
    assert g.count("k") == 2
    assert [entry.payload for entry in g.audit()] == ["first", "boundary"]
