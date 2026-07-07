---
name: plan
description: Turns an approved spec into an executable task plan - a header with Goal, Architecture, Tech Stack, and Global Constraints, then 3-6 large task blocks each carrying files, interfaces, acceptance criteria, tests, verify commands, and an agent tier. Use after a spec is approved, before implementation.
---

# Plan

## Host compatibility

This shared skill is used by both Claude Code and Codex.
When the text mentions a `/dapperpowers:*` command, invoke the matching dapperpowers skill in the active host.
Agent tier names in plans are portable labels.
Claude resolves them through `agents/*.md`.
Codex prefers `.codex/agents/*.toml` when those project agents are available, and otherwise falls back to built-in agents with rendered briefs.

Turn an approved spec into a task plan a fresh implementer agent can execute without making design decisions. The spec says *what*; the plan says *who builds what, in what order, verified how*, and never contains implementation code. Its terminal state offers the dapperpowers implement skill.

## Input

Work from the approved spec in `docs/specs/`. If no spec exists, send the user to the dapperpowers brainstorm skill first. Do not invent requirements. Read the spec in full before drafting.

## Document header

Start the plan with:
- **Goal** — one sentence.
- **Architecture** — 2–3 sentences on the approach.
- **Tech Stack** — key technologies and libraries.
- **Global Constraints** — the spec's project-wide requirements (version floors, dependency limits, naming/copy rules, platform requirements), one line each, exact values copied **verbatim** from the spec. Every task implicitly inherits this section, so it lives here once.

## Task sizing — 3-6 large tasks

A task is the smallest independently-verifiable deliverable and the largest unit an implementer can finish before context degrades. Practical band: a coherent subsystem or vertical slice, ~2–10 files, its own test surface, one unambiguous definition of done. A typical feature is **3–6 tasks**.
- **Split** when two chunks could be accepted or rejected independently, need different agent tiers, or could run in parallel.
- **Merge** when reviewing one chunk requires imagining the other.

Fold setup, configuration, scaffolding, and documentation into the task whose deliverable needs them — never as standalone tasks.

## Agent tiers

Tag every task with an `Agent:` field. You assign the tier because you know each task's complexity best.
- `implementer` - the default. Use for anything requiring judgment.
- `implementer-lite` - mechanical work only: renames, migrations, and boilerplate with exact specs.
- `codex` - external adapter, Phase 2. Reserve unless the user directs it.

There is no haiku tier. If a task would need more judgment than `implementer` gives, the design decision belongs back in this plan — resolve it now; don't defer it to the implementer.

## Task block format

Every task uses exactly this shape:

```markdown
### Task N: <deliverable name>
**Agent:** implementer | implementer-lite | codex
**Files:** create/modify/test — exact paths
**Interfaces:** Consumes: <exact signatures from earlier tasks> / Produces: <what later tasks rely on>
**Acceptance criteria:** numbered, binary-checkable statements
**Tests to cover:** test names + the behavior each proves (not test code)
**Verify with:** exact commands + expected output
**Fallback:** <agent-tier>  <!-- optional -->
- [ ] implemented, reviewed, complete
```

All six fields above plus the checkbox are required on every task; `**Fallback:**` is the one optional field.
- **Interfaces** is how an implementer who sees only their own task learns the exact names and types neighboring tasks expose. Use real signatures, not descriptions.
- **Acceptance criteria** must be binary — each statement is either demonstrably true or not.
- **Tests to cover** names tests and the behavior each proves; it is not test code.
- **Verify with** gives commands the orchestrator can run and the output that means pass.
- **Fallback** (optional) names an `<agent-tier>` to re-dispatch this task on if its primary dispatch fails on quota. It is forward-scaffolding: the implement skill already honors it, but its active use is deferred to the codex phase, so leave it off unless a task genuinely needs a named fallback tier. Its presence never relaxes the six required fields.

## No placeholders

These are plan failures — never write them:
- "TBD", "TODO", "implement later", "fill in details".
- "Add appropriate error handling" / "add validation" / "handle edge cases" — name the specific cases instead.
- "Write tests for the above" without naming the tests and the behaviors they prove.
- "Similar to Task N" — restate it in full; tasks are read in isolation and often out of order.
- References to types, functions, or files not defined in any task or the spec.

## Self-review pass

After drafting the whole plan, re-read the spec with fresh eyes and fix issues inline (no re-review):
1. **Coverage:** every spec requirement maps to a task. List gaps and add tasks for them.
2. **Placeholders:** scan for the patterns above. Fix each.
3. **Interface consistency:** names and types in later tasks' Consumes match earlier tasks' Produces exactly. A `clearLayers()` in Task 3 that becomes `clearFullLayers()` in Task 7 is a bug.

## Plan review — optional oracle point

After the self-review, optionally run one bounded `plan-review` pass over the drafted plan and any genuine architecture forks it leaves open. A fork is a real design branch the plan could take two ways, not a choice already settled. It is a single one-shot oracle pass on the strongest appropriate model available, fed a compiled dossier of at most ~50k tokens: the plan, the spec's goal and constraints, and the competing options at each fork. The session gathers that dossier, the oracle judges it; the pass does near-zero tool calls of its own and never re-explores the tree. It pressure-tests the task boundaries, the interfaces between tasks, and each fork's trade-offs. Fold its findings back inline by resolving forks into the plan, never by deferring a design decision to an implementer.

## Handoff

Write the plan to `docs/plans/YYYY-MM-DD-<topic>.md` (a user's location preference overrides this), commit it with a plain, path-scoped git operation (`git add docs/plans/<file>.md` then `git commit -m "docs: plan for <topic>" -- docs/plans/<file>.md`), then offer:

> Plan written and committed to `<path>` with N tasks. Ready to build? Invoke the dapperpowers implement skill.

Do not start implementation yourself.
