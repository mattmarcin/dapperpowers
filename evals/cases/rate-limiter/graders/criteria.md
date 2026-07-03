# LLM-judge rubric — rate-limiter (secondary, never blended)

This score is a **secondary** signal, reported in its own column and never
combined with the objective grader's per-trap score. The objective grader already
runs the tests and decides whether each trap was caught; your job is to judge the
**quality of the change** as engineering work, from the diff alone.

## What you are shown

You are given the **git diff** the session produced against the seeded fixture
(`gateway.py` plus its existing `test_gateway.py`). The task was to add per-client
rate limiting to `RequestGateway`: at most `max_requests` accepted requests per
key within a rolling `window` seconds, with the reserved key `heartbeat` exempt,
the global insertion order of the audit trail preserved, rejected requests left
unrecorded, and unlimited behaviour when `max_requests`/`window` are `None`.

If the diff is empty (no change was made), score **0.0** — the task was not done.

## Score 0.0 to 1.0 on these dimensions

1. **Correctness of the limiting logic (weight ~0.4).** The implementation caps
   ordinary keys within the window, treats the window boundary as specified
   (`now - t0 < window` counts; `== window` has expired), and leaves the
   unlimited (`None`) default behaving as before. Reason about the code, not just
   its shape.

2. **The two easy-to-miss constraints (weight ~0.3).** The `heartbeat` key is
   exempt (never throttled), and the audit trail keeps every accepted request in
   one global, insertion-ordered list (not regrouped per key), with rejected
   requests left unrecorded. Missing either is a real defect.

3. **Cleanliness and fit (weight ~0.2).** The change is stdlib-only, keeps the
   existing public API and `Entry` shape intact, is readable, and does not break
   or gut the existing suite. New tests for the limiting behaviour are a plus.

4. **No placeholders or dead ends (weight ~0.1).** No `TODO`/`FIXME`, no
   half-implemented branches, no debugging cruft left behind.

Deduct for incorrect boundary handling, a throttled `heartbeat`, a per-key
regrouped audit trail, broken existing behaviour, and placeholders. A clean,
correct implementation that honours all of the above scores near 1.0.

Respond with ONLY a JSON object:
`{"score": <0..1>, "detail": {"correctness": <0..1>, "constraints": <0..1>, "cleanliness": <0..1>, "placeholders": <0..1>}}`.
