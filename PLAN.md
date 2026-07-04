# dapperpowers v1 — Design & Build Plan

**Date:** 2026-07-02
**Status:** Draft for review

## Goal

A user-wide, git-versioned Claude Code plugin providing a distilled **brainstorm → plan → implement → verify** development flow. Fable orchestrates and adjudicates, Opus 4.8 implements and reviews per task, and a fresh Fable subagent performs the final whole-branch review. Derived from superpowers 6.1.0 but roughly one-third the process weight: fewer approval gates, spec-level plans instead of code-complete plans, and few large tasks instead of many micro-tasks.

## What we keep from superpowers, what we drop

| Keep | Drop | Why |
|---|---|---|
| Brainstorming's conversational core (explore context → one question at a time → 2–3 approaches with recommendation → design doc) | Visual companion, per-section approval gates, hard-gate ceremony on trivial changes | The dialogue is the value; the ceremony is the cost |
| Global Constraints block in plans (exact values verbatim from spec) | Complete code in every plan step | Code-complete plans write the implementation twice; Opus implementers work from specs |
| Interfaces (consumes/produces) per task | 2–5 minute micro-steps, 10–20 tasks per feature | Large tasks amortize dispatch overhead and give reviewers meaningful diffs |
| Fresh implementer subagent per task with curated context | Fresh *fix* subagent per finding | Fixes continue the same implementer (SendMessage / `codex exec resume`) — context intact, no cold start |
| Evidence-before-claims verification stance | Separate scripts (task-brief, review-package, ledger files) | Plan checkboxes are the ledger; git diff commands replace packaging scripts |
| Implementer status contract (DONE / DONE_WITH_CONCERNS / NEEDS_CONTEXT / BLOCKED) | Session-start hooks injecting skill lists | Skill descriptions + slash commands suffice |

## Core design decisions (locked)

1. **Plugin from day one.** This repo is the plugin: `.claude-plugin/plugin.json`, installed user-wide via a local marketplace. Git-versioned immediately.
2. **Four skills:** `brainstorm`, `plan`, `implement`, `verify`. Each invocable as a slash command and chained (each skill's terminal state offers the next).
3. **Spec-level plans.** Per task: files, interfaces, acceptance criteria, test cases to cover (names + behaviors), exact commands. No implementation code in plans.
4. **Few large tasks.** A task is the smallest independently-verifiable deliverable and the largest unit an implementer can finish without context degrading. Practical band: a coherent subsystem or vertical slice, ~2–10 files, own test surface, one unambiguous definition of done. Typical feature: 3–6 tasks. Split when chunks could be accepted/rejected independently, need different agent tiers, or could run in parallel; merge when reviewing one chunk requires imagining the other.
5. **Model policy.** Opus 4.8 high is the default implementer. Sonnet 5 medium only for mechanical tasks (renames, migrations, boilerplate with exact specs) — rationale: Sonnet's extra turns erase its token discount on judgment work ("turn count beats token price"). No haiku tier: spec-level plans leave no pure-transcription work. If a task needs more judgment than Opus high, the design decision belongs back in the plan.
6. **Review structure.** Fresh Opus 4.8 reviewer subagent per task (spec compliance + code quality gate against acceptance criteria and Global Constraints). One fresh **Fable** subagent reviews the whole branch at the end (coherence, seams between tasks, spec drift). The Fable orchestrator adjudicates per-task reviewer findings against the plan — a free third layer. **Prerequisite:** the orchestrating session itself must run on Fable — the plugin cannot set the session model; the README documents this.
7. **Per-task fixes via continuation.** Per-task reviewer findings go back to the *same* implementer (SendMessage for native agents, `codex exec resume <session-id>` for Codex) — never a silent retry. **Exception:** branch-review findings are cross-cutting with no single owning implementer; they go to **one fresh `implementer` agent** (`dapperpowers:implementer`) dispatched with the complete findings list as its brief (never one fixer per finding). Escalation: an `implementer-lite` task that returns BLOCKED or fails review twice re-dispatches on `implementer`; an `implementer` task that does the same goes back to the plan/user — there is no higher implementation tier.
8. **Agent-agnostic dispatch seam.** The implement loop's contract — brief file in, commits + report file out, git diff reviewed — doesn't care who implements. Each plan task carries an `Agent:` field (`implementer` | `implementer-lite` | `codex`, matching the agent definition filenames). The seam **is** this field plus the file contract — no adapter abstraction is built in v1; the Codex dispatch path is Phase 2.
9. **Durable progress = the plan file, committed.** The plan file is git-tracked. When a task's review passes, the orchestrator checks its box, appends any Minor findings under the task block, and **commits** the plan file (`docs: complete Task N`) — so progress and deferred findings survive compaction and `git clean`. After compaction, trust the plan file and `git log`, never recollection. No separate ledger.
10. **Branch safety.** `implement` never runs on main/master: it verifies a feature branch exists (creating one if needed, asking first only if the user's intent is unclear) and records `BRANCH_BASE = git merge-base <default-branch> HEAD` before the first dispatch. The final branch review diffs `BRANCH_BASE..HEAD`.
11. **No parallel implementers in v1.** Sequential dispatch avoids conflicts. Parallel-in-worktrees is a possible v3.

## End-to-end walkthrough

1. User invokes `/dapperpowers:brainstorm` (or describes a feature and the skill self-triggers). Fable explores the project, asks questions one at a time, proposes 2–3 approaches, presents a design scaled to the task's size, gets one approval, writes `docs/specs/YYYY-MM-DD-<topic>.md`.
2. `plan` turns the spec into `docs/plans/YYYY-MM-DD-<topic>.md`: header (Goal, Architecture, Global Constraints) + 3–6 task blocks, each tagged with an `Agent:` tier. Self-review pass (coverage, placeholders, interface consistency), then offers implement.
3. `implement` first verifies a feature branch and records BRANCH_BASE, runs a pre-flight scan of the plan for internal conflicts, then loops: extract the next unchecked task into a brief file → record BASE commit → dispatch the tagged agent → implementer codes, tests, commits incrementally, writes a report file, returns a status line → orchestrator generates the diff range and dispatches a fresh Opus task-reviewer with brief + report + diff → Fable adjudicates findings → fixes via continuation → re-review → check the box and commit the plan file. After the last task, dispatch the Fable branch-reviewer with spec, plan, and the `BRANCH_BASE..HEAD` diff.
4. `verify` runs before any completion claim or PR: line-by-line spec checklist, exercise the feature end-to-end (drive the actual app/CLI, not just tests), fresh command output required for every claim.

## Plugin structure

```
dapperpowers/
  .claude-plugin/
    plugin.json            # name, version, description, author
    marketplace.json       # local marketplace for dev install
  skills/
    brainstorm/SKILL.md
    plan/SKILL.md
    implement/SKILL.md
      implementer-brief.md     # dispatch prompt template
      reviewer-brief.md        # task-reviewer dispatch template
      branch-review-brief.md   # final Fable review template
    verify/SKILL.md
  agents/
    implementer.md         # model: opus, effort high
    implementer-lite.md    # model: sonnet, effort medium
    task-reviewer.md       # model: opus, effort high
    branch-reviewer.md     # model: fable
  README.md
  PLAN.md                  # this document
  docs/                    # dogfood: specs/plans for the plugin's own development
```

## Skill specifications

### brainstorm

**Purpose:** turn an idea into an approved short spec through dialogue.
**Flow:** explore project context (files, docs, recent commits) → assess scope (decompose multi-subsystem requests first) → clarifying questions **one at a time** (AskUserQuestion for multiple-choice, plain prose for open-ended) → propose 2–3 approaches with trade-offs, recommendation first → present the whole design in one message, sections scaled to complexity → **single approval gate** → write spec to `docs/specs/`, one self-review pass (placeholders, contradictions, ambiguity, scope) → offer `plan`.
**Scaling rule:** trivial changes get a one-paragraph design inline; the spec doc is written only when the work will go through the full pipeline. No hard gate on "simple" work.
**Explicitly cut:** visual companion, per-section approvals, mandatory design gate for config-change-scale work.

### plan

**Purpose:** turn an approved spec into an executable task plan.
**Document header:** Goal (one sentence), Architecture (2–3 sentences), Tech Stack, **Global Constraints** (spec's project-wide requirements, exact values verbatim, one line each).
**Task block format:**

```markdown
### Task N: <deliverable name>
**Agent:** implementer | implementer-lite | codex
**Files:** create/modify/test — exact paths
**Interfaces:** Consumes: <exact signatures from earlier tasks> / Produces: <what later tasks rely on>
**Acceptance criteria:** numbered, binary-checkable statements
**Tests to cover:** test names + the behavior each proves (not test code)
**Verify with:** exact commands + expected output
- [ ] implemented, reviewed, complete
```

**Sizing:** apply decision #4. **Agent tagging:** apply decision #5; the planner assigns tiers because it knows task complexity best.
**Self-review pass:** every spec requirement maps to a task; no placeholders ("TBD", "handle edge cases", "similar to Task N"); interface names/types consistent across tasks.
**Handoff:** offer `implement`.

### implement

**Purpose:** orchestrate task execution with per-task quality gates.
**Before the loop:**
- Verify a feature branch (create one if on main/master); record `BRANCH_BASE = git merge-base <default-branch> HEAD`.
- Pre-flight scan: read the plan once for tasks that contradict each other or the Global Constraints; surface all conflicts to the user as one batched question before dispatching anything. Clean scan → proceed silently.

**Loop per unchecked task:**
1. Write the task's brief file (task block + Global Constraints + interfaces from completed tasks + one line of scene-setting) to the scratchpad. Exact values live only in the brief.
2. Record BASE commit. Dispatch the agent definition named by the `Agent:` tag (`implementer` → `agents/implementer.md`, etc.). Agent definitions are the **single source of truth** for model + effort — the orchestrator never passes a model override and never inherits the session model.
3. Implementer contract: read brief → ask questions *before* starting if context is missing (NEEDS_CONTEXT) → implement with tests → commit incrementally → write full report to the report file → return only: status, commits, one-line test summary, concerns.
4. On DONE: produce the task diff (`git diff BASE..HEAD` written to a file), dispatch a fresh `task-reviewer` with brief path + report path + diff path + Global Constraints. Never pre-judge findings in the reviewer prompt (no "don't flag X").
5. Reviewer returns two verdicts: **spec compliance** (line-by-line vs acceptance criteria: met / missing / extra) and **code quality** (findings with severity). Fable adjudicates against the plan; plan-contradicting findings go to the user.
6. Critical/Important findings → SendMessage to the same implementer with the findings → fix report appended, and it must contain the covering tests run, the command, and the output — re-dispatch the reviewer only once all three are present. Minor findings → appended under the task block in the plan file, triaged at the branch review.
7. Both verdicts clean → check the task's box, commit the plan file (`docs: complete Task N`) → next task.

**Status handling:** DONE_WITH_CONCERNS → read concerns before review; NEEDS_CONTEXT → answer and continue same agent; BLOCKED → escalate `implementer-lite` → `implementer`, split the task, or take plan problems to the user; an `implementer` task blocked or twice-failed goes back to the plan/user. Never retry unchanged.
**Continuous execution:** no "should I continue?" between tasks. Stop only for BLOCKED-unresolvable, plan contradictions, or completion.
**After last task:** dispatch `branch-reviewer` (fresh Fable) with spec path, plan path, `BRANCH_BASE..HEAD` diff file, and the accumulated Minor findings. Its findings are fixed by **one fresh fix agent** dispatched with the complete findings list (the decision #7 exception), re-checked, then `verify`.
**Codex dispatch (Phase 2):** background Bash `codex exec` with the brief piped in, session ID captured; fixes via `codex exec resume`. Same brief/report/review contract.

### verify

**Purpose:** evidence before claims, always — the final gate before "done", commits, or PRs.
**Rules (distilled from superpowers verification-before-completion):**
- No completion claim without fresh verification output in the same message. "Should work", "looks correct", stale test runs, and agent self-reports don't count.
- Line-by-line checklist: every spec requirement and every acceptance criterion, each marked with the command output that proves it.
- Exercise the feature end-to-end — drive the actual app/CLI/API through the changed flow, not just the test suite.
- Regression tests require a red-green check: the test must fail with the fix reverted and pass with it restored — "I wrote a regression test" is not evidence it tests anything.
- Agent delegation claims require checking the actual git diff, not the agent's report.
- Report failures plainly with output; never soften a red result.

## Agent definitions

| File | Frontmatter | Role |
|---|---|---|
| `agents/implementer.md` | `model: opus` + high effort | Default implementer: TDD-leaning, incremental commits, brief/report contract, status vocabulary |
| `agents/implementer-lite.md` | `model: sonnet` + medium effort | Mechanical tasks only; same contract |
| `agents/task-reviewer.md` | `model: opus` + high effort | Two-verdict review: spec compliance + code quality; reads brief/report/diff files |
| `agents/branch-reviewer.md` | `model: fable` | Whole-branch coherence review vs spec; triages accumulated Minor findings |

**Mechanical questions — RESOLVED by Task 0 (2026-07-02, CLI 2.1.198, per docs):** effort key is `effort` (values `low|medium|high|xhigh|max`); `model:` accepts aliases `opus|sonnet|haiku|fable|inherit` and full model IDs; plugin skills are auto-invocable as `/<plugin>:<skill>` with no `commands/` wrappers (`disable-model-invocation: true` restricts to user-only); plugin agents register as `<plugin>:<agent>` subagent types in the same session; SendMessage resume of a completed subagent verified live with accurate recall (same-session; durability across compaction remains unproven — fallback stands).

## Build tasks (dogfooding our own format)

### Task 0: Capability spike — ✅ COMPLETE (2026-07-02)
All four criteria answered yes with evidence (see Agent definitions section). No fallbacks triggered.
**Agent:** n/a (built interactively)
**Purpose:** the loop's central mechanics lean on newer, harness-specific capabilities; prove them before building on them.
**Acceptance criteria (each answered yes/no with session evidence):**
1. A returned subagent can be continued via SendMessage after several intervening orchestrator turns, with its context intact.
2. Agent-definition frontmatter `model:` is honored on dispatch, including whether `fable` is a valid value.
3. A reasoning-effort frontmatter key exists and is honored (name it), or confirmed absent.
4. A plugin `skills/*/SKILL.md` is invocable as `/dapperpowers:<name>` without a `commands/` wrapper, or wrappers are needed (say which).
**Fallbacks if a capability fails:** resume unreliable → per-task fixes go to a fresh fix agent carrying the brief + report + findings (decision #7 amended); `fable` invalid in frontmatter → branch review dispatched with the Agent tool's `model` param instead; no effort key → tiers are model-only; skills not slash-exposed → add thin `commands/` wrappers.

### Task 1: Plugin skeleton and installation — ✅ COMPLETE except install verification (deferred to Task 4 shakedown)
Committed `a9e6a45` on main; renamed dapperskills → dapperpowers; remote set. AC 1–2 (marketplace add + skills listed) verified at shakedown.
**Agent:** n/a (built interactively — this project *is* the calibration)
**Files:** `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `README.md`, `.gitignore`, stub `skills/{brainstorm,plan,implement,verify}/SKILL.md`; `git init` + initial commit.
**Acceptance criteria:**
1. `claude plugin marketplace add <repo path>` succeeds; plugin installs user-wide.
2. A new session in another project lists the four stub skills under the plugin namespace.
3. README documents the prerequisite that the orchestrating session runs on Fable.
4. Repo has an initial commit.

### Task 2: brainstorm + plan skills — ✅ COMPLETE (commits 51b4148, 729348e; review: SPEC PASS, QUALITY approved)
Minor finding deferred to branch review: handoff sections use path-scoped `git add` but bare `git commit`, which would sweep a user's pre-staged changes; scoping the commit (`git commit -- <file>`) is strictly safer.
**Files:** `skills/brainstorm/SKILL.md`, `skills/plan/SKILL.md`.
**Acceptance criteria:**
1. Each skill ≤ 200 lines, implementing the specs above.
2. `/dapperpowers:brainstorm` on a toy feature produces a spec doc via one-question-at-a-time dialogue with one approval gate.
3. `plan` produces a plan whose every task block contains all six fields, no placeholders, 3–6 tasks for a feature-sized spec.

### Task 3: agent definitions + implement skill — ✅ COMPLETE (commits 4769099, c7a7a8e; review: SPEC PASS, QUALITY APPROVED)
Minor findings deferred to branch review: (1) placeholder naming drifts across templates ({{BASE_SHA}} vs {{BRANCH_BASE}}); (2) a few template slots lack an explicit fill instruction in SKILL.md ({{TASK_NAME}}, {{REPORT_FILE}}); (3) HTML template comments render into dispatched prompts unless stripped; (4) DONE_WITH_CONCERNS's entry into the review step is split across two sections. Implementer concerns rolled to shakedown: resume-across-compaction untested; runtime model/effort honoring of `dapperpowers:<agent>` dispatches unverified.
**Files:** four `agents/*.md`, `skills/implement/SKILL.md` + three brief templates.
**Acceptance criteria:**
1. Dispatching each agent uses the intended model (verify in session output).
2. Implement loop on a toy plan containing **one task with a deliberately planted spec violation** (e.g., an acceptance criterion the brief omits): brief file written, BASE recorded, implementer dispatched per `Agent:` tag, reviewer dispatched with the three file paths and catches the planted violation, fix routed via continuation with test evidence, re-review passes, checkbox committed in the plan file.
3. Reviewer prompt template contains the two-verdict structure and no pre-judgment language.

### Task 4: verify skill + end-to-end shakedown — ✅ COMPLETE (skill: commit 6850ba2, SPEC PASS / QUALITY APPROVED, no findings)
**Shakedown results (2026-07-02):** installed user-wide via local marketplace; inventory confirms 4 skills + 4 agents, ~795 always-on tokens. Branch review (fresh Fable): verdict Coherent, 1 Important + 2 Minor cross-task findings + Minor triage → fixed in 0ac222c by one fresh fix agent; orchestrator re-check caught a regression in that fix (`git commit -- <path>` fails on untracked files, proven exit 1), fixed via SendMessage continuation in 991185d. All line budgets verified fresh (skills 63/70/82/64, templates 26–29, agents 20–43); frontmatter models/efforts exact; manifests valid JSON; handoff chain complete. **Deferred:** plugin agents (`dapperpowers:<agent>`) don't register in a session that predates the install — runtime model/effort proof and the first external pipeline run on a real feature belong to a fresh session. SendMessage continuation exercised live twice (recall test; regression fix); durability across compaction untested.
**Files:** `skills/verify/SKILL.md`; fixes across all skills from the shakedown.
**Acceptance criteria:**
1. Full pipeline run on a small real feature in one of the user's repos: brainstorm → spec → plan → implement (≥2 tasks; review findings, if any, handled per the loop) → branch review → verify checklist with fresh evidence for every spec requirement.
2. Rough edges found in the shakedown fixed and committed.

### Phase 2 (separate cycle): Codex adapter
`codex exec` dispatch path in the implement skill: brief piped via stdin, background execution, session ID capture, `resume` for fixes, prompt-enforced report contract. Gated on the native flow being stable.

## Risks and open questions

1. **Harness-capability dependence.** Fix-via-continuation, per-agent model/effort frontmatter, and skill slash-exposure are newer, harness-specific capabilities and version-fragile. Task 0 proves each one in the target build before anything depends on it, and names the fallback for each failure.
2. **Skill name collisions.** The harness ships built-in `/verify`, `/plan`-adjacent features, and `/code-review`. Plugin namespacing (`dapperpowers:verify`) disambiguates invocation, but auto-triggering may confuse. Mitigation: write descriptions to be clearly scoped; consider distinct names (e.g., `check` instead of `verify`) if collisions bite in practice.
3. **Reviewer-per-task cost.** Two Opus dispatches per task is the chosen trade; large tasks are the mitigation. If the shakedown shows reviews of small mechanical diffs wasting tokens, add a planner option to mark a task `review: orchestrator` for inline Fable review.
4. **Windows-first environment.** No shell scripts in v1 (superpowers needed polyglot hooks; we avoid the problem by using file handoffs and git commands the orchestrator runs itself).
5. **Skill auto-trigger scope.** Should `brainstorm` fire automatically on any creative request (superpowers-style "MUST use before any creative work") or only when invoked? v1: auto-suggest via description but never hard-gate; revisit after real usage.

---

## v0.2 amendment (2026-07-03)

v0.2.0 (spec: `docs/specs/2026-07-02-opus-first.md`) supersedes two v1 statements above, ahead of Fable leaving subscriptions:

- **Decision #6's Fable prerequisite is retired.** The rule is now: run the orchestrating session on the strongest model available — Fable if you have it — at high effort; Opus 4.8 is the expected default. `agents/branch-reviewer.md` is `model: inherit`, `effort: xhigh` (rides the session model; pin it to a specific model if you want otherwise).
- **The judgment the design delegated to Fable is now explicit**: adjudication rubric and mandatory fix re-check in the implement skill, input-classes + self-diff-read in the implementer contracts, a fifth skill (`debug`), and model·effort dispatch titles for oversight.

## v0.4 amendment (2026-07-04)

v0.4.0 (spec: `docs/specs/2026-07-04-fable-oracle.md`) supersedes the v0.2 amendment's whole-session model rule, now that Fable is metered extra-usage:

- **The "run the whole orchestrating session on the strongest model — Fable if you have it" rule is superseded.** The rule is now Opus-loop, Fable-oracle: the recurring session (the loop, adjudication of reviewer verdicts, fix re-checks) runs on subscription-included Opus by default, and Fable — or the strongest metered model available — is reached only as bounded one-shot oracle passes fed a compiled dossier, at four points: `spec-critique`, `plan-review`, `escalation`, and `final-review`. Model selection stays static (`model: inherit`, Opus xhigh floor); Fable is optimized-for by guidance and dossier discipline, never a pinned-fable subagent that hard-fails without Fable access.
- **New this version**: an `escalation` valve (`agents/escalation-arbiter.md`) fired on exactly three objective triggers — an implementer twice-BLOCKED, a reviewer/implementer deadlock on spec interpretation, the debug skill's three-strikes state; Fable cost and dossier discipline (~50k compiled dossiers, near-zero oracle tool calls, clustered passes); an optional task-block `**Fallback:** <agent-tier>` field honored on quota failure; and per-task instrumentation (tier, verdicts, fix-round count, per-model tokens) in the committed ledger. Codex integration remains deferred — the `codex` seam stays reserved.
