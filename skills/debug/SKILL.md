---
name: debug
description: Systematic debugging for when a test fails unexpectedly, a bug resists its first fix, or a change triggers a regression - state a falsifiable hypothesis before editing, trace the failure to its origin instead of patching the symptom site, change one variable at a time, verify the fix red-green, and after three failed attempts stop and question the architecture. Use the moment a fix is not obvious or a first fix did not hold.
---

# Debug

## Host compatibility

This shared skill is used by both Claude Code and Codex.
When escalation is needed, route the distilled dossier to the host's dapperpowers escalation arbiter.
Claude uses `dapperpowers:escalation-arbiter`.
Codex prefers `dapperpowers-escalation-arbiter` when that project agent is available, otherwise use a built-in default agent with the distilled dossier.

A failing test is data, not an emergency. The instinct under failure — especially when a fix is not obvious — is to change the line the error points at and re-run. That patches symptoms, breeds new bugs, and burns the session. Slow down by one step: understand the failure before you touch it. Systematic debugging is faster than guess-and-check, not slower.

## The Iron Law

**No edit before a falsifiable hypothesis.** Before changing a single character, state in one sentence what you believe is broken and why — specific enough that one command could prove you wrong. "Something's off with the parser" is not a hypothesis; "the parser drops the last token because the loop stops at len-1" is. If you cannot state it, you do not understand the failure yet — keep reading, not editing.

## Read the failure

Read the whole error, not the first line: the message, the stack trace, the file and line, expected-vs-actual. The exact cause is often already printed there. Reproduce it reliably — if you cannot trigger it on demand, you cannot know when it is gone. Check what changed recently (`git diff`, `git log`); a failure that appeared just now has a cause that appeared just now.

## Trace to the origin, fix there

The line that throws is where the bad value *surfaced*, not where it *came from*. Trace backward: where did this value enter, what passed it, and where did correct become incorrect? That last point is the root cause — fix it there. A fix at the symptom site — a guard, a special-case, a swallowed error — leaves the real defect live and hides it from the next person.

## One variable at a time

Change exactly one thing, then re-run. Bundling three changes and a green result tells you nothing about which one mattered, and any of them may have added a new bug. No "while I'm here" cleanups mid-debug. Isolate, test, keep or revert, repeat.

## Verify red-green

A fix is proven only when you have watched the failure go red without it and green with it. Confirm the original symptom reproduces, apply the fix, confirm that exact symptom is gone — then run the surrounding tests to prove you broke nothing else. A test that passes before and after your change was never testing the bug.

## After three failed fixes, stop

Count your attempts. Three fixes that each failed — or each moved the failure somewhere new — is not a fourth-fix problem; it signals the hypothesis or the architecture is wrong. Stop guessing and question the design: is this shape sound, or kept only by inertia? A fourth blind fix is thrashing.

**In a subagent, return BLOCKED — don't thrash.** Hand back what you established: the failure, the hypotheses you ruled out and how, the diffs you tried and their results. What you learned is worth more to the orchestrator than a fourth guess committed blind.

That BLOCKED is also a signal upward. A subagent reaching this three-strikes state is one of the orchestrator's three escalation triggers, alongside a task twice-returned BLOCKED and a reviewer/implementer deadlock on spec interpretation. Route the distilled failure history, reduced to its falsified hypotheses, to the host's dapperpowers escalation arbiter. You do not fire that valve from here: you return BLOCKED cleanly and let the loop escalate.

## Red flags — stop and return to the hypothesis

- "Quick fix now, understand it later."
- Editing the line the error points at without tracing where the value came from.
- Bundling several changes into one run.
- "It passes now" without having watched it fail first.
- A fix that adds a guard or swallows the error instead of correcting the source.
- Reaching for fix #4 after three failed attempts.
