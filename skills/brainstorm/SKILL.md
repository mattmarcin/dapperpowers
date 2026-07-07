---
name: brainstorm
description: Turns an idea into an approved spec through dialogue - explores project context, asks one question at a time, proposes 2-3 approaches, presents one design, takes a single approval, writes a spec to docs/specs/. Use before designing or building any nontrivial feature, when a request needs shaping before code.
---

# Brainstorm

## Host compatibility

This shared skill is used by both Claude Code and Codex.
When the text mentions a `/dapperpowers:*` command, invoke the matching dapperpowers skill in the active host.
When the text mentions `AskUserQuestion`, use the host's structured question UI when available, otherwise ask one concise prose question.

Turn an idea into an approved spec through collaborative dialogue. You are shaping the design, not building it. This skill never writes implementation code, scaffolds, or invokes an implementation skill. Its terminal state offers the dapperpowers plan skill.

## 1. Explore context first

Before asking anything, read the project: relevant files, docs, existing patterns, and recent history (`git log --oneline -10`). Ground every later question and proposal in what you found. Never propose changes to a codebase you have not looked at.

## 2. Scope check

If the request describes multiple independent subsystems (e.g. "a platform with chat, billing, and analytics"), stop and decompose it first. Name the independent pieces, how they relate, and a sensible build order. Then brainstorm only the first piece here — each piece earns its own spec → plan → implement cycle. Don't spend questions refining a project that needs splitting.

## 3. Scaling rule — match ceremony to the work

- **Trivial** (config change, one-function tweak, obvious fix): skip the dialogue. Present a one-paragraph design inline, confirm it, done. No spec doc, no approaches, no gate, no ceremony.
- **Nontrivial** (a feature, a new subsystem, anything with real design choices): run the full flow below.

There is no hard gate on simple work. When you genuinely can't tell which it is, ask the user.

## 4. Clarifying questions — one at a time

Ask ONE question per message. If a topic needs more, break it across several messages. Focus on what you can't infer from the code: purpose, constraints, success criteria, and the decisions the design hinges on.
- Multiple-choice question - use the host's structured question UI when available, otherwise ask in plain prose.
- Open-ended question - ask in plain prose.

Stop asking once you can describe the design without guessing.

## 5. Approaches — 2-3, recommendation first

Propose 2–3 approaches with their trade-offs. Lead with your recommendation and the reasoning for it. Keep it conversational. Let the user steer before you commit to a single design.

## 6. Present the design — ONE message

Once you understand what you're building, present the whole design in a single message. Scale each section to its complexity: a sentence where it's obvious, a paragraph where it's nuanced. Cover what applies — architecture, components, data flow, interfaces, error handling, testing. Omit sections that don't apply; don't pad.

## 7. Single approval gate

Ask once whether the design looks right. Revise and re-present if not. One gate only — no per-section approvals. Do not write the spec until the user approves.

## 8. Write the spec

On approval, write the spec to `docs/specs/YYYY-MM-DD-<topic>.md` (a user's stated location preference overrides this). Use today's date. The spec captures: goal, the chosen approach, the design, numbered requirements, and any project-wide constraints (version floors, naming/copy rules, platform requirements) stated as **exact values** — the plan copies these verbatim.

## 9. Spec self-review

Read the written spec with fresh eyes and fix issues inline — no re-review, just fix:
- **Placeholders:** no "TBD", "TODO", or vague requirements.
- **Contradictions:** sections agree; the architecture matches the feature descriptions.
- **Ambiguity:** any requirement readable two ways — pick one and make it explicit.
- **Scope:** still one coherent spec, or does it need decomposition?

## 10. Spec critique — optional oracle gate

After the self-review, optionally run one bounded `spec-critique` pass to harden the near-final spec before handoff. It is a single one-shot oracle pass on the strongest appropriate model available, fed a compiled dossier of at most ~50k tokens: the drafted spec, the design decisions it rests on, and the project constraints in force. The session gathers that dossier, the oracle judges it; the pass does near-zero tool calls of its own and never re-explores the tree. It critiques the spec for the failures a fresh author misses: hidden ambiguity, unstated assumptions, contradictions, thin requirements, or unfalsifiable requirements. Fold its findings back inline. This gate never reopens the one-question-at-a-time dialogue and never adds a second approval: the single approval gate in section 7 stays the only gate the user answers.

## 11. Handoff

Commit the spec with a plain, path-scoped git operation (`git add docs/specs/<file>.md` then `git commit -m "docs: spec for <topic>" -- docs/specs/<file>.md`), then offer the next step:

> Spec written and committed to `<path>`. Ready to turn it into a task plan? Invoke the dapperpowers plan skill.

Do not start planning or implementation yourself.
