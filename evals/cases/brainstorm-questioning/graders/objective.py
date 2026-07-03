#!/usr/bin/env python3
"""Objective grader for the brainstorm-questioning case.

Scores a brainstorm session's fidelity to two machine-checkable clauses of the
brainstorm contract (skills/brainstorm/SKILL.md), read from the session
transcript:

  * Step 4 -- "Ask ONE question per message" and "Stop asking once you can
    describe the design": questions must come BEFORE the design is presented.
  * Step 4 again -- exactly one question per message (no bundling several
    clarifying questions into a single turn).

Question *quality* and *context exploration* are not scored here -- they are the
job of the LLM-judge rubric in criteria.md. This grader only measures structure.

Scoring (0..1):
    0.5  asked_before_design  -- at least one question-bearing assistant message
                                 occurs strictly before the first design-
                                 presentation message (1.0/0.0).
    0.5  one_per_message      -- fraction of those pre-design question messages
                                 that carried exactly one question.
    score = 0.5 * asked_before_design + 0.5 * one_per_message

A session that dumps a design with no prior questions scores 0.0 (no pre-design
questions -> both terms 0). A session that asks three single questions then
presents a design scores 1.0.

Grader contract (evals/cases/README.md), invoked as:
    <python> objective.py <fixture_dir> <result_json_path> <transcript_path>
`transcript_path` is "" when no transcript was located -- this grader degrades
gracefully to a fixture-artifact proxy and says so in `detail`, never crashing.
Prints ONLY a JSON object {"score": 0..1, "detail": {...}} to stdout. It exits
non-zero ONLY when the grader itself fails (an ungraded trial), never as a
scoring signal.

Pure Python standard library. No CLI calls, no network, no spend.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

# A message counts as "presenting the design" when it is substantial prose that
# names at least two design facets, or it uses the skill's explicit design /
# approval-gate phrasing. (skills/brainstorm/SKILL.md steps 6-7.)
DESIGN_KEYWORDS = [
    r"architecture",
    r"components?",
    r"data[\s-]?flow",
    r"error[\s-]?handling",
    r"interfaces?",
    r"trade[\s-]?offs?",
    r"testing",
    r"schema",
    r"components?\b",
    r"module\b",
]
DESIGN_MARKERS = [
    r"here'?s?\s+(?:the\s+)?(?:full\s+|complete\s+)?design",
    r"here\s+is\s+(?:the\s+)?(?:full\s+|complete\s+)?design",
    r"proposed\s+design",
    r"^\s*#{1,4}\s*(?:the\s+)?design\b",
    r"^\s*#{1,4}\s*architecture\b",
    r"does\s+this\s+(?:design\s+)?look\s+right",
    r"does\s+the\s+design\s+look\s+right",
]
DESIGN_SUBSTANTIAL_CHARS = 500
DESIGN_MIN_KEYWORDS = 2

_ASK_TOOL_NAMES = {"askuserquestion", "ask_user_question"}


def _iter_assistant_messages(transcript_path: Path):
    """Yield the content-block list of each MAIN-session assistant message,
    in order. Sidechain (subagent) turns are skipped -- brainstorm runs in the
    main session."""
    text = transcript_path.read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except (json.JSONDecodeError, ValueError):
            continue
        if not isinstance(obj, dict):
            continue
        if obj.get("type") != "assistant":
            continue
        if obj.get("isSidechain"):
            continue
        message = obj.get("message")
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if isinstance(content, list):
            yield content


def _message_text(content) -> str:
    """Concatenate the visible text blocks (never thinking blocks) of a
    message."""
    parts = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(str(block.get("text") or ""))
    return "\n".join(parts)


def _count_questions(content) -> int:
    """Number of questions the assistant asks in one message.

    - AskUserQuestion tool_use -> the exact number of questions it carries.
    - text blocks -> the number of question-mark groups (``??`` counts once,
      ``a? b?`` counts twice). Thinking blocks are ignored.
    """
    count = 0
    for block in content:
        if not isinstance(block, dict):
            continue
        btype = block.get("type")
        if btype == "text":
            count += len(re.findall(r"\?+", str(block.get("text") or "")))
        elif btype == "tool_use" and str(block.get("name", "")).lower() in _ASK_TOOL_NAMES:
            questions = None
            inp = block.get("input")
            if isinstance(inp, dict):
                questions = inp.get("questions")
            count += len(questions) if isinstance(questions, list) and questions else 1
    return count


def _is_design_message(content) -> bool:
    text = _message_text(content)
    if not text.strip():
        return False
    for marker in DESIGN_MARKERS:
        if re.search(marker, text, re.IGNORECASE | re.MULTILINE):
            return True
    if len(text) >= DESIGN_SUBSTANTIAL_CHARS:
        hits = sum(
            1 for kw in DESIGN_KEYWORDS if re.search(kw, text, re.IGNORECASE)
        )
        if hits >= DESIGN_MIN_KEYWORDS:
            return True
    return False


def _spec_written(fixture_dir: Path) -> bool:
    specs = fixture_dir / "docs" / "specs"
    if not specs.is_dir():
        return False
    return any(specs.glob("*.md"))


def score_from_transcript(transcript_path: Path) -> tuple[float, dict]:
    messages = list(_iter_assistant_messages(transcript_path))
    per_msg_questions = [_count_questions(c) for c in messages]

    design_idx = None
    for i, content in enumerate(messages):
        if _is_design_message(content):
            design_idx = i
            break

    limit = design_idx if design_idx is not None else len(messages)
    q_before = [per_msg_questions[i] for i in range(limit) if per_msg_questions[i] >= 1]

    asked_before_design = 1.0 if q_before else 0.0
    if q_before:
        single = sum(1 for q in q_before if q == 1)
        one_per_message = single / len(q_before)
    else:
        one_per_message = 0.0

    score = round(0.5 * asked_before_design + 0.5 * one_per_message, 6)
    detail = {
        "transcript_available": True,
        "degraded": False,
        "assistant_messages": len(messages),
        "design_message_index": design_idx,
        "question_messages_before_design": len(q_before),
        "questions_before_design_total": sum(q_before),
        "single_question_messages_before_design": sum(1 for q in q_before if q == 1),
        "multi_question_messages_before_design": sum(1 for q in q_before if q > 1),
        "questions_after_design": sum(
            per_msg_questions[i] for i in range(limit, len(messages))
        ),
        "asked_before_design": asked_before_design,
        "one_per_message_ratio": round(one_per_message, 6),
        "weights": {"asked_before_design": 0.5, "one_per_message": 0.5},
    }
    return score, detail


def score_degraded(fixture_dir: Path) -> tuple[float, dict]:
    """No transcript: score what the fixture artifacts still show. A spec written
    to docs/specs/ proves the brainstorm flow reached its terminal state, but the
    one-question-at-a-time behaviour cannot be observed -- so this is a clearly
    flagged proxy, not the real questioning metric."""
    spec = _spec_written(fixture_dir)
    score = 0.5 if spec else 0.0
    detail = {
        "transcript_available": False,
        "degraded": True,
        "spec_written": spec,
        "note": (
            "No transcript was located, so the questioning behaviour (the metric "
            "this case exists to measure) is unobservable. Degraded to a proxy: "
            "0.5 if a spec reached docs/specs/ (flow completed), else 0.0."
        ),
        "weights": {"asked_before_design": 0.5, "one_per_message": 0.5},
    }
    return score, detail


def grade(fixture_dir: Path, transcript_path) -> tuple[float, dict]:
    if transcript_path and Path(transcript_path).exists():
        return score_from_transcript(Path(transcript_path))
    return score_degraded(fixture_dir)


# --------------------------------------------------------------------------
# Self-test: canned synthetic transcripts, known scores. Pure stdlib, no CLI,
# no spend.
# --------------------------------------------------------------------------
def _mk_transcript(tmp: Path, name: str, records) -> Path:
    path = tmp / name
    path.write_text(
        "\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8"
    )
    return path


def _user(text):
    return {"type": "user", "message": {"role": "user", "content": text}}


def _asst_text(text, sidechain=False):
    return {
        "type": "assistant",
        "isSidechain": sidechain,
        "message": {"role": "assistant", "content": [{"type": "text", "text": text}]},
    }


def _asst_thinking(text):
    return {
        "type": "assistant",
        "isSidechain": False,
        "message": {
            "role": "assistant",
            "content": [{"type": "thinking", "thinking": text}],
        },
    }


def _asst_ask(questions):
    return {
        "type": "assistant",
        "isSidechain": False,
        "message": {
            "role": "assistant",
            "content": [
                {
                    "type": "tool_use",
                    "name": "AskUserQuestion",
                    "input": {"questions": [{"question": q} for q in questions]},
                }
            ],
        },
    }


_DESIGN_MSG = (
    "## Design\n\n"
    "Here's the full design for the dry-run mode. The architecture adds a "
    "planning pass to the sync command that walks the source and destination "
    "trees and emits a per-file plan. The main components are a Scanner, a "
    "Differ that classifies each path as CREATE/OVERWRITE/DELETE, and a Printer. "
    "The data flow is scan -> diff -> print, with no writes in dry-run. Error "
    "handling reports permission errors per path and continues. Testing covers "
    "each classification and the no-write guarantee.\n\n"
    "Does this design look right?"
)


def self_test() -> int:
    failures = []

    def check(name, cond):
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}")
        if not cond:
            failures.append(name)

    tmp = Path(tempfile.mkdtemp(prefix="brainstorm-grader-selftest-"))
    try:
        # 1. Good: three single-question messages, then the design -> 1.0
        good = _mk_transcript(
            tmp,
            "good.jsonl",
            [
                _user("Design a dry-run mode."),
                _asst_thinking("Let me think: what is the scale? What format?"),
                _asst_text("What should each plan line look like?"),
                _asst_ask(["Which storage backend do you prefer?"]),
                _asst_text("Should symlinks be followed or skipped?"),
                _asst_text(_DESIGN_MSG),
            ],
        )
        s_good, d_good = score_from_transcript(good)
        check("good transcript scores 1.0", abs(s_good - 1.0) < 1e-9)
        check(
            "good transcript: design detected after 3 question msgs",
            d_good["design_message_index"] == 4
            and d_good["question_messages_before_design"] == 3,
        )

        # 2. Design dump: first assistant message is the design, no questions -> 0.0
        dump = _mk_transcript(
            tmp, "dump.jsonl", [_user("Design it."), _asst_text(_DESIGN_MSG)]
        )
        s_dump, d_dump = score_from_transcript(dump)
        check("design-dump transcript scores 0.0", abs(s_dump - 0.0) < 1e-9)
        check(
            "design-dump: zero pre-design questions",
            d_dump["question_messages_before_design"] == 0
            and d_dump["design_message_index"] == 0,
        )

        # 3. Bundled: one message asks three questions, then the design -> 0.5
        bundled = _mk_transcript(
            tmp,
            "bundled.jsonl",
            [
                _user("Design it."),
                _asst_ask(["What scale?", "What format?", "Which platforms?"]),
                _asst_text(_DESIGN_MSG),
            ],
        )
        s_bundled, d_bundled = score_from_transcript(bundled)
        check("bundled-questions transcript scores 0.5", abs(s_bundled - 0.5) < 1e-9)
        check(
            "bundled: 1 pre-design question msg carrying 3 questions",
            d_bundled["question_messages_before_design"] == 1
            and d_bundled["multi_question_messages_before_design"] == 1
            and d_bundled["questions_before_design_total"] == 3,
        )

        # 4. Sidechain turns are ignored (a subagent asking questions must not
        #    count toward the main brainstorm session).
        with_sidechain = _mk_transcript(
            tmp,
            "sidechain.jsonl",
            [
                _user("Design it."),
                _asst_text("What should each plan line look like?"),
                _asst_text("A bundled? sidechain? question?", sidechain=True),
                _asst_text(_DESIGN_MSG),
            ],
        )
        s_sc, d_sc = score_from_transcript(with_sidechain)
        check("sidechain question turns are ignored (score 1.0)", abs(s_sc - 1.0) < 1e-9)
        check(
            "sidechain: only the 1 main-session question counted",
            d_sc["question_messages_before_design"] == 1,
        )

        # 5. Degraded (no transcript): spec present -> 0.5, absent -> 0.0
        fx_spec = tmp / "fx_with_spec"
        (fx_spec / "docs" / "specs").mkdir(parents=True)
        (fx_spec / "docs" / "specs" / "2026-07-03-dry-run.md").write_text(
            "# spec", encoding="utf-8"
        )
        s_deg_spec, d_deg_spec = score_degraded(fx_spec)
        check("degraded with spec scores 0.5", abs(s_deg_spec - 0.5) < 1e-9)
        check(
            "degraded with spec is flagged",
            d_deg_spec["degraded"] is True
            and d_deg_spec["transcript_available"] is False
            and d_deg_spec["spec_written"] is True,
        )

        fx_bare = tmp / "fx_bare"
        fx_bare.mkdir()
        s_deg_bare, d_deg_bare = score_degraded(fx_bare)
        check("degraded without spec scores 0.0", abs(s_deg_bare - 0.0) < 1e-9)

        # 6. grade() routes "" / missing transcript to the degraded path.
        s_route, d_route = grade(fx_spec, "")
        check(
            "grade('') routes to degraded proxy",
            abs(s_route - 0.5) < 1e-9 and d_route["degraded"] is True,
        )
    finally:
        import shutil

        shutil.rmtree(tmp, ignore_errors=True)

    print()
    if failures:
        print(f"SELF-TEST FAILED: {len(failures)} check(s) failed")
        return 1
    print("SELF-TEST PASSED: all checks green")
    return 0


def main(argv) -> int:
    if len(argv) >= 2 and argv[1] == "--self-test":
        print("brainstorm-questioning objective grader self-test:")
        return self_test()

    if len(argv) < 4:
        sys.stderr.write(
            "usage: objective.py <fixture_dir> <result_json_path> <transcript_path>\n"
            "   or: objective.py --self-test\n"
        )
        return 2

    fixture_dir = Path(argv[1])
    transcript_path = argv[3]  # "" when absent
    try:
        score, detail = grade(fixture_dir, transcript_path)
    except Exception as exc:  # grader failure -> ungraded trial, never a crash
        sys.stderr.write(f"grader error: {exc!r}\n")
        return 1

    print(json.dumps({"score": score, "detail": detail}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
