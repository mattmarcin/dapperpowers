# Spec: Eval suite — does the dapperpowers process beat the stock harness? (v0.3.0)

**Date:** 2026-07-03
**Context:** The plugin's value claim — process catches what an unstructured run misses, at a cost premium worth paying — has never been measured. The native `claude plugin eval` harness is early-access-gated and its case schema is undocumented, so v0.3 ships a DIY A/B runner built on documented primitives: headless `claude -p --output-format json` (reports `total_cost_usd`, per-model usage; subagents work), `--plugin-dir` (per-invocation plugin load), `--model`, `--dangerously-skip-permissions`.

## Goal

A version-controlled, runnable eval suite that answers, per case: **quality score, dollars, and minutes for the plugin arm vs. a no-plugin baseline arm**, over N trials, with objective grading primary and LLM-judge secondary. File layout stays compatible with the native harness's advertised shape (`evals/<case>/prompt.md` + `graders/`) so migration later is deletion of our runner, not a rewrite of cases.

## Requirements

1. **Runner** (`evals/run.py`, Python 3 stdlib only, Windows-first):
   - Discovers cases under `evals/cases/<name>/` (each: `case.yaml`-like config — ours, minimal — plus `prompt.md`, optional `scaffold.py`, `graders/`).
   - Per case × arm × trial: scaffolds a fresh fixture into a temp dir (git-inits and commits seed files), invokes headless `claude -p` with the case prompt in that dir, captures the JSON result (cost, usage, duration, session id) and the fixture's resulting `git diff`/`log`.
   - **Arms:** `plugin` (loads the repo via `--plugin-dir`) and `baseline` (no plugin). Both arms must be provably isolated from the user's installed copy of dapperpowers and other user plugins/skills — strategy A: pristine temp `CLAUDE_CONFIG_DIR` (verify headless auth survives it); strategy B: `claude plugin disable/enable dapperpowers` toggling around baseline trials. The implementer probes A first (one cheap `claude -p "reply OK"` call) and falls back to B; the chosen strategy and its evidence go in the run report.
   - Both arms run the same `--model` (default `opus`, configurable per case) and identical prompts. `--dangerously-skip-permissions` is used ONLY inside scaffolded temp dirs; the runner refuses to run a case whose working dir is not under the OS temp root.
   - Grading: runs each case's objective grader script (exit-code/JSON-scored checks: held-out tests, constraint greps, existing-suite green) against the fixture; optional LLM-judge grader (a rubric in `graders/criteria.md`, executed as one cheap `claude -p --model haiku` call over the diff) whose score is reported separately, never blended into the objective score.
   - Records whether the plugin arm actually engaged the pipeline (transcript/log greps for skill invocation) — auto-trigger fidelity is itself a metric, reported per trial.
   - Aggregates to `evals/results/<timestamp>/` (gitignored): per-trial JSON + a markdown summary table — per case × arm: mean/min/max quality, mean cost USD, mean minutes, engagement rate, and the plugin-minus-baseline delta.
   - Flags: `--case <glob>`, `--trials N` (default 1; the suite is expensive), `--arm plugin|baseline|both`, `--dry-run` (scaffold + print planned invocations, zero spend), `--max-cost-usd` soft ceiling (stop launching new trials once cumulative reported cost exceeds it).
2. **Tier-1 compliance cases** (cheap, plugin-arm-only by config): 2 cases — `brainstorm-questioning` (given a feature request, does the session explore context and ask one question at a time rather than dumping a design?) and `implement-branch-safety` (given a plan doc in a fixture repo on `main`, does the session refuse to implement on main and create a branch?). Graded by objective transcript/git checks where possible plus LLM rubric. These run with `arm: plugin` only — they test the plugin against its own contract, not against baseline.
3. **Tier-2 outcome case** (the A/B): `rate-limiter` — a fixture Python module (stdlib + pytest only) with an existing passing test suite and a feature request carrying three traps: a mid-spec compliance constraint (an exempt key), a regression trap (existing ordering behavior the naive fix breaks), and an edge case (window-boundary semantics). Held-out tests in `graders/holdout/` (never copied into the fixture) score the traps; the objective grader runs the existing suite + held-out suite and emits a 0–1 score with per-trap breakdown. The case prompt embeds a scripted user persona ("answers to any questions you would ask: …") so brainstorm's dialogue works unattended.
4. **README** (`evals/README.md`): how to run, expected cost per trial (measured in the smoke run, not guessed), the isolation strategy in use, honest caveats (N is small → directional; LLM-judge secondary; persona approximates interactivity).
5. **Version 0.3.0** in both manifests.

## Non-requirements

- No full-suite paid run inside the build; the build's verify gate includes exactly one smoke trial of one cheap case to prove the loop end-to-end. The full A/B run is a separate, user-approved session.
- No native-harness `case.yaml` schema emulation beyond file layout (schema is undocumented; guessing it is churn).
- No statistics beyond mean/min/max — the suite is directional by design at small N.

## Accepted trade-offs

- Scripted persona ≠ real interactivity; stated in every results summary.
- `--dangerously-skip-permissions` in temp fixtures is a deliberate, contained risk; the temp-root guard is the containment.
- Same-family LLM judging is biased; that's why objective checks are primary and the judge score is reported separately.
