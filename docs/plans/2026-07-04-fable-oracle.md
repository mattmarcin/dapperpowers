# Plan: Fable-as-oracle, metered-Fable adaptation (v0.4.0)

**Goal:** Re-tier dapperpowers so Opus holds the recurring loop and Fable is invoked only as bounded, dossier-fed oracle passes, adding an escalation valve, cost discipline, a quota fallback, and light instrumentation - all Claude-only.

**Architecture:** The change is prose-centric.
It rewrites the orchestration instructions so the subscription-included Opus session holds the loop and Fable is a stateless oracle judging a compiled dossier at a few high-leverage points.
A new read-only `escalation-arbiter` agent gives the orchestrator a surgical Fable-grade adjudication path on objective stuck-loop triggers.
All model selection stays static frontmatter (inherit, with an Opus xhigh floor); Fable usage is optimized-for by guidance and dossier discipline, never forced by frontmatter.

**Tech Stack:** Markdown skill and agent instruction files; JSON plugin manifests (`plugin.json`, `marketplace.json`); the Claude Code plugin CLI (`claude plugin validate`); git path-scoped commits; the existing Python evals harness (referenced, not modified).

**Global Constraints (every task inherits these):**
- Claude Code CLI 2.1.x or later remains the stated requirement; do not change it.
- These are instruction/documentation changes to markdown skills/agents and JSON manifests; there is no product code. "Tests" means `claude plugin validate .` passing plus content assertions (grep for required presence and stale-content absence). Do not fabricate unit tests, product code, or new eval cases.
- Codex stays deferred and unbuilt: do not build the `codex` Agent tier/adapter, backend routing, Codex review, or the disagreement filter. The reserved `codex` seam stays reserved.
- Do not rework the verify or task-reviewer evidence discipline; reference it, do not change it.
- Model selection is static frontmatter only: the harness does not support conditional/fallback model selection in frontmatter. Fable-oracle usage is realized as guidance to run designated passes on a Fable session if available plus dossier discipline, never a pinned-fable subagent that hard-fails without Fable access. Oracle/escalation/review passes ride the session model (Opus floor via `model: inherit`, Fable when the user runs that pass on Fable) at the stated effort.
- Match each edited file's existing prose voice and structure; do not reformat or restyle surrounding content.
- Commit incrementally by explicit path; never `git add -A` or `git add .`.
- Preserve the behaviors existing eval cases check: the implement skill's never-on-main / branch-safety instructions and the brainstorm skill's one-question-at-a-time gate must remain intact.
- Run all verify commands from the repository root.

---

### Task 1: Version bump and README framing sync
**Agent:** implementer
**Files:** modify — `README.md`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`
**Interfaces:** Consumes: None — this is the first task. Produces: `"version": "0.4.0"` in both manifests; a README "Orchestrator" section stating Opus holds the loop and Fable is a bounded oracle; high-level README mentions of the escalation valve and the Opus-loop/Fable-oracle split (detailed mechanics land in Tasks 2-3).
**Acceptance criteria:**
1. `plugin.json` and `marketplace.json` both contain `"version": "0.4.0"`.
2. `README.md` contains no occurrence of `v0.2.0`; its Status line reflects v0.4.0.
3. The README "Orchestrator" section states the recurring session runs on subscription-included Opus by default and that Fable (or the strongest metered model) is invoked only as bounded one-shot oracle passes, and names the metered cache-read reality in one line.
4. The README no longer instructs running the whole orchestrating session on Fable; the "strongest model available — Fable if you have it" whole-session framing is replaced by the oracle framing.
5. The README flow and/or design-principles sections mention the escalation valve and the Opus-loop/Fable-oracle split at a high level, with no statement that contradicts the mechanics Tasks 2-3 will define.
6. `claude plugin validate .` exits 0.
**Tests to cover:**
- version-bumped — both manifests read 0.4.0 (proves the version bump).
- stale-status-gone — README has no `v0.2.0` (proves the stale-prose fix).
- oracle-framing-present — README Orchestrator section carries the Opus-loop / Fable-oracle language (proves the README reframe).
- manifest-valid — `claude plugin validate .` passes (proves structure intact).
**Verify with:**
- `grep -c '"version": "0.4.0"' .claude-plugin/plugin.json .claude-plugin/marketplace.json` → each file reports 1.
- `grep -n "v0.2.0" README.md` → no matches (exit 1 = pass).
- `grep -niE "oracle|holds the loop|metered" README.md` → matches present.
- `claude plugin validate .` → exit 0.
- [x] implemented, reviewed, complete

---

### Task 2: Fable-oracle orchestration and escalation valve in the implement skill
**Agent:** implementer
**Files:** modify — `skills/implement/SKILL.md`, `skills/implement/implementer-brief.md`; create — `agents/escalation-arbiter.md`
**Interfaces:** Consumes: README framing from Task 1 (Opus-loop / Fable-oracle) — stay consistent, do not contradict. Produces (Task 3 consumes these exact names and wording):
- The four Fable oracle points, named: `spec-critique`, `plan-review`, `escalation`, `final-review`.
- The dossier discipline: every oracle/reviewer dispatch is a compiled dossier of at most ~50k tokens containing the question, the acceptance criteria, curated `file:line` excerpts, prior failed attempts reduced to their falsified hypotheses, and the constraints; the rule is "the orchestrator gathers, the oracle judges; oracle passes do near-zero tool calls."
- The escalation triggers, exactly three: (i) an implementer returns BLOCKED twice on the same task, (ii) a reviewer and implementer deadlock on spec interpretation, (iii) the debug skill reaches its three-strikes state.
- The escalation arbiter agent id `dapperpowers:escalation-arbiter` (read-only; `model: inherit`, `effort: xhigh`), dispatched on those triggers with a distilled dossier, returning a decision artifact.
- The instrumentation ledger fields recorded per task: agent tier, both reviewer verdicts, fix-round count, per-model token totals when available.
- The optional task-block `Fallback:` field format `**Fallback:** <agent-tier>` (defined in Task 3), which the implement skill honors on quota failure.
**Acceptance criteria:**
1. `skills/implement/SKILL.md` states the orchestrating session runs on Opus by default (holding the loop, adjudication, and fix re-checks) and that Fable is invoked only as bounded oracle passes, not as the loop-holder.
2. The skill names the oracle passes it owns (`escalation`, `final-review`) and states the "orchestrator gathers, oracle judges; near-zero tool calls" rule and the at-most-~50k compiled-dossier discipline for every oracle/reviewer dispatch.
3. The skill adds Fable cost discipline: cluster temporally-adjacent oracle passes into one session, and constrain every oracle/review input surface to the compiled dossier (diff + plan + spec + named findings) with no speculative full-file exploration.
4. The skill's escalation handling fires a bounded escalation on exactly the three objective triggers and no others, dispatches `dapperpowers:escalation-arbiter` with a distilled dossier, and applies the returned decision.
5. `agents/escalation-arbiter.md` exists with frontmatter `model: inherit`, `effort: xhigh`, tools limited to `Read, Grep, Glob, Bash`, and a body that takes a distilled dossier (failure history or opposing positions plus evidence), returns a decision artifact, and never edits files.
6. The skill records per task into the committed ledger: agent tier, both verdicts, fix-round count, and per-model token totals when available.
7. The skill introduces no conditional/fallback frontmatter; it states that oracle/escalation passes ride the session model (Opus floor via inherit, Fable when run on Fable) at the stated effort and never hard-fail when Fable is absent, and it honors a task's optional `**Fallback:** <agent-tier>` on quota failure.
8. `skills/implement/implementer-brief.md` reflects the dossier discipline (the brief is the compiled, bounded dossier) without contradicting the existing brief contract.
9. The existing never-on-main / BRANCH_BASE / feature-branch instructions and the per-task review, adjudication, and fix-re-check steps remain intact.
10. `claude plugin validate .` exits 0.
**Tests to cover:**
- oracle-model-present — implement SKILL carries the Opus-loop/Fable-oracle, gather-judge, and dossier-ceiling language (proves criteria 1-3).
- escalation-triggers-exact — the three triggers and the arbiter dispatch are present, with no additional escalation triggers introduced (proves criteria 4).
- arbiter-agent-valid — `escalation-arbiter.md` has `model: inherit`, `effort: xhigh`, and a read-only tools line (proves criteria 5).
- instrumentation-fields — the four ledger fields are named in the skill (proves criteria 6).
- branch-safety-intact — the never-on-main / BRANCH_BASE instruction still present (regression guard for the implement-branch-safety eval).
- manifest-valid — `claude plugin validate .` passes.
**Verify with:**
- `grep -niE "oracle|holds the loop|near-zero tool|dossier" skills/implement/SKILL.md` → matches present.
- `grep -niE "BLOCKED twice|deadlock|three-strikes|escalation-arbiter" skills/implement/SKILL.md` → all present.
- `grep -niE "model: inherit|effort: xhigh" agents/escalation-arbiter.md` → present; `grep -niE "Write|Edit" agents/escalation-arbiter.md` → no match on the tools line (exit 1 = pass).
- `grep -niE "fix-round|verdict|token" skills/implement/SKILL.md` → instrumentation fields present.
- `grep -niE "BRANCH_BASE|main/master|feature branch" skills/implement/SKILL.md` → branch-safety intact.
- `claude plugin validate .` → exit 0.
- [x] implemented, reviewed, complete

---

### Task 3: Pipeline touchpoints — brainstorm, plan, debug, branch-reviewer
**Agent:** implementer
**Files:** modify — `skills/brainstorm/SKILL.md`, `skills/plan/SKILL.md`, `skills/debug/SKILL.md`, `agents/branch-reviewer.md`
**Interfaces:** Consumes (from Task 2, use these exact names and wording): the four oracle points (`spec-critique`, `plan-review`, `escalation`, `final-review`); the dossier discipline ("orchestrator gathers, oracle judges; near-zero tool calls; at-most-~50k dossier of diff + plan + spec + named findings"); the three escalation triggers and the `dapperpowers:escalation-arbiter` agent id. Produces: the optional task-block `**Fallback:** <agent-tier>` field (forward-scaffolding, active use deferred to the codex phase); the `spec-critique` gate in brainstorm; the `plan-review` oracle point in plan; the debug→escalation reference; the branch-reviewer input constraint.
**Acceptance criteria:**
1. `skills/brainstorm/SKILL.md` adds an optional `spec-critique` oracle gate after the spec is drafted: a single bounded pass (run on Fable if available, else the session model at high effort) that critiques and hardens the near-final spec from a compiled dossier, without changing the existing one-question-at-a-time dialogue or the single approval gate.
2. `skills/plan/SKILL.md` adds a `plan-review` oracle point: after drafting, an optional bounded pass over the plan and any genuine architecture forks, fed a dossier, consistent with the gather-judge / near-zero-tools rule.
3. `skills/plan/SKILL.md` documents an optional `**Fallback:** <agent-tier>` field in the task-block format, states it is forward-scaffolding whose active use is deferred to the codex phase, and does not make it a required field.
4. `skills/debug/SKILL.md` three-strikes step references the escalation valve: reaching three-strikes in a subagent returns BLOCKED and is one of the orchestrator's escalation triggers routed to `dapperpowers:escalation-arbiter`.
5. `agents/branch-reviewer.md` body constrains its input surface to the compiled dossier (diff + plan + spec + named Minor findings) with no speculative full-file exploration, consistent with Task 2's dossier discipline; its frontmatter stays `model: inherit`, `effort: xhigh`.
6. All four oracle points across the pipeline use consistent naming and the same gather-judge / dossier wording, with no contradiction of Task 2.
7. The existing brainstorm one-question-at-a-time gate and the plan task-block required fields (all six plus the checkbox) remain intact.
8. `claude plugin validate .` exits 0.
**Tests to cover:**
- spec-critique-gate — brainstorm SKILL contains the optional spec-critique oracle gate (proves criteria 1).
- plan-review-and-fallback — plan SKILL contains the plan-review oracle point and the optional Fallback field documented as deferred (proves criteria 2-3).
- debug-escalation-ref — debug SKILL references `escalation-arbiter` / the escalation trigger (proves criteria 4).
- branch-reviewer-input-constraint — branch-reviewer body constrains input to the dossier; frontmatter still inherit/xhigh (proves criteria 5).
- one-question-intact — brainstorm still mandates one question at a time (regression guard for the brainstorm eval).
- manifest-valid — `claude plugin validate .` passes.
**Verify with:**
- `grep -niE "spec-critique|critique .*spec" skills/brainstorm/SKILL.md` → present.
- `grep -niE "one question at a time|one question" skills/brainstorm/SKILL.md` → still present.
- `grep -niE "plan-review|architecture fork|Fallback" skills/plan/SKILL.md` → present.
- `grep -niE "escalation-arbiter|escalation trigger|three-strikes" skills/debug/SKILL.md` → present.
- `grep -niE "dossier|diff \+ plan \+ spec|no speculative|input surface" agents/branch-reviewer.md` → present; `grep -niE "model: inherit|effort: xhigh" agents/branch-reviewer.md` → present.
- `claude plugin validate .` → exit 0.
- [x] implemented, reviewed, complete

**Minor findings deferred to branch review:**
- `skills/plan/SKILL.md` — the `plan-review` oracle point omits the effort level, whereas the parallel `spec-critique` gate in brainstorm states "the session model at high effort." Add "at high effort" for symmetry between the two oracle points. Polish only.
