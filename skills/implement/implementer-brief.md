<!--
Template for a task's brief file. The implement skill renders it — filling every
{{SLOT}} — and writes the result to the task's brief file in the scratchpad. The
implementer reads that file first; the dispatch prompt only points at it. Leave no
{{SLOT}} unfilled. Interfaces = "None — this is the first task." when nothing precedes it.

This rendered brief is the implementer's compiled dossier: keep it self-contained and
bounded (~50k tokens). Fill the slots with curated file:line excerpts and the exact
values the task needs, not the whole tree — the implementer works from this dossier,
not from speculative full-file exploration.
-->

# Task Brief: {{TASK_NAME}}

{{SCENE}}

## Your task

{{TASK_BLOCK}}

## Global Constraints (every task inherits these)

{{GLOBAL_CONSTRAINTS}}

## Interfaces from completed tasks

{{INTERFACES}}

## Reporting

Follow your role contract: read this brief in full, ask NEEDS_CONTEXT questions
before changing anything if it is insufficient, implement with the tests named
above, and commit incrementally by explicit path. Write your full report to
`{{REPORT_FILE}}` and return only your status line.
