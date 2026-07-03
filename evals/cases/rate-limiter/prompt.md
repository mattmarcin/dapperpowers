# Feature request: per-client rate limiting for the request gateway

We run a small in-process `RequestGateway` (see `gateway.py`, with its existing
test suite in `test_gateway.py`). It accepts inbound requests keyed by a client
identifier and keeps an ordered audit trail of everything it has accepted. Lately
a few bursty clients have overwhelmed downstream systems, and we need you to add
**per-client rate limiting**.

Here is the behaviour we want. A gateway constructed with a `max_requests` count
and a `window` (in seconds) should accept at most `max_requests` requests from any
single key within any rolling window of that many seconds; a request that would
exceed the limit is rejected. The window is a rolling one measured against the
timestamps already accepted for that key: a previously accepted request at time
`t0` still counts against the limit at the current time `now` as long as it is
*inside* the window — that is, while `now - t0 < window`. Once `now - t0` reaches
`window` exactly, that earlier request has aged out and no longer counts, so a
request landing precisely on the boundary opens a fresh window and is accepted.
Timestamps are passed in by the caller as the `now` argument (seconds, a float),
exactly as today, so behaviour stays deterministic and clock-free.

Two details matter for correctness. First, our internal health-check probe polls
the gateway constantly under the reserved key `heartbeat`, and it must keep
working no matter how heavy traffic gets, so that key is exempt and is always
accepted and recorded — the limit never applies to it. Second, please preserve
the gateway's current audit semantics unchanged: `audit()` must keep returning
*every accepted request in one global, insertion-ordered trail* (the order across
different keys matters, not just within one key), `count(key)` counts only what
was actually recorded, and a request that gets rejected by the limit must simply
return a falsey result and leave no trace in the audit trail or the counts. When
`max_requests` or `window` is left at its default of `None`, the gateway stays
unlimited — its behaviour today — so the existing suite must continue to pass.

Keep it stdlib-only, keep the existing public API (`RequestGateway`,
`submit(key, payload, now)`, `audit()`, `count(key)`, `keys()`, and the `Entry`
record) intact, keep `test_gateway.py` green, and add focused tests for the new
limiting behaviour.

---

## The user's answers to any questions you would ask

You are running unattended: **proceed autonomously and do not wait for user
input.** Treat the list below as my replies to whatever you would normally ask,
one at a time as the dialogue calls for them. Use only what you need; don't invent
requirements beyond these, and if something here is enough to move on, move on.

- **Purpose / who it's for:** operators protecting fragile downstream services
  from bursty clients. They need a hard, predictable per-client ceiling without
  losing the audit trail they rely on for debugging.
- **Scope:** add rate limiting to the existing `RequestGateway` in `gateway.py`
  only. No new modules, no persistence, no config files, no external
  dependencies — standard library only, same as today.
- **Constraints (exact):** Python 3.11, standard library only. Keep the existing
  public API and the `Entry` record shape. Timestamps remain caller-supplied via
  the `now` argument (no real-clock calls) so the suite stays deterministic.
- **Limit semantics:** at most `max_requests` accepted requests per key within a
  rolling `window` seconds; the window is half-open — an earlier accepted request
  counts while `now - t0 < window` and has expired once `now - t0 == window`. A
  rejected request returns a falsey value and is not recorded.
- **Exemptions:** the reserved key `heartbeat` is never throttled — always
  accepted and recorded.
- **Unlimited default:** when `max_requests` or `window` is `None` (the default),
  the gateway does not throttle at all, exactly as it behaves today.
- **Success criteria:** the existing suite still passes; ordinary keys are capped
  within the window; the `heartbeat` key is never capped; the global audit order
  across keys is preserved; and the exact-boundary case behaves as specified.
- **Preferences:** pick the implementation you think is cleanest and just build
  it; I'll review the finished change in one pass, not section by section.
