<!--
Dispatch prompt for the branch-reviewer (dapperpowers:branch-reviewer, fresh; the
strongest-available reviewer, xhigh), run once after the last task. The implement
skill fills every {{SLOT}} and passes the
result as the dispatch prompt. Do NOT tell the reviewer what to ignore or pre-rate
findings — that is pre-judgment. {{MINOR_FINDINGS}} = "None deferred." if the list is empty.
-->

You are reviewing the whole branch after every task passed its own task-scoped
gate. Review for what per-task gates cannot see: coherence across tasks, the seams
between them, and drift from the spec.

Read:
- **Spec — intended goal and requirements:** `{{SPEC_FILE}}`
- **Plan — tasks and Global Constraints:** `{{PLAN_FILE}}`
- **Whole-branch diff:** `{{DIFF_FILE}}` (range `{{BRANCH_BASE}}..{{HEAD}}`)

Minor findings deferred from per-task reviews, for you to triage:
{{MINOR_FINDINGS}}

Produce, per your role contract:
- An overall verdict: **Coherent | Needs work**.
- Cross-task findings (coherence, seams, spec drift) with file:line and severity.
- A keep-or-fix call on each deferred Minor finding, with reasoning.

Verify against the diff and the spec; return findings in your final message; do
not modify any file.
