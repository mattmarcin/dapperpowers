---
name: verify
description: Evidence before claims - a line-by-line spec and acceptance-criteria checklist with fresh command output per item, an end-to-end exercise of the actual app/CLI/API, red-green regression checks, and agent-delegation claims checked against the git diff. Use before claiming any work complete, fixed, or passing, before committing or opening a PR, and whenever a dapperpowers implement run finishes.
---

# Verify

Verification is a stance, not a step you tack on at the end. It is the final gate before "done", before a commit, before a PR — and it is where an implement run lands. Claiming work complete without proving it is not efficiency; it is a false report you pay for later at a higher price. Your job here is to convert every claim into evidence in the same breath you make it.

## The Iron Law

**No completion claim without fresh verification output in the same message.** If you did not run the command in *this* message, you cannot state its result. "Should work", "looks correct", a test run from earlier, an agent's success report — none of these are evidence. Paraphrases and mere implications of success are still claims and still bound by this rule.

## The gate — run before any claim

1. **Identify** the command whose output would prove the claim.
2. **Run** it now, in full — not a subset, not from memory.
3. **Read** the whole output: exit code, failure count, the actual lines.
4. **Claim only what the output confirms, and show that output beside the claim.** If it does not confirm, state the real status instead.

Skipping a step is not verifying — it is guessing with confidence.

## Claim → what proves it

| Claiming... | Requires (fresh, this message) | Not evidence |
|---|---|---|
| Tests pass | the test command's output: 0 failures | a prior run, "should pass now" |
| Build / lint clean | that tool's own output: exit 0 / 0 errors | the other tool passing |
| A requirement is met | its checklist line, ticked with output | the suite being green |
| A bug is fixed | the original symptom re-exercised and gone | code changed, so "assumed fixed" |
| A regression test works | the red-green cycle observed | it passed once |
| The feature is done | the real app/CLI/API driven through the flow | tests alone |
| An agent did the work | the git diff shows it | the agent reported success |

## The checklist

Produce it line by line: **every spec requirement and every acceptance criterion**, each on its own row with the exact command run and its output. A criterion with no fresh output beside it is unmet — not "probably fine". Copy the acceptance criteria from the plan verbatim so nothing is quietly dropped. Keep the proving commands cross-platform (git, the project's own test/build runner) — no throwaway shell scripts.

## Drive it end-to-end

Passing tests are necessary, not sufficient: a suite exercises what you thought to test; the feature is what the user actually runs. Start the app, call the endpoint, run the CLI, walk the changed path by hand — and paste back what it returned. Never let "the tests are green" stand in for having exercised the feature.

## Red-green on every regression test

A regression test counts only once you have watched it *fail without the fix and pass with it*: revert the fix, run the test, confirm it fails; restore the fix, run it, confirm it passes. A test that passes both ways proves nothing. "I wrote a regression test" is not evidence that it tests anything.

## Trust the diff, not the report

When a subagent says it did something, verify against the actual `git diff` / `git log` and the changed files — never the report. A report is a claim; the diff is the evidence. This is why the implement loop reviews the diff and not the implementer's word — hold the same bar here.

## Report failures plainly

A red result is information, not a setback. State it with its output, unsoftened: no "just a minor thing", no rounding a partial pass up to done, no burying the one failure under six passes. A failure surfaced now is far cheaper than one shipped. If verification is incomplete, say exactly what remains unproven.

## Red flags — stop and run the command

- "Should", "probably", "seems to", "I'm confident" standing in for output.
- "Great!" / "Perfect!" / "Done!" typed before anything was run.
- About to commit, push, or open a PR with no fresh output in the message.
- Taking an agent's success report at face value.
- Ticking a criterion from memory instead of from a command.
- Being tired and wanting the task over — exhaustion is not evidence.

When every spec requirement and acceptance criterion carries fresh, passing output and the feature has been driven end-to-end, the work is verified — say so, with the evidence. Until then, it is not done.
