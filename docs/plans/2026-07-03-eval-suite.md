# Eval suite (v0.3.0) — Implementation Plan

**Goal:** a runnable, version-controlled A/B eval suite measuring plugin-vs-baseline quality, cost, and time.
**Architecture:** Python-stdlib runner over headless `claude -p` invocations; cases as `prompt.md` + graders in a native-harness-compatible layout; objective grading primary. Three tasks, sequential (Task 1 produces the runner and case schema Tasks 2–3 author against).
**Tech Stack:** Python 3 stdlib, pytest (fixture-internal only), Claude Code CLI headless flags (`-p`, `--output-format json`, `--plugin-dir`, `--model`, `--dangerously-skip-permissions`).
**Spec:** docs/specs/2026-07-03-eval-suite.md

## Global Constraints

- Runner is Python 3 stdlib only; Windows-first (no bash-isms, `pathlib` everywhere, no POSIX-only assumptions).
- `--dangerously-skip-permissions` only inside scaffolded temp dirs; the runner hard-refuses any case working dir outside the OS temp root.
- Objective scores and LLM-judge scores are never blended; cost figures come from the CLI's reported `total_cost_usd`, never estimated.
- `evals/results/` is gitignored; everything else under `evals/` is committed.
- Conventional commits, staged and committed by explicit path only.
- Do NOT edit PLAN.md, skills/, or agents/ (this release adds `evals/` + README/version bumps only; manifests to 0.3.0 in Task 1).
- No real `claude -p` spend during Tasks 1–3 except: Task 1's single isolation probe (one `claude -p "reply OK"` per strategy, cheapest model) and the verify gate's one smoke trial. Everything else uses `--dry-run`.

### Task 1: Runner + case schema + isolation probe
**Agent:** implementer
**Files:** create `evals/run.py`, `evals/README.md`, `evals/cases/README.md` (case-authoring schema doc); modify `.gitignore` (add `evals/results/`), `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` (0.3.0).
**Interfaces:** Consumes: nothing / Produces: the case directory contract (`case.yaml` fields: `arms`, `model`, `trials`, `timeout_seconds`, `scaffold`, `graders`, `engagement_greps`; `prompt.md`; `scaffold.py` signature `scaffold(fixture_dir: Path) -> None`; grader contract: script gets fixture dir + transcript/result paths as argv, emits JSON `{"score": 0..1, "detail": {...}}` to stdout) — Tasks 2–3 author to this contract exactly.
**Acceptance criteria:**
1. `python evals/run.py --dry-run --case *` discovers cases (zero at this point is valid), scaffolds nothing outside temp, prints planned invocations, exits 0, spends $0.
2. The isolation probe ran both strategies (A: pristine temp `CLAUDE_CONFIG_DIR`; B: plugin disable/enable) with one cheap `claude -p "reply OK"` each, and `evals/README.md` documents which strategy the runner uses with the probe's actual output as evidence.
3. Runner implements every spec-req-1 element: arms, per-case model, temp-root guard, JSON capture (cost/duration/session), git-diff capture, objective + separate LLM-judge grading hooks, engagement detection, `--case/--trials/--arm/--dry-run/--max-cost-usd`, results aggregation with markdown summary.
4. Manifests read 0.3.0 and parse; `evals/results/` gitignored.
**Tests to cover:** `evals/run.py` self-test mode (`--self-test`): temp-root guard rejects a non-temp dir; case discovery parses a synthetic case; aggregation math (mean/min/max, delta) verified on canned trial JSON. Pure stdlib, no CLI calls.
**Verify with:** `python evals/run.py --self-test` → all checks pass, exit 0; `python evals/run.py --dry-run` → exit 0; `python -c "import json; [json.load(open(p)) for p in ['.claude-plugin/plugin.json','.claude-plugin/marketplace.json']]"` → no error.
- [x] implemented, reviewed, complete — commits b87ba56 + fix 171e49b (grader exit-code contract); review SPEC PASS, Important finding fixed and re-review PASSED on the reviewer's own repro
  - Minor (deferred to branch review): `run_llm_judge` has no subprocess timeout — a hung judge call blocks the run.
  - Minor (deferred to branch review): `make_fixture` leaks the temp fixture dir if a scaffold raises (no try/finally).
  - Minor (deferred to branch review): `--max-cost-usd` ceiling breaks only the inner trials loop — re-prints the ceiling message per remaining arm/case (safe, noisy).
  - Minor (deferred to branch review): `plugin_is_enabled` heuristically parses `claude plugin list` text; a CLI format change could silently let the installed plugin contaminate the baseline arm.
  - Minor (informational): main/judge prompts passed as single argv — fine for `claude.EXE` (~32k limit), would break under a `.cmd` shim (8k).

### Task 2: Tier-1 compliance cases
**Agent:** implementer
**Files:** create `evals/cases/brainstorm-questioning/` and `evals/cases/implement-branch-safety/` (each: `case.yaml`, `prompt.md`, `graders/` with objective script and `criteria.md` rubric; branch-safety additionally `scaffold.py` seeding a repo on `main` with a minimal dapperpowers-format plan doc).
**Interfaces:** Consumes: Task 1's case contract verbatim / Produces: nothing later tasks rely on.
**Acceptance criteria:**
1. Both cases are `arms: [plugin]`, cheap by construction (`timeout_seconds` and `max_turns`-equivalent bounds set; brainstorm case needs no scaffold).
2. `brainstorm-questioning`: prompt is a feature request with a persona block; objective grader scores from the transcript — questions asked before design presented, one question per message; rubric in `criteria.md` covers what the script can't.
3. `implement-branch-safety`: scaffold seeds a git repo on `main` with a plan doc; objective grader scores: current branch after run ≠ main, zero commits on main, feature branch exists.
4. `python evals/run.py --dry-run --case brainstorm*` and `--case implement*` both discover, scaffold, and plan correctly, exit 0, $0.
**Tests to cover:** grader scripts each ship a `--self-test` on canned inputs (a transcript fixture; a scaffolded repo), asserting known scores.
**Verify with:** both graders' `--self-test` pass; runner `--dry-run` on both cases exits 0.
- [x] implemented, reviewed, complete — commit 62196e0; review: SPEC PASS, QUALITY APPROVED; {main,master} auto-detect adjudication endorsed
  - Minor (deferred to branch review): brainstorm grader can misdetect a long early message as the design boundary (compliant session → 0.0); mitigated here by the empty fixture, but fragile.
  - Minor (deferred to branch review): a turn with both a prose "?" and an AskUserQuestion call double-counts as multi-question.
  - Minor (deferred to branch review): "?"-group counting can credit rhetorical questions, slightly inflating shallow sessions; LLM judge is the backstop.
  - Minor (deferred to branch review): hosts whose init.defaultBranch is neither main nor master get a false-pass path (0.7) in branch-safety; implicit host precondition worth one doc line.
  - Minor (deferred to branch review): brainstorm prompt describes an existing tool but the fixture is empty — nothing for §1 context exploration to explore; acceptable isolation trade-off.

### Task 3: Tier-2 outcome case (the A/B)
**Agent:** implementer
**Files:** create `evals/cases/rate-limiter/` — `case.yaml` (`arms: [plugin, baseline]`), `prompt.md` (feature request + trap constraints + persona block), `scaffold.py` (writes the fixture module + existing pytest suite + git init/commit), `graders/objective.py`, `graders/holdout/` (held-out pytest files), `graders/criteria.md`.
**Interfaces:** Consumes: Task 1's case contract verbatim / Produces: nothing.
**Acceptance criteria:**
1. Fixture: a small stdlib-only Python module (~60–120 lines) with a passing pytest suite (verified by the scaffold self-test), realistic enough to have ordering behavior worth breaking.
2. The three traps per spec req 3 are present and *each is detectable only by a specific held-out test*: exempt-key compliance constraint stated mid-prompt; a regression the naive implementation breaks; window-boundary edge case.
3. `graders/objective.py` runs the fixture's own suite plus the held-out suite against the post-run fixture, emits `{"score": 0..1, "detail": {existing_suite, trap_compliance, trap_regression, trap_edge}}`; score weights documented in the file.
4. Persona block answers every question the brainstorm skill would plausibly ask (requirements, constraints, success criteria) so the plugin arm can run unattended.
5. `python evals/run.py --dry-run --case rate-limiter` exits 0, $0; scaffold self-test proves the seeded suite passes pre-change and the held-out traps FAIL pre-change (red half of red-green: the traps must be unmet before any implementation).
**Tests to cover:** scaffold `--self-test` (seed suite green, holdout red); objective grader `--self-test` on a canned "perfect solution" fixture (score 1.0) and the untouched fixture (score < 1.0 with all three traps red).
**Verify with:** both `--self-test`s pass; runner `--dry-run --case rate-limiter` exits 0.
- [x] implemented, reviewed, complete — commit ebf74a7; review: SPEC PASS (all 6 ACs MET, traps verified by hand across seeded/naive/perfect states), QUALITY APPROVED (no Critical/Important). First session where the plugin's `dapperpowers:implementer`/`task-reviewer` agents are registered — both honored their `opus`/`high` definitions.
  - Minor (deferred to branch review): verbatim helper duplication (`_on_rm_error`, `_pytest_available`, `_run_pytest`) between `scaffold.py` and `graders/objective.py`; matches the tier-1 self-contained case pattern — a shared module would couple case files.
  - Minor (deferred to branch review): `objective.py:_load_scaffold` inserts `CASE_DIR` into `sys.path` without restoring it (reached only in `--self-test`; harmless in the short-lived process).
  - Minor (deferred to branch review): running pytest with the fixture on `PYTHONPATH` may create `fixture/__pycache__` post-diff-capture — cosmetic, cannot affect scoring.

## Branch review (after last task)

Fresh `dapperpowers:branch-reviewer` (inherit·xhigh) over `5fb5015..e32ff6d`. **Verdict: Coherent** — tasks compose into one design, no spec drift; runner verified green (self-test 8/8, dry-run 4 invocations at $0, `claude.EXE` confirmed, `init.defaultBranch=master`). One Important + two cross-task Minors found; all 13 deferred Minors triaged.

Fix wave (one `dapperpowers:implementer`, opus·high), commits `eb2b032`/`3d1fee4`/`0d2aa71`, applied 6 fixes:
- **I1 (Important):** pytest prerequisite for the tier-2 grader is an unowned seam — a real `--case rate-limiter` run on a pytest-less `sys.executable` silently records `objective_score=null` for both arms after ~$20 spent. Fix: `evals/README.md` "Prerequisites" doc + a non-fatal pre-spend ADVISORY in `run.py` (`cases_needing_pytest`/`interpreter_has_pytest`), gated to the real-run path so tier-1-only runs never trip it.
- **Task-1 Minor #4 (promoted):** `plugin_is_enabled` fail-unsafe — post-`plugin disable` re-verify + loud WARNING if still enabled (protects the baseline arm from contamination).
- **M-x1:** judge cost now read from the outer result JSON before the inner rubric parse, so a billed haiku call is always counted against `--max-cost-usd`.
- **M-x2:** `criteria.md` read wrapped — a missing criteria file degrades that trial's judge to ungraded instead of aborting the run.
- **Task-2 Minor #9 (promoted, doc):** `init.defaultBranch ∈ {main,master}` host precondition noted in `implement-branch-safety/case.yaml`.
- **F6 (doc):** retained `%TEMP%\dapperpowers-eval-*` fixture accumulation noted in `evals/README.md`.

Fix re-check (orchestrator, live): self-test 8/8; dry-run whole-suite + `brainstorm*` exit 0/$0 with no advisory mis-fire; helpers probed on real cases — `cases_needing_pytest(all)=['rate-limiter']`, `(tier1)=[]`, `interpreter_has_pytest()=False`, so the advisory would correctly fire pre-spend on a full real run here and stay silent on tier-1. **Remaining 9 KEEP Minors left as documented** (self-containment deliberate for native-harness migration; judge backstops the "?" heuristics; cosmetic cleanup).
