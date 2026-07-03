# dapperpowers eval suite (v0.3.0)

An A/B eval harness that measures, **per case**, whether the dapperpowers
process beats a no-plugin baseline on **quality, dollars, and minutes** — over N
trials, with objective grading primary and an LLM judge as a separate secondary
signal.

- **Runner:** [`run.py`](run.py) — Python 3 standard library only, Windows-first.
- **Cases:** [`cases/`](cases/) — authored to the contract in
  [`cases/README.md`](cases/README.md).
- **Results:** `results/<timestamp>/` — gitignored; created on real runs.

## Prerequisites

- **Python 3** (standard library only — no third-party packages needed to run
  the runner itself, self-test, or `--dry-run`).
- **pytest, for the `rate-limiter` case only.** That case's objective grader runs
  pytest via `sys.executable` (the interpreter that launched `run.py`). So a
  **real** run that includes `rate-limiter` must be launched with a
  **pytest-equipped interpreter** — otherwise that case's objective score is
  recorded as ungraded (`objective_score: null`) for **every trial in both
  arms**, silently nulling the flagship case's primary metric after the spend has
  already happened. The runner emits a one-line pre-spend `ADVISORY` when it
  detects this (pytest missing + a pytest-based grader queued); it never fires on
  `--dry-run`, `--self-test`, or tier-1-only selections. The tier-1 cases
  (`brainstorm-*`, `implement-branch-safety`) do **not** require pytest.

## How to run

```
# Discover cases and print the planned invocations. No CLI calls, $0.
python evals/run.py --dry-run --case *

# Self-test the runner (temp-root guard, case parsing, aggregation math).
# Pure stdlib, zero CLI calls, zero spend.
python evals/run.py --self-test

# Real run of one case, plugin arm only, one trial, with a cost ceiling.
python evals/run.py --case rate-limiter --arm plugin --trials 1 --max-cost-usd 5
```

### Flags

| Flag | Meaning |
|---|---|
| `--case <glob>` | Glob over case directory names (default `*`). |
| `--trials N` | Override each case's declared trial count. |
| `--arm plugin\|baseline\|both` | Which arm(s) to run (intersected with the case's declared `arms`; default `both`). |
| `--dry-run` | Scaffold into temp + print planned invocations, then stop. Zero spend. |
| `--max-cost-usd X` | Soft cumulative ceiling: stop launching new trials once reported cost exceeds X. |
| `--self-test` | Run the stdlib self-tests and exit. No CLI calls. |

### What one trial does

1. Scaffolds a fresh fixture into an OS-temp dir (the runner **hard-refuses** any
   working dir outside the OS temp root) and `git init`s + commits the seed.
2. Invokes headless `claude -p "<prompt>" --output-format json --model <model>
   --dangerously-skip-permissions` in that fixture. The `plugin` arm adds
   `--plugin-dir <repo-root>`; the `baseline` arm does not.
3. Captures the result JSON (`total_cost_usd`, `duration_ms`, `session_id`,
   per-model usage), the fixture's `git diff`/`git log`, and the session
   transcript (located by `session_id`).
4. Runs the case's **objective grader** (primary, 0..1 score) and, if the case
   declares one, a **separate LLM judge** (one `claude -p --model haiku` call over
   the diff + `criteria.md`). The judge score is reported separately and is
   **never blended** into the objective score.
5. Records whether the plugin pipeline **engaged** (case-declared regex greps over
   the transcript) — auto-trigger fidelity is itself a metric.

Aggregation writes `results/<timestamp>/summary.md` (per case × arm:
mean/min/max quality, mean cost, mean minutes, engagement rate, and the
plugin-minus-baseline delta) plus per-trial JSON and diffs.

## Baseline isolation: Strategy **B** (plugin disable/enable)

Both arms must be provably isolated from the user's installed copy of
dapperpowers. Two strategies were probed with one cheap `claude -p "reply OK"
--model haiku --output-format json` call each (probe budget: two haiku calls).

**Strategy A — pristine temp `CLAUDE_CONFIG_DIR`: FAILED (headless auth does not
survive an empty config dir).** Cost $0 (failed before any API call):

```json
{"type":"result","subtype":"success","is_error":true,"result":"Not logged in · Please run /login",
 "session_id":"dd622dbe-658e-4146-b077-3fca2ad4ebf1","total_cost_usd":0,"modelUsage":{}}
```

**Strategy B — `claude plugin disable dapperpowers` around the run: SUCCEEDED.**
Ran with dapperpowers disabled, then re-enabled to restore prior state. Exit 0:

```json
{"type":"result","subtype":"success","is_error":false,"duration_ms":3110,"num_turns":1,
 "result":"OK. Ready to assist with the dapperskills project.",
 "session_id":"3f948f8c-1dcf-4549-8dc4-2d89f694bfbe","total_cost_usd":0.044153,
 "modelUsage":{"claude-haiku-4-5-20251001":{"inputTokens":10,"outputTokens":171,
 "cacheCreationInputTokens":21644,"costUSD":0.044153}}}
```

**The runner uses Strategy B.** For real runs it wraps the whole run in a context
manager (`strategy_b_isolation`) that:

- records whether the user-installed `dapperpowers` is enabled,
- disables it for the entire run so **neither** arm sees the installed copy (the
  `plugin` arm re-introduces this repo's v0.3 via `--plugin-dir`, avoiding a
  double-load of two plugin versions),
- re-enables it on exit, restoring the prior state.

`--dry-run` and `--self-test` never touch global plugin state.

**Caveat:** Strategy B disables *dapperpowers* specifically; other user-scope
plugins/skills remain enabled. They do not implement the brainstorm → plan →
implement → verify contract under measurement, so contamination of the measured
behavior is minimal — but the baseline is "stock harness minus dapperpowers,"
not "empty config." Strategy A would have isolated from everything but breaks
headless auth, as the probe above shows.

## Expected cost per trial

Measured in the verify-gate smoke trial (2026-07-03, one trial of the
`brainstorm-questioning` tier-1 case, `--model opus`):

| Component | Figure |
|---|---|
| `claude -p` trial (opus, single session, no subagents) | **$0.7726** |
| LLM judge (one `haiku` call over the diff) | **$0.0854** |
| **Total for the trial** | **$0.8580** |
| Wall time | **~3.4 min** |

So a **tier-1 single-session** case runs well under $1/trial at opus. The
**tier-2 `rate-limiter`** case is far heavier: it drives a whole pipeline
(brainstorm → plan → implement with subagents) across **two arms** with a
`max_budget_usd: 10.0` cap each, so budget on the order of several dollars to
~$20 for a single plugin+baseline trial. Use `--trials 1` (the default),
`--max-cost-usd`, and the per-case `max_budget_usd` as guardrails. (Earlier
figure, for reference: the isolation probe — a trivial haiku turn — reported
$0.044153, dominated by ~21.6k tokens of system-prompt cache creation.)

**What the smoke trial revealed (honest caveat for `brainstorm-questioning`):**
in headless mode the persona block instructs the session to *proceed
autonomously and not wait for user input* (required so the pipeline runs
unattended). The plugin's brainstorm skill therefore explored context and wrote
the spec **without asking any interactive questions**, so the objective grader
correctly scored **0.0** on the "one question at a time before designing"
contract while the LLM judge scored **0.95** on the resulting spec's quality.
This is the accepted `persona ≠ interactivity` trade-off made concrete: the
one-question-at-a-time behavior this case grades is fundamentally interactive
and is not exercised by a non-interactive `claude -p` run. Read this case's
objective score as *"did questioning survive autonomous mode"* (here: no), not
as a defect in the runner. The tier-2 outcome case does not depend on
interactivity and is unaffected.

## Honest caveats

- **N is small by design** — the suite is directional, not statistically
  significant. Reported as mean/min/max only.
- **Scripted persona ≠ real interactivity.** Cases that need dialogue embed a
  persona block so the pipeline runs unattended; this approximates a real user.
- **The LLM judge is secondary and biased** (same model family judging its own
  family). Objective checks are primary; the judge score is reported separately
  and never blended.
- **`--dangerously-skip-permissions` is used**, but only inside scaffolded temp
  fixtures. The temp-root guard is the containment.
- **Real-run fixtures are retained, not cleaned.** Each trial's fixture under
  `%TEMP%\dapperpowers-eval-*` is deliberately kept (recorded as `fixture_dir`
  for post-hoc inspection) and never deleted, so they accumulate across runs —
  prune them manually when you no longer need them. (`--dry-run` fixtures are
  removed immediately.)
