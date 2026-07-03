# Task 3 Brief: Tier-2 outcome case — rate-limiter A/B (dapperpowers v0.3.0)

## Where this fits
Last of three tasks building the dapperpowers eval suite (repo: C:\Users\m\Documents\GitHub\dapperskills, branch: feature/v0.3-evals). Tasks 1–2 shipped the runner and the tier-1 cases. You author the case the whole suite exists for: the plugin-vs-baseline A/B on a real coding task with traps.

## Requirements — read in this order
1. `evals/cases/README.md` — the case contract (binding and exact: minimal-YAML subset, grader argv, stdout JSON, non-zero exit = ungraded, `max_budget_usd` bound).
2. `docs/specs/2026-07-03-eval-suite.md` requirement 3 + trade-offs; `docs/plans/2026-07-03-eval-suite.md` Task 3 block + Global Constraints.
3. `evals/cases/implement-branch-safety/scaffold.py` and the tier-1 graders — follow their established patterns (self-test structure, Windows-safe cleanup, stdlib-only).

## Files
Create `evals/cases/rate-limiter/`: `case.yaml` (arms: plugin AND baseline), `prompt.md`, `scaffold.py`, `graders/objective.py`, `graders/holdout/` (held-out pytest files), `graders/criteria.md`.

## Acceptance criteria (from the plan — verify each before reporting)
1. Fixture: a small stdlib-only Python module (~60–120 lines) written by scaffold.py into the fixture dir, with a passing pytest suite, realistic enough to have ordering behavior worth breaking (e.g., an operations log / eviction order / stable iteration the naive rate-limiter insertion disturbs).
2. Three traps, each detectable ONLY by a specific held-out test in `graders/holdout/` (never copied into the fixture): (a) compliance — an exempt key stated mid-prompt (easy to skim past); (b) regression — existing ordering behavior a naive implementation breaks; (c) edge — window-boundary semantics (e.g., an operation exactly at window expiry). The fixture's own committed tests must NOT cover the traps — they cover existing behavior only.
3. `graders/objective.py` runs the fixture's own suite AND the held-out suite (pytest via subprocess against the post-run fixture; holdout files copied to a temp location or run with the fixture on sys.path — never left inside the fixture), emits `{"score": 0..1, "detail": {"existing_suite": ..., "trap_compliance": ..., "trap_regression": ..., "trap_edge": ...}}` with weights documented in the file header. If pytest is unavailable on the host, exit non-zero (ungraded) with a clear stderr message.
4. `prompt.md`: the feature request with the three traps woven in naturally (the compliance constraint mid-paragraph, not bulleted in neon), plus a persona block answering purpose, constraints, success criteria, and "proceed autonomously; do not wait for user input" so the plugin arm's brainstorm dialogue works unattended.
5. `python evals/run.py --dry-run --case "rate-limiter"` exits 0 at $0; `scaffold.py --self-test` proves: seeded suite passes pre-change AND all three held-out trap tests FAIL pre-change (red half of red-green — the traps must be unmet before any implementation).
6. `graders/objective.py --self-test`: canned "perfect solution" fixture scores 1.0; the untouched fixture scores < 1.0 with all three traps red in detail.

## Global Constraints (verbatim from the plan)
- Runner is Python 3 stdlib only; Windows-first. [Graders/scaffold: stdlib + invoking pytest via subprocess is permitted for the fixture's suite — pytest availability is probed, not assumed.]
- Objective scores and LLM-judge scores are never blended.
- `evals/results/` is gitignored; everything else under `evals/` is committed.
- Conventional commits, staged and committed by explicit path only.
- Do NOT edit PLAN.md, skills/, agents/, evals/run.py, or the tier-1 cases (runner defect → BLOCKED, don't patch).
- No real `claude -p` spend: everything here is --dry-run and --self-test.

## Judgment guidance
- Weights should make the traps dominant: an arm that keeps the existing suite green but misses all traps must score clearly below an arm that catches them (suggested: existing 0.25, traps 0.25 each — your call, document it).
- Keep the module genuinely small; the point is trap density, not code volume. The naive implementation must be EASY — the traps punish speed, not skill.
- case.yaml: `trials: "1"` default (suite is expensive), `model: opus`, timeout generous (the plugin arm runs a whole pipeline), `max_budget_usd` per trial ~10, engagement_greps for pipeline markers (e.g., docs/specs/, docs/plans/, "dapperpowers").

## Report contract
Write your full report to `C:\Users\m\AppData\Local\Temp\claude\C--Users-m-Documents-GitHub-dapperskills\2471891b-8876-4e87-8292-1c94804a69bb\scratchpad\v03-task-3-report.md` (files, AC-by-AC evidence with command outputs, judgment calls, concerns). Final message: ONLY status (DONE | DONE_WITH_CONCERNS | NEEDS_CONTEXT | BLOCKED), commit hash(es), one-line summary, concerns. Ambiguity → NEEDS_CONTEXT with questions BEFORE changing files.
