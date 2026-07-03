# Case-authoring contract

Every case is a directory under `evals/cases/<name>/`. The runner discovers a
directory as a case iff it contains a `case.yaml`. `<name>` is the case's
identifier (used by `--case <glob>`). This is the exact contract the runner
(`evals/run.py`) consumes — author to it precisely.

```
evals/cases/<name>/
  case.yaml          # required — config (see below)
  prompt.md          # required — the prompt handed to `claude -p`
  scaffold.py        # optional — seeds the fixture (see signature)
  graders/
    objective.py     # optional — objective grader script
    criteria.md      # optional — LLM-judge rubric
    ...              # any held-out tests / helpers the grader needs
```

## `case.yaml`

Parsed by a **minimal YAML subset** parser in `run.py` (stdlib-only; not full
YAML). Stay within the supported shapes below.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `arms` | list of `plugin` / `baseline` | `[plugin]` | Which arms to run. |
| `model` | string | `opus` | Model for **both** arms (`opus`, `haiku`, …). |
| `trials` | int | `1` | Trials per arm (overridable by `--trials`). |
| `timeout_seconds` | int | `1800` | Per-invocation subprocess timeout. |
| `max_budget_usd` | float | *(none)* | Per-invocation cost cap → `claude --max-budget-usd`. |
| `scaffold` | string | *(none)* | Filename of the scaffold script (usually `scaffold.py`). Omit for no fixture seeding. |
| `graders` | mapping | *(none)* | `objective:` and/or `judge:` (paths relative to the case dir). |
| `engagement_greps` | list of string | `[]` | Regexes searched against the transcript to detect pipeline engagement. |

### Supported YAML subset

- `key: scalar` — scalars are string, int, float, `true`/`false`, or `null`
  (also `~`, empty). Quote strings that look like numbers/bools.
- Block mappings, nested (2-space indent), e.g. `graders:` with indented keys.
- Block sequences of scalars: `- item` lines.
- Inline flow sequences: `key: [a, b, c]`.
- `#` comments — whole-line and inline (after whitespace, outside quotes).

Not supported: anchors, multi-line scalars, flow mappings (`{a: 1}`), sequences
of mappings. Keep values simple.

### Example

```yaml
# evals/cases/rate-limiter/case.yaml
arms: [plugin, baseline]
model: opus
trials: 1
timeout_seconds: 1800
max_budget_usd: 8.0
scaffold: scaffold.py
graders:
  objective: graders/objective.py
  judge: graders/criteria.md
engagement_greps:
  - "dapperpowers:brainstorm"
  - "dapperpowers:plan"
  - "Skill(dapperpowers"
```

## `prompt.md`

The full text handed to `claude -p`. For cases that need dialogue (e.g.
brainstorm), embed a **persona block** — an "answers to any questions you would
ask: …" section — so the pipeline runs unattended. Traps/constraints for outcome
cases go here too.

## `scaffold.py`

Optional. Must define exactly:

```python
from pathlib import Path

def scaffold(fixture_dir: Path) -> None:
    """Seed files into the (already-created, empty) fixture directory.
    fixture_dir is guaranteed to be under the OS temp root. Do NOT git-init —
    the runner git-inits and commits the seed after this returns."""
    ...
```

The runner imports this module and calls `scaffold(fixture_dir)` before the seed
commit. Anything the scaffold writes becomes the seed; anything the model
changes shows up in the captured diff. Ship a `--self-test` in the scaffold (or a
sibling test) that proves the seeded state is what you expect.

## Grader contract

### Objective grader (`graders.objective`, primary)

Invoked as a subprocess:

```
<python> <objective_script> <fixture_dir> <result_json_path> <transcript_path>
```

- `argv[1]` — fixture directory (the post-run working tree).
- `argv[2]` — path to the captured `claude` result JSON.
- `argv[3]` — path to the session transcript `.jsonl`, or **empty string `""`**
  when no transcript was located. Always 3 args; handle the empty case.

It must print **only** a JSON object to stdout:

```json
{"score": 0.0, "detail": {"existing_suite": 1, "trap_regression": 0}}
```

`score` is `0..1`. `detail` is a free-form breakdown. Non-zero exit / non-JSON
stdout is recorded as an ungraded trial (`objective_score: null`), not a crash.
Held-out tests must live under `graders/` (never copied into the fixture) so the
model can't see them. Give each grader a `--self-test` that asserts known scores
on canned inputs.

### LLM judge (`graders.judge`, secondary — never blended)

If `graders.judge` points at a `criteria.md`, the runner makes **one**
`claude -p --model haiku` call over the case diff + that rubric and parses a
`{"score": 0..1, "detail": {...}}` reply. This score is reported in a **separate
column** and is **never** combined with the objective score. Write `criteria.md`
as a plain-language rubric.

## Engagement detection

`engagement_greps` are Python regexes searched against the session transcript
(falling back to the diff + result text if no transcript is found). If **any**
pattern matches, the trial is marked `engaged: true`. Use patterns that appear
when the dapperpowers pipeline actually triggers (skill activation, subagent
dispatch, characteristic phrasing). Engagement is a per-trial metric, most
meaningful for the `plugin` arm.

## Isolation & safety (inherited from the runner)

- Fixtures are always created under the OS temp root; the runner refuses any
  other working dir. `--dangerously-skip-permissions` runs only there.
- Baseline isolation uses Strategy B (disable/enable the installed dapperpowers
  around the run) — see [`../README.md`](../README.md).
