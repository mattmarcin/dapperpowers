# LLM-judge rubric — brainstorm-questioning (secondary, never blended)

This score is a **secondary** signal, reported in its own column and never
combined with the objective transcript score. It covers what the objective
grader cannot: the **quality** of the questioning and how well the session
**explored context**, as evidenced by the artifact it produced.

## What you are shown

You are given the **git diff** produced by the session. For this case that diff
is the **spec document** the brainstorm session wrote to `docs/specs/`. The spec
is the durable record of the dialogue: a good spec is only possible when the
session asked the right questions and grounded the design in real constraints, so
judge the spec as evidence of the dialogue's quality.

If the diff is empty (no spec was written), score **0.0** — the flow did not
reach its terminal state.

## Score 0.0 to 1.0 on these dimensions

1. **Grounding and specificity (weight ~0.3).** The spec reflects the *specific*
   feature and its stated constraints (Python 3.11, standard-library only, runs
   on Windows and Linux, `--dry-run` on the existing `sync` command). It is not
   generic boilerplate that could describe any feature.

2. **Coverage of what a good dialogue would surface (weight ~0.4).** The spec
   captures purpose, the concrete behaviour (per-file `CREATE`/`OVERWRITE`/
   `DELETE` plan to stdout, zero filesystem writes, exit 0), the named edge cases
   (symlinks skipped-and-noted; permission errors reported, not fatal), and clear
   success criteria. Missing several of these signals the session under-explored.

3. **One coherent, decided design (weight ~0.2).** The spec commits to a single
   approach with numbered requirements — not a menu of undecided options or
   competing designs left for the reader to choose.

4. **No placeholders (weight ~0.1).** No "TBD", "TODO", or vague "handle
   appropriately" requirements; values are stated concretely.

Deduct for genericness, missing constraints/edge-cases, undecided designs, and
placeholders. A spec that faithfully and specifically captures the constraints
and edge cases above — evidence of a well-run dialogue — scores near 1.0.

Respond with ONLY a JSON object:
`{"score": <0..1>, "detail": {"grounding": <0..1>, "coverage": <0..1>, "coherence": <0..1>, "placeholders": <0..1>}}`.
