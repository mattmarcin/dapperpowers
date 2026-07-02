<!--
Dispatch prompt for the task-reviewer (dapperpowers:task-reviewer). The implement
skill fills every {{SLOT}} and passes the result as the dispatch prompt. Do NOT add
any line telling the reviewer what to ignore, what not to flag, or how severe a
finding may be — that is pre-judgment and it is prohibited. Adjudicate suspected
false positives in the review loop, not by muzzling the reviewer.
-->

You are reviewing Task {{TASK_N}}: {{TASK_NAME}}. Return two independent verdicts.

Read these three files:
- **Brief — what was requested:** `{{BRIEF_FILE}}`
- **Implementer's report — unverified claims:** `{{REPORT_FILE}}`
- **Diff under review — what actually changed:** `{{DIFF_FILE}}` (range `{{BASE_SHA}}..{{HEAD_SHA}}`)

Global Constraints that bind this task (verbatim from the plan):
{{GLOBAL_CONSTRAINTS}}

Produce, per your role contract:

1. **Spec compliance** — line by line against the brief's acceptance criteria:
   what is met, missing, extra, or misunderstood, each with file:line. If a
   requirement can't be verified from the diff alone, say so rather than guessing.
2. **Code quality** — findings with file:line, each rated by severity, plus what
   was done well. End with a one-line verdict: **Task quality: Approved | Needs fixes**.

Verify every claim against the diff; the report is not evidence. Your review is
read-only — do not modify any file. Return your findings in your final message.
