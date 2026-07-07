---
name: implement
description: Orchestrate plan execution with subagents - a fresh implementer and reviewer per task, fixes via continuation when supported, committed plan checkboxes as the ledger, and one whole-branch review at xhigh at the end. Use when a dapperpowers plan doc is ready to execute. Its terminal state offers the dapperpowers verify skill.
---

# Implement

## Host compatibility

This shared skill is used by both Claude Code and Codex.
When the text mentions a `/dapperpowers:*` command, invoke the matching dapperpowers skill in the active host.
Agent tier labels are portable, but each host resolves them through its own adapter.
Full read-only sandbox enforcement for Codex reviewer roles requires the optional `.codex/agents/*.toml` project adapters.
When those adapters are unavailable, the built-in fallback reviewer must be instructed to stay read-only in the rendered brief.

| Plan label | Claude agent | Codex preferred agent | Codex fallback |
|---|---|---|---|
| `implementer` | `dapperpowers:implementer` | `dapperpowers-implementer` | built-in `worker` with the implementer brief |
| `implementer-lite` | `dapperpowers:implementer-lite` | `dapperpowers-implementer-lite` | built-in `worker` with the implementer-lite contract |
| `task-reviewer` | `dapperpowers:task-reviewer` | `dapperpowers-task-reviewer` | built-in `explorer` or default agent with the reviewer brief |
| `branch-reviewer` | `dapperpowers:branch-reviewer` | `dapperpowers-branch-reviewer` | built-in `explorer` or default agent with the branch-review brief |
| `escalation-arbiter` | `dapperpowers:escalation-arbiter` | `dapperpowers-escalation-arbiter` | built-in default agent with the distilled dossier |

When older host-specific text mentions a continuation primitive, continue the same agent thread if the host supports continuation.
If continuation is not available, dispatch one fix agent with the original brief, report, diff, and accepted findings.
Only pass model overrides when the user explicitly asks for them.

Execute a dapperpowers plan by dispatching a fresh implementer per task, reviewing each task with a fresh reviewer, routing fixes back to the same implementer when the host supports continuation, and closing with one whole-branch review at xhigh. **You**, the orchestrating session, adjudicate reviewer findings against the plan. The README's Orchestrator section states the model rule for each host. You never write task code yourself, with one bounded exception below.

**Micro-fix exception.** You may apply a fix directly, without dispatching, only when ALL of these hold: (i) it is mechanical or configuration-only - a version pin, a single config value or flag, a comment, a doc line, a rename with no call sites; (ii) at most ~10 changed lines across at most 3 files; (iii) it touches no product logic, no test logic, and no interface another task consumes; (iv) you run the affected surface's verify commands afterward and capture the output as evidence, same bar as any fix re-check. Record each micro-fix as a `Micro-fix:` line under the owning task's block in the plan ledger; micro-fix commits are in scope for the final branch review like any other commit. If a micro-fix does not verify green on the first attempt, stop - revert or dispatch the owning implementer; never iterate on it yourself. When in doubt about any criterion, dispatch.

Work from the plan doc in `docs/plans/`. Read it once, in full, before anything else. If none exists, send the user to the dapperpowers plan skill.

## Primary loop, bounded oracle

The orchestrating session owns the loop, the adjudication of every reviewer verdict, and the fix re-checks. A stronger or more expensive model is reached only as a **bounded oracle pass**: a one-shot dispatch fed a compiled dossier that judges and returns, after which the loop resumes. There are four oracle points across the flow: `spec-critique`, `plan-review`, `escalation`, and `final-review`. This skill owns the last two: `escalation`, under **Status handling and escalation**, and `final-review`, the whole-branch review after the last task.

**Dossier discipline (every oracle and reviewer dispatch).** The orchestrator gathers, the oracle judges: an oracle pass does near-zero tool calls of its own. You compile the input surface into one dossier of at most ~50k tokens: the question, the acceptance criteria, curated `file:line` excerpts, any prior failed attempts reduced to their falsified hypotheses, and the constraints. The pass reasons over that dossier, not over the live tree.

**Oracle cost discipline.** Stronger oracle passes may be metered or scarce, so make every pass earn its keep: cluster temporally-adjacent oracle passes into a single session when practical, and constrain every oracle or review input surface to the compiled dossier: diff, plan, spec, and named findings. Do not ask the oracle to do speculative full-file exploration.

**Model selection is host-specific.** Claude uses the model and effort fields in `agents/*.md`. Codex custom agents use `.codex/agents/*.toml` when available, otherwise Codex built-in agents inherit the active session model. If a task block carries an optional `**Fallback:** <agent-tier>` field, honor it when a dispatch fails on quota: re-dispatch that task on the named tier rather than stalling.

## Recovery first (compaction-safe)

Conversation memory does not survive compaction; the committed plan file and `git log` do. **On every start** — and after any compaction — read the plan's task checkboxes and `git log --oneline`. A task whose box is checked is DONE: never re-dispatch it. Resume at the first unchecked task. Trust the plan file and git history over recollection; re-dispatching completed tasks is the most expensive failure there is.

## Before the loop

1. **Branch safety.** Never implement on `main`/`master`. If the current branch is one of those, create a feature branch (ask first only if the user's intent is unclear). Then record `BRANCH_BASE = git merge-base <default-branch> HEAD` — the commit the branch started from. Keep it for the final review.
2. **Pre-flight conflict scan.** Read the plan once for tasks that contradict each other or the Global Constraints, and for anything the plan mandates that the review rubric treats as a defect. Surface **all** findings to the user as **one batched question** — each beside the plan text that mandates it — before dispatching anything. Clean scan → proceed silently.

## Dispatch mechanics

- Every file handoff — brief, report, diff — is a file in your scratchpad, never pasted into a prompt. Pasted bulk stays resident in your context and is re-read every turn.
- **Agent tag to host agent:** the plan's `Agent:` field names the agent definition. Use the host compatibility table above. `codex` is reserved for a future external adapter; stop and tell the user if a plan asks for it.
- **Never pass a `model` override** on any dispatch unless the user explicitly asks. The host agent definitions or active session settings are the source of truth for model and effort.
- **Dispatch titles carry model and effort when the host exposes them.** You oversee the live agent list, so its titles are the audit surface. Use compact titles such as `[implementer high] Task 3: parser`, `[review high] Task 3`, or `[review xhigh] branch review`.
- A dispatch prompt describes one task — never paste prior-task summaries or session history into it.
- When rendering any template into a dispatch prompt, strip its leading HTML comment — that comment is authoring guidance, not part of the brief.

## The per-task loop

For each unchecked task, in order:

1. **Write the brief file.** Render `implementer-brief.md`, filling its slots from the plan: scene-setting line, the task block, the Global Constraints verbatim, and the interfaces (Consumes/Produces) from completed tasks. Write it to `…/task-N-brief.md`. Exact values (numbers, signatures, strings) live only here.
2. **Record BASE = current HEAD commit.** Dispatch the agent named by the `Agent:` tag with a one-line prompt: *"Read this brief first — it is your requirements: `…/task-N-brief.md`. Follow it exactly; write your report to `…/task-N-report.md`."*
3. **Implementer contract** (enforced by the agent definition): reads the brief → returns NEEDS_CONTEXT with questions *before* changing anything if context is missing → implements with tests → commits incrementally by explicit path → writes the full report → returns only status, commits, one-line test summary, concerns.
4. **On DONE** (or DONE_WITH_CONCERNS once its concerns are addressed), build the diff file: write `git log --oneline BASE..HEAD`, `git diff --stat BASE..HEAD`, and `git diff BASE..HEAD` to one file `.../task-N-diff.md`. Dispatch a **fresh** host task reviewer by rendering `reviewer-brief.md` (brief path + report path + diff path + BASE/HEAD + Global Constraints verbatim). Do **not** pre-judge - never tell the reviewer what not to flag or pre-rate a severity.
5. **Adjudicate the two verdicts** (spec compliance + code quality) against the plan, by four rules:
   - **Evidence-proven finding → accept.** A finding backed by executable evidence (a failing command, a reproduced case) stands; fix it.
   - **Finding contradicting the plan's text → the user decides.** Present it beside the plan text and ask which governs; don't dismiss it because the plan mandates it, and don't dispatch a plan-contradicting fix without asking.
   - **Stylistic finding → the codebase's existing convention governs.** Match what the surrounding code already does; a reviewer's taste does not override an established pattern.
   - **No finding is accepted or dismissed without its evidence.** A bare assertion — from reviewer or implementer — is not adjudicable; require the proof or set the finding aside.
6. **Route fixes.** Critical or Important findings go to the same implementer thread when the host supports continuation. If continuation is not available, dispatch one fix agent with the original brief, report, diff, and accepted findings. The fix report must contain the covering tests, the exact command, and its output. Apply the **Fix re-check** below, then **re-dispatch the reviewer only once all three are present**. Minor findings go under the task block in the plan file for branch-review triage.
7. **Both verdicts clean** → check the task's box `- [x]` (any Minor findings were already appended under its block in step 6) and record the task's **instrumentation ledger line** under its block — the agent tier it ran on, both reviewer verdicts, the fix-round count, and per-model token totals when available — then commit the plan file by explicit path: `git commit -m "docs: complete Task N" -- <plan-file>`. The committed plan file is the ledger. Then move to the next task.

## Fix re-check (before any re-review or fix-wave close)

After any fix commit — per-task (step 6) or branch-review fix wave — and before you re-dispatch a reviewer or close the wave: **read the fix diff yourself.** For every command or instruction the fix changed, name the input classes it must survive — new/untracked files, paths with spaces, empty sets, re-runs, Windows — and **live-test the riskiest one**, capturing the command and its output. Evidence precedes re-review; the implementer's report is a claim, not proof.

## Status handling and escalation

- **DONE_WITH_CONCERNS:** read the concerns before review. Address correctness/scope doubts first; note pure observations and proceed.
- **NEEDS_CONTEXT:** answer in the same agent thread when the host supports continuation. Do not restart unless continuation is unavailable.
- **BLOCKED:** never retry unchanged. An `implementer-lite` task that is BLOCKED or fails review twice re-dispatches on `implementer` (fresh brief, same requirements). An `implementer` task that is BLOCKED or twice-failed has no higher implementation tier, so it fires the **Escalation valve** below **first** (trigger i); the arbiter's decision then governs — going back to the plan or the user, or splitting the over-large task, are its possible outcomes, not a competing immediate path.
- **Escalation valve.** Fire a bounded `escalation` oracle pass on exactly three objective triggers, and no others: (i) an implementer returns BLOCKED twice on the same task, (ii) a reviewer and implementer deadlock on spec interpretation, (iii) the debug skill reaches its three-strikes state. On any of these, compile a **distilled dossier** with the failure history reduced to falsified hypotheses, or the two opposing positions with the evidence each cites, plus the acceptance criteria and constraints. Dispatch the host's dapperpowers escalation arbiter. It returns a decision artifact; apply that decision and record it. Do not invent other escalation triggers; anything outside these three stays in-loop.
- **Continuous execution:** no "should I continue?" between tasks. Stop only for an unresolvable BLOCKED, a plan contradiction needing the user, or completion.

## After the last task

1. Build the whole-branch diff: `git log/diff --stat/diff` for `BRANCH_BASE..HEAD` → one file.
2. Dispatch a **fresh** host branch reviewer at xhigh effort. This is the `final-review` oracle pass. Render `branch-review-brief.md` with the spec path, plan path, the `BRANCH_BASE..HEAD` diff file, and the accumulated Minor findings. That rendered brief is its compiled dossier; the pass judges the branch from it, not from speculative full-file exploration.
3. Its findings are the decision-#7 **exception**: route them to **one fresh host implementer** dispatched with the complete findings list as its brief. Never use one fixer per finding. That agent commits its fixes; apply the **Fix re-check** before closing the wave.
4. **Terminal state:** report what shipped and offer the final gate:

> Branch implemented and reviewed. Before claiming done or opening a PR, invoke the dapperpowers verify skill.

## Templates

- `implementer-brief.md` — rendered into the task's brief file.
- `reviewer-brief.md` — task-reviewer dispatch prompt.
- `branch-review-brief.md` — final whole-branch review dispatch prompt.

## Never

- Implement on main/master without a branch, or skip recording BRANCH_BASE.
- Re-dispatch a task the plan file already checks off.
- Pass a model override, or paste session history into a dispatch.
- Pre-judge a reviewer's findings, or skip the re-review after a fix.
- Move to the next task with an open Critical/Important finding.
- Fire an escalation on anything but the three objective triggers, or run an oracle pass on more than its compiled ~50k-token dossier.
- Use `git add -A`/`git add .` for the plan-file commit — stage it by path.
