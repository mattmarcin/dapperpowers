#!/usr/bin/env python3
"""dapperpowers eval runner (v0.3.0).

A/B eval harness that measures, per case: quality score, dollars, and minutes
for the `plugin` arm (dapperpowers loaded via ``--plugin-dir``) versus a
no-plugin `baseline` arm, over N trials, using documented headless
``claude -p --output-format json`` primitives.

Design constraints (see docs/specs/2026-07-03-eval-suite.md):
  * Python 3 standard library only. Windows-first: ``pathlib`` everywhere, no
    bash-isms, no POSIX-only assumptions.
  * ``--dangerously-skip-permissions`` is used ONLY inside scaffolded temp
    fixtures. The runner hard-refuses any working dir outside the OS temp root.
  * Objective scores and LLM-judge scores are NEVER blended. Cost figures come
    from the CLI's reported ``total_cost_usd`` and are never estimated.
  * Baseline isolation strategy: B (disable/enable the user-installed
    dapperpowers around the whole run). Strategy A (pristine temp
    CLAUDE_CONFIG_DIR) was probed and fails headless auth -- see evals/README.md.

Case contract (authored by Tasks 2-3 -- see evals/cases/README.md):
  evals/cases/<name>/
    case.yaml     fields: arms, model, trials, timeout_seconds, max_budget_usd,
                  scaffold, graders{objective,judge}, engagement_greps
    prompt.md     the case prompt handed to `claude -p`
    scaffold.py   optional; `scaffold(fixture_dir: Path) -> None`
    graders/      objective grader script + optional criteria.md judge rubric

Grader contract:
  Objective grader is invoked as
    <python> <script> <fixture_dir> <result_json_path> <transcript_path>
  (transcript_path is "" when no transcript was located). It must print
    {"score": <0..1>, "detail": {...}}
  to stdout.
"""
from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

# --------------------------------------------------------------------------
# Paths / constants
# --------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parent.parent
EVALS_DIR = REPO_ROOT / "evals"
CASES_DIR = EVALS_DIR / "cases"
RESULTS_DIR = EVALS_DIR / "results"

DEFAULT_MODEL = "opus"
DEFAULT_TRIALS = 1
DEFAULT_TIMEOUT_SECONDS = 1800  # generous ceiling for a full pipeline run
FIXTURE_PREFIX = "dapperpowers-eval-"
PLUGIN_NAME = "dapperpowers"
JUDGE_MODEL = "haiku"

VALID_ARMS = ("plugin", "baseline")

CLAUDE_BIN = shutil.which("claude") or "claude"
GIT_BIN = shutil.which("git") or "git"


# --------------------------------------------------------------------------
# Subprocess text capture (Windows-first: force UTF-8 decode)
#
# `subprocess.run(..., text=True)` decodes child stdout/stderr with the locale
# codec. On Windows that is cp1252, but `claude` and git emit UTF-8 (smart
# quotes, box-drawing chars, non-ASCII filenames/diffs). cp1252 has no 0x9d,
# so decoding raises UnicodeDecodeError in the reader thread, proc.stdout comes
# back None, and the caller crashes (e.g. plugin_is_enabled -> NoneType.split).
# Always decode as UTF-8 with errors="replace" so a stray byte can never crash
# the runner. Every text-capture subprocess call in this module routes here.
# --------------------------------------------------------------------------
def run_text(cmd, **kwargs):
    kwargs.setdefault("capture_output", True)
    kwargs["text"] = True
    kwargs["encoding"] = "utf-8"
    kwargs["errors"] = "replace"
    return subprocess.run(cmd, **kwargs)


def _on_rm_error(func, path, _exc):
    # Windows marks git object/pack files read-only; clear the bit and retry.
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        pass


def rmtree_robust(path):
    shutil.rmtree(path, onerror=_on_rm_error)


class TempRootError(RuntimeError):
    """Raised when a working dir is not under the OS temp root."""


class CaseError(RuntimeError):
    """Raised for malformed case definitions."""


# --------------------------------------------------------------------------
# Minimal YAML subset parser (stdlib-only)
#
# Supports exactly the shapes documented in evals/cases/README.md:
#   * `key: scalar`               scalars: str, int, float, bool, null
#   * block mappings, nested to any depth (2-space indent)
#   * block sequences of scalars   ("- item" lines)
#   * inline flow sequences         ("key: [a, b, c]")
#   * `#` comments (full-line and inline after whitespace, outside quotes)
# It is intentionally NOT a general YAML parser.
# --------------------------------------------------------------------------
def _strip_inline_comment(line: str) -> str:
    quote = None
    out = []
    for i, ch in enumerate(line):
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        else:
            if ch in ("'", '"'):
                quote = ch
                out.append(ch)
            elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
                break
            else:
                out.append(ch)
    return "".join(out).rstrip()


def _scalar(value: str):
    v = value.strip()
    if v == "" or v.lower() in ("null", "~", "none"):
        return None
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
        return v[1:-1]
    low = v.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    return v


def _split_flow(inner: str):
    parts, quote, buf = [], None, []
    for ch in inner:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
            buf.append(ch)
        elif ch == ",":
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if "".join(buf).strip():
        parts.append("".join(buf))
    return parts


def _flow_seq(value: str):
    inner = value.strip()[1:-1].strip()
    if not inner:
        return []
    return [_scalar(p) for p in _split_flow(inner)]


def _seq_or_scalar(value: str):
    v = value.strip()
    if v.startswith("[") and v.endswith("]"):
        return _flow_seq(v)
    return _scalar(v)


def parse_yaml(text: str):
    """Parse the supported YAML subset into Python objects."""
    prepared = []
    for raw in text.splitlines():
        content = _strip_inline_comment(raw)
        if not content.strip():
            continue
        indent = len(content) - len(content.lstrip(" "))
        prepared.append((indent, content.strip()))

    cursor = [0]

    def parse_block(min_indent: int):
        if cursor[0] >= len(prepared):
            return None
        indent, text0 = prepared[cursor[0]]
        if text0.startswith("- "):
            return parse_seq(indent)
        return parse_map(indent)

    def parse_seq(seq_indent: int):
        items = []
        while cursor[0] < len(prepared):
            indent, text0 = prepared[cursor[0]]
            if indent != seq_indent or not text0.startswith("- "):
                break
            cursor[0] += 1
            items.append(_seq_or_scalar(text0[2:]))
        return items

    def parse_map(map_indent: int):
        mapping = {}
        while cursor[0] < len(prepared):
            indent, text0 = prepared[cursor[0]]
            if indent != map_indent or text0.startswith("- "):
                break
            key, sep, rest = text0.partition(":")
            if not sep:
                raise CaseError(f"malformed line (no ':'): {text0!r}")
            key = key.strip()
            rest = rest.strip()
            cursor[0] += 1
            if rest == "":
                if cursor[0] < len(prepared) and prepared[cursor[0]][0] > map_indent:
                    mapping[key] = parse_block(prepared[cursor[0]][0])
                else:
                    mapping[key] = None
            elif rest.startswith("[") and rest.endswith("]"):
                mapping[key] = _flow_seq(rest)
            else:
                mapping[key] = _scalar(rest)
        return mapping

    if not prepared:
        return {}
    return parse_block(prepared[0][0])


# --------------------------------------------------------------------------
# Case model
# --------------------------------------------------------------------------
class Case:
    def __init__(self, case_dir: Path, cfg: dict):
        self.dir = case_dir
        self.name = case_dir.name
        arms = cfg.get("arms") or ["plugin"]
        if isinstance(arms, str):
            arms = [arms]
        for arm in arms:
            if arm not in VALID_ARMS:
                raise CaseError(f"{self.name}: invalid arm {arm!r} (expected {VALID_ARMS})")
        self.arms = list(arms)
        self.model = cfg.get("model") or DEFAULT_MODEL
        self.trials = int(cfg.get("trials") or DEFAULT_TRIALS)
        self.timeout_seconds = int(cfg.get("timeout_seconds") or DEFAULT_TIMEOUT_SECONDS)
        self.max_budget_usd = cfg.get("max_budget_usd")
        self.scaffold = cfg.get("scaffold")  # filename relative to case dir, or None
        graders = cfg.get("graders") or {}
        if not isinstance(graders, dict):
            raise CaseError(f"{self.name}: 'graders' must be a mapping")
        self.objective_grader = graders.get("objective")
        self.judge_criteria = graders.get("judge")
        greps = cfg.get("engagement_greps") or []
        if isinstance(greps, str):
            greps = [greps]
        self.engagement_greps = [str(g) for g in greps]
        self.prompt_path = case_dir / "prompt.md"

    def prompt_text(self) -> str:
        return self.prompt_path.read_text(encoding="utf-8")

    def scaffold_path(self):
        return (self.dir / self.scaffold) if self.scaffold else None

    def objective_path(self):
        return (self.dir / self.objective_grader) if self.objective_grader else None

    def judge_path(self):
        return (self.dir / self.judge_criteria) if self.judge_criteria else None


def load_case(case_dir: Path) -> Case:
    cfg_path = case_dir / "case.yaml"
    if not cfg_path.exists():
        raise CaseError(f"{case_dir}: missing case.yaml")
    cfg = parse_yaml(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise CaseError(f"{cfg_path}: top level must be a mapping")
    case = Case(case_dir, cfg)
    if not case.prompt_path.exists():
        raise CaseError(f"{case_dir}: missing prompt.md")
    return case


def discover_cases(pattern: str = "*", cases_root: Path = CASES_DIR):
    cases = []
    if not cases_root.exists():
        return cases
    for entry in sorted(p for p in cases_root.iterdir() if p.is_dir()):
        if not (entry / "case.yaml").exists():
            continue
        if not fnmatch.fnmatch(entry.name, pattern):
            continue
        cases.append(load_case(entry))
    return cases


# --------------------------------------------------------------------------
# Temp-root guard
# --------------------------------------------------------------------------
def os_temp_root() -> Path:
    return Path(tempfile.gettempdir()).resolve()


def assert_under_temp_root(path) -> Path:
    """Hard-refuse any path that is not the OS temp root or under it."""
    root = os.path.normcase(str(os_temp_root()))
    resolved = Path(path).resolve()
    candidate = os.path.normcase(str(resolved))
    if candidate != root and not candidate.startswith(root + os.sep):
        raise TempRootError(
            f"refusing to operate on {resolved} -- not under OS temp root {os_temp_root()}"
        )
    return resolved


# --------------------------------------------------------------------------
# Git helpers (fixture git-init / diff / log capture)
# --------------------------------------------------------------------------
def run_git(cwd: Path, *args, check: bool = True):
    return run_text(
        [GIT_BIN, "-C", str(cwd), *args],
        check=check,
    )


def git_seed(fixture_dir: Path) -> str:
    run_git(fixture_dir, "init", "-q")
    run_git(fixture_dir, "config", "user.email", "eval@dapperpowers.local")
    run_git(fixture_dir, "config", "user.name", "dapperpowers-eval")
    run_git(fixture_dir, "config", "commit.gpgsign", "false")
    run_git(fixture_dir, "add", "-A")
    run_git(fixture_dir, "commit", "-q", "--allow-empty", "-m", "seed")
    return run_git(fixture_dir, "rev-parse", "HEAD").stdout.strip()


def git_capture(fixture_dir: Path, seed: str):
    run_git(fixture_dir, "add", "-A", check=False)
    diff = run_git(fixture_dir, "diff", "--cached", seed, check=False).stdout
    log = run_git(fixture_dir, "log", "--oneline", check=False).stdout
    return diff, log


# --------------------------------------------------------------------------
# Scaffolding
# --------------------------------------------------------------------------
def load_scaffold_callable(case: Case):
    path = case.scaffold_path()
    spec = importlib.util.spec_from_file_location(f"eval_scaffold_{case.name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn = getattr(module, "scaffold", None)
    if not callable(fn):
        raise CaseError(f"{path}: scaffold.py must define scaffold(fixture_dir)")
    return fn


def make_fixture(case: Case) -> Path:
    fixture_dir = Path(tempfile.mkdtemp(prefix=FIXTURE_PREFIX)).resolve()
    assert_under_temp_root(fixture_dir)
    if case.scaffold:
        load_scaffold_callable(case)(fixture_dir)
    return fixture_dir


# --------------------------------------------------------------------------
# Claude invocation
# --------------------------------------------------------------------------
def build_claude_cmd(case: Case, arm: str, prompt_text: str, budget_cap):
    cmd = [
        CLAUDE_BIN,
        "-p",
        prompt_text,
        "--output-format",
        "json",
        "--model",
        case.model,
        "--dangerously-skip-permissions",
    ]
    if arm == "plugin":
        cmd += ["--plugin-dir", str(REPO_ROOT)]
    if budget_cap is not None:
        cmd += ["--max-budget-usd", str(budget_cap)]
    return cmd


def config_dir_for_env(env: dict) -> Path:
    cfg = env.get("CLAUDE_CONFIG_DIR")
    if cfg:
        return Path(cfg)
    return Path.home() / ".claude"


def locate_transcript(config_dir: Path, session_id: str):
    if not session_id:
        return None
    projects = config_dir / "projects"
    if not projects.exists():
        return None
    for hit in projects.rglob(f"{session_id}.jsonl"):
        return hit
    return None


def detect_engagement(greps, corpus: str):
    if not greps:
        return None, []
    matched = [pat for pat in greps if re.search(pat, corpus)]
    return (len(matched) > 0), matched


# --------------------------------------------------------------------------
# Grading
# --------------------------------------------------------------------------
def run_objective_grader(case: Case, fixture_dir: Path, result_json_path: Path, transcript_path):
    script = case.objective_path()
    if script is None:
        return None, None
    proc = run_text(
        [
            sys.executable,
            str(script),
            str(fixture_dir),
            str(result_json_path),
            str(transcript_path) if transcript_path else "",
        ],
        check=False,
    )
    if proc.returncode != 0:
        # Contract (evals/cases/README.md): a non-zero grader exit is an
        # ungraded trial, regardless of whether stdout parses as JSON.
        return None, {
            "grader_error": "non-zero exit",
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None, {
            "grader_error": "non-JSON stdout",
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    return payload.get("score"), payload.get("detail")


def run_llm_judge(case: Case, diff_text: str, fixture_dir: Path, env: dict):
    """One cheap haiku call over the diff + criteria.md. Reported SEPARATELY;
    never blended into the objective score."""
    criteria_path = case.judge_path()
    if criteria_path is None:
        return None, None, 0.0
    # A case may declare graders.judge but ship no (readable) criteria.md; a bad
    # read must degrade this trial's judge to ungraded, never abort the run.
    try:
        criteria = criteria_path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, {"judge_error": f"criteria unreadable: {exc}"}, 0.0
    prompt = (
        f"{criteria}\n\n"
        "---\n"
        "Below is the git diff produced by the change under review. Score it "
        "against the rubric above.\n\n"
        f"{diff_text}\n\n"
        "---\n"
        'Respond with ONLY a JSON object: {"score": <number 0..1>, "detail": {...}}.'
    )
    cmd = [
        CLAUDE_BIN,
        "-p",
        prompt,
        "--output-format",
        "json",
        "--model",
        JUDGE_MODEL,
        "--dangerously-skip-permissions",
    ]
    proc = run_text(cmd, cwd=str(fixture_dir), env=env, check=False)
    # Parse the OUTER result JSON first: a real haiku call was billed, so its
    # reported cost must be counted against the ceiling even when the inner
    # rubric reply is unparseable. Only an unparseable OUTER leaves cost unknown.
    try:
        outer = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None, {"judge_error": "unparseable outer result", "stdout": proc.stdout[:2000]}, 0.0
    judge_cost = float(outer.get("total_cost_usd") or 0.0)
    text = outer.get("result", "")
    try:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        parsed = json.loads(match.group(0)) if match else {}
    except (json.JSONDecodeError, AttributeError):
        return None, {"judge_error": "unparseable rubric reply", "text": str(text)[:2000]}, judge_cost
    return parsed.get("score"), parsed.get("detail"), judge_cost


# --------------------------------------------------------------------------
# Trial execution
# --------------------------------------------------------------------------
def plan_line(case: Case, arm: str, trial_idx: int, total_trials: int, fixture_dir: Path, cmd):
    shown = list(cmd)
    for i, tok in enumerate(shown):
        if tok == "-p" and i + 1 < len(shown):
            preview = shown[i + 1].splitlines()[0][:60]
            shown[i + 1] = f"<prompt: {preview}...>"
    return (
        f"  [{case.name} | arm={arm} | trial={trial_idx + 1}/{total_trials}] "
        f"model={case.model} cwd={fixture_dir}\n    {' '.join(shown)}"
    )


def run_trial(case: Case, arm: str, trial_idx: int, out_dir: Path, budget_state: dict,
              dry_run: bool, total_trials: int):
    fixture_dir = make_fixture(case)
    seed = git_seed(fixture_dir)
    prompt_text = case.prompt_text()

    remaining = None
    if budget_state.get("max_cost_usd") is not None:
        remaining = max(0.0, budget_state["max_cost_usd"] - budget_state["spent"])
    caps = [c for c in (case.max_budget_usd, remaining) if c is not None]
    budget_cap = min(caps) if caps else None

    cmd = build_claude_cmd(case, arm, prompt_text, budget_cap)

    if dry_run:
        print(plan_line(case, arm, trial_idx, total_trials, fixture_dir, cmd))
        rmtree_robust(fixture_dir)
        return {"case": case.name, "arm": arm, "trial": trial_idx, "planned": True}

    env = os.environ.copy()
    trial_out = out_dir / case.name / arm
    trial_out.mkdir(parents=True, exist_ok=True)

    start = time.monotonic()
    try:
        proc = run_text(
            cmd, cwd=str(fixture_dir), env=env,
            timeout=case.timeout_seconds, check=False,
        )
        stdout, stderr, exit_code, timed_out = proc.stdout, proc.stderr, proc.returncode, False
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = (exc.stderr or "") + "\n[timeout]"
        exit_code, timed_out = -1, True
    wall_seconds = time.monotonic() - start

    try:
        result = json.loads(stdout) if stdout.strip() else {}
    except json.JSONDecodeError:
        result = {}

    cost = float(result.get("total_cost_usd") or 0.0)
    budget_state["spent"] += cost
    session_id = result.get("session_id", "")

    result_json_path = trial_out / f"trial-{trial_idx + 1}.result.json"
    result_json_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    diff_text, git_log = git_capture(fixture_dir, seed)
    diff_path = trial_out / f"trial-{trial_idx + 1}.diff"
    diff_path.write_text(diff_text, encoding="utf-8")

    transcript_path = locate_transcript(config_dir_for_env(env), session_id)
    corpus = ""
    if transcript_path and transcript_path.exists():
        corpus = transcript_path.read_text(encoding="utf-8", errors="replace")
    else:
        corpus = diff_text + "\n" + str(result.get("result", ""))
    engaged, matches = detect_engagement(case.engagement_greps, corpus)

    obj_score, obj_detail = run_objective_grader(case, fixture_dir, result_json_path, transcript_path)
    judge_score, judge_detail, judge_cost = run_llm_judge(case, diff_text, fixture_dir, env)
    # The judge is a real CLI call; count its reported cost against the ceiling.
    budget_state["spent"] += judge_cost

    record = {
        "case": case.name,
        "arm": arm,
        "trial": trial_idx + 1,
        "model": case.model,
        "fixture_dir": str(fixture_dir),
        "seed_commit": seed,
        "command": cmd,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "is_error": bool(result.get("is_error")),
        "wall_seconds": wall_seconds,
        "duration_ms": result.get("duration_ms"),
        "total_cost_usd": cost,
        "session_id": session_id,
        "usage": result.get("modelUsage") or result.get("usage"),
        "result_text": result.get("result"),
        "transcript_path": str(transcript_path) if transcript_path else None,
        "diff_path": str(diff_path),
        "git_log": git_log,
        "objective_score": obj_score,
        "objective_detail": obj_detail,
        "judge_score": judge_score,     # secondary, never blended
        "judge_detail": judge_detail,
        "judge_cost_usd": judge_cost,
        "engaged": engaged,
        "engagement_matches": matches,
        "stderr_tail": stderr[-1000:] if stderr else "",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }
    (trial_out / f"trial-{trial_idx + 1}.json").write_text(
        json.dumps(record, indent=2), encoding="utf-8"
    )
    return record


# --------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------
def mean(values):
    vals = [v for v in values if v is not None]
    return (sum(vals) / len(vals)) if vals else None


def summarize_group(trials):
    quality = [t.get("objective_score") for t in trials]
    quality = [q for q in quality if q is not None]
    costs = [t.get("total_cost_usd") for t in trials if t.get("total_cost_usd") is not None]
    minutes = [
        (t.get("wall_seconds") / 60.0) for t in trials if t.get("wall_seconds") is not None
    ]
    judge = [t.get("judge_score") for t in trials if t.get("judge_score") is not None]
    engaged_flags = [t.get("engaged") for t in trials if t.get("engaged") is not None]
    engagement_rate = (
        sum(1 for e in engaged_flags if e) / len(engaged_flags) if engaged_flags else None
    )
    return {
        "n": len(trials),
        "quality_mean": mean(quality),
        "quality_min": min(quality) if quality else None,
        "quality_max": max(quality) if quality else None,
        "cost_mean": mean(costs),
        "minutes_mean": mean(minutes),
        "judge_mean": mean(judge),
        "engagement_rate": engagement_rate,
    }


def compute_delta(plugin_summary, baseline_summary):
    def diff(key):
        a, b = plugin_summary.get(key), baseline_summary.get(key)
        return (a - b) if (a is not None and b is not None) else None

    return {
        "quality": diff("quality_mean"),
        "cost": diff("cost_mean"),
        "minutes": diff("minutes_mean"),
    }


def _fmt(value, spec=".3f"):
    return "-" if value is None else format(value, spec)


def build_summary_markdown(records, cases):
    groups = {}
    for rec in records:
        groups.setdefault((rec["case"], rec["arm"]), []).append(rec)
    summaries = {key: summarize_group(trials) for key, trials in groups.items()}

    lines = ["# Eval summary", ""]
    lines.append(
        "| Case | Arm | N | Quality mean | min | max | Cost $ mean | Minutes mean "
        "| Judge mean* | Engagement |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for case in cases:
        for arm in case.arms:
            key = (case.name, arm)
            if key not in summaries:
                continue
            s = summaries[key]
            eng = "-" if s["engagement_rate"] is None else f"{s['engagement_rate'] * 100:.0f}%"
            lines.append(
                f"| {case.name} | {arm} | {s['n']} | {_fmt(s['quality_mean'])} | "
                f"{_fmt(s['quality_min'])} | {_fmt(s['quality_max'])} | "
                f"{_fmt(s['cost_mean'], '.4f')} | {_fmt(s['minutes_mean'], '.2f')} | "
                f"{_fmt(s['judge_mean'])} | {eng} |"
            )

    lines += ["", "## Plugin minus baseline (objective quality)", ""]
    lines.append("| Case | Delta quality | Delta cost $ | Delta minutes |")
    lines.append("|---|---|---|---|")
    for case in cases:
        p, b = summaries.get((case.name, "plugin")), summaries.get((case.name, "baseline"))
        if p and b:
            d = compute_delta(p, b)
            lines.append(
                f"| {case.name} | {_fmt(d['quality'])} | {_fmt(d['cost'], '.4f')} "
                f"| {_fmt(d['minutes'], '.2f')} |"
            )

    lines += [
        "",
        "---",
        "*Judge mean is a secondary LLM-judge signal reported separately and never "
        "blended into the objective quality score.*",
        "",
        "**Caveats:** N is small -- results are directional, not statistically "
        "significant. Case prompts embed a scripted persona; that approximates but "
        "does not equal real interactivity. Same-family LLM judging is biased, which "
        "is why objective checks are primary.",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Baseline isolation (Strategy B): disable/enable installed dapperpowers
# --------------------------------------------------------------------------
def _plugin_enabled_from_list(stdout) -> bool:
    """Parse `claude plugin list` text for dapperpowers' enabled state.
    Tolerates None/empty/whitespace stdout defensively: a decode failure or an
    empty capture must return False, never raise (this is exactly where the
    Windows cp1252 decode blocker previously produced None and crashed on
    .split)."""
    for block in (stdout or "").split("\n\n"):
        if PLUGIN_NAME in block and "Status:" in block:
            return "enabled" in block and "disabled" not in block.split("Status:")[1]
    return False


def plugin_is_enabled() -> bool:
    proc = run_text([CLAUDE_BIN, "plugin", "list"], check=False)
    return _plugin_enabled_from_list(proc.stdout)


class strategy_b_isolation:
    """Disable the user-installed dapperpowers for the whole run so neither arm
    sees it, then restore the prior state. The plugin arm re-introduces v0.3 via
    --plugin-dir. No-op if the plugin is not installed/enabled."""

    def __enter__(self):
        self.was_enabled = plugin_is_enabled()
        if self.was_enabled:
            run_text([CLAUDE_BIN, "plugin", "disable", PLUGIN_NAME], check=False)
            # plugin_is_enabled() heuristically parses `plugin list` text; if that
            # format shifts, the disable may silently not take. Re-verify: a still-
            # enabled plugin means the installed dapperpowers stays live during the
            # BASELINE arm, contaminating the plugin-minus-baseline delta (the
            # suite's entire deliverable). Warn loudly rather than measure a lie.
            if plugin_is_enabled():
                print(
                    "  WARNING: `claude plugin disable dapperpowers` did not take "
                    "effect (plugin still reports enabled). The BASELINE arm may be "
                    "CONTAMINATED by the installed dapperpowers, understating the "
                    "plugin-minus-baseline delta. Investigate before trusting these "
                    "results.",
                    file=sys.stderr,
                )
        return self

    def __exit__(self, *exc):
        if self.was_enabled:
            run_text([CLAUDE_BIN, "plugin", "enable", PLUGIN_NAME], check=False)
        return False


# --------------------------------------------------------------------------
# Pre-spend prerequisite check: pytest-based objective graders
#
# Objective graders are spawned with `sys.executable` (the interpreter that
# launched run.py). Some graders shell out to pytest; if this interpreter lacks
# pytest they exit non-zero and the trial's objective_score is recorded as null
# -- silently, AFTER the money for that trial is already spent. Surface it once,
# before the run loop, without ever aborting tier-1 selections whose graders do
# not need pytest.
# --------------------------------------------------------------------------
def interpreter_has_pytest() -> bool:
    """True iff `sys.executable -m pytest --version` succeeds."""
    try:
        proc = run_text(
            [sys.executable, "-m", "pytest", "--version"],
            check=False,
        )
    except OSError:
        return False
    return proc.returncode == 0


def cases_needing_pytest(cases):
    """Names of queued cases whose objective grader references pytest, detected
    by scanning the grader source (the runner cannot otherwise know a grader's
    prerequisites). Missing/unreadable grader files count as no dependency."""
    needing = []
    for case in cases:
        path = case.objective_path()
        if not path or not path.exists():
            continue
        try:
            src = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "pytest" in src:
            needing.append(case.name)
    return needing


# --------------------------------------------------------------------------
# Self-test (stdlib only, zero CLI calls, zero spend)
# --------------------------------------------------------------------------
def self_test() -> int:
    failures = []

    def check(name, cond):
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}")
        if not cond:
            failures.append(name)

    # 1. Temp-root guard
    tmp_child = Path(tempfile.mkdtemp(prefix=FIXTURE_PREFIX))
    try:
        ok_pass = assert_under_temp_root(tmp_child) is not None
    finally:
        shutil.rmtree(tmp_child, ignore_errors=True)
    check("temp-root guard accepts a temp subdir", ok_pass)

    rejected = False
    try:
        assert_under_temp_root(REPO_ROOT)
    except TempRootError:
        rejected = True
    check("temp-root guard rejects a non-temp path", rejected)

    # 2. Case discovery parses a synthetic case built in temp
    synth_root = Path(tempfile.mkdtemp(prefix=FIXTURE_PREFIX))
    parse_ok = False
    try:
        case_dir = synth_root / "synthetic-case"
        (case_dir / "graders").mkdir(parents=True)
        (case_dir / "case.yaml").write_text(
            "model: haiku\n"
            "arms: [plugin, baseline]\n"
            "trials: 2\n"
            "timeout_seconds: 60\n"
            "max_budget_usd: 0.5\n"
            "scaffold: scaffold.py\n"
            "graders:\n"
            "  objective: graders/objective.py\n"
            "  judge: graders/criteria.md\n"
            "engagement_greps:\n"
            "  - dapperpowers:brainstorm  # inline comment\n"
            '  - "Brainstorm"\n',
            encoding="utf-8",
        )
        (case_dir / "prompt.md").write_text("do the thing\n", encoding="utf-8")
        discovered = discover_cases("*", cases_root=synth_root)
        c = discovered[0]
        parse_ok = (
            len(discovered) == 1
            and c.name == "synthetic-case"
            and c.arms == ["plugin", "baseline"]
            and c.model == "haiku"
            and c.trials == 2
            and c.timeout_seconds == 60
            and c.max_budget_usd == 0.5
            and c.scaffold == "scaffold.py"
            and c.objective_grader == "graders/objective.py"
            and c.judge_criteria == "graders/criteria.md"
            and c.engagement_greps == ["dapperpowers:brainstorm", "Brainstorm"]
        )
    finally:
        shutil.rmtree(synth_root, ignore_errors=True)
    check("case discovery parses a synthetic case", parse_ok)

    # 3. Grader contract: a non-zero grader exit is an ungraded trial
    # (objective_score null) even when stdout is valid JSON, per
    # evals/cases/README.md; a zero exit with the same stdout is graded.
    grader_root = Path(tempfile.mkdtemp(prefix=FIXTURE_PREFIX))
    ungraded_ok = graded_ok = False
    try:
        case_dir = grader_root / "grader-case"
        (case_dir / "graders").mkdir(parents=True)
        (case_dir / "case.yaml").write_text(
            "graders:\n  objective: graders/objective.py\n", encoding="utf-8"
        )
        (case_dir / "prompt.md").write_text("p\n", encoding="utf-8")
        grader_script = case_dir / "graders" / "objective.py"
        grader_script.write_text(
            "import json, sys\n"
            'print(json.dumps({"score": 0.87, "detail": {}}))\n'
            "sys.exit(3)\n",
            encoding="utf-8",
        )
        gcase = load_case(case_dir)
        result_json = grader_root / "trial.result.json"
        result_json.write_text("{}", encoding="utf-8")
        score, detail = run_objective_grader(gcase, grader_root, result_json, None)
        ungraded_ok = (
            score is None
            and isinstance(detail, dict)
            and detail.get("grader_error") == "non-zero exit"
            and detail.get("returncode") == 3
        )
        grader_script.write_text(
            "import json\n"
            'print(json.dumps({"score": 0.87, "detail": {}}))\n',
            encoding="utf-8",
        )
        score2, _detail2 = run_objective_grader(gcase, grader_root, result_json, None)
        graded_ok = score2 == 0.87
    finally:
        rmtree_robust(grader_root)
    check("non-zero grader exit is ungraded despite valid JSON stdout", ungraded_ok)
    check("zero grader exit with JSON stdout is graded normally", graded_ok)

    # 4. Aggregation math on canned trial JSON
    canned = [
        {"objective_score": 0.5, "total_cost_usd": 0.10, "wall_seconds": 120, "engaged": True, "judge_score": 0.4},
        {"objective_score": 1.0, "total_cost_usd": 0.30, "wall_seconds": 240, "engaged": False, "judge_score": 0.8},
    ]
    s = summarize_group(canned)
    agg_ok = (
        s["n"] == 2
        and abs(s["quality_mean"] - 0.75) < 1e-9
        and s["quality_min"] == 0.5
        and s["quality_max"] == 1.0
        and abs(s["cost_mean"] - 0.20) < 1e-9
        and abs(s["minutes_mean"] - 3.0) < 1e-9
        and abs(s["judge_mean"] - 0.6) < 1e-9
        and abs(s["engagement_rate"] - 0.5) < 1e-9
    )
    check("summarize_group computes mean/min/max/rate", agg_ok)

    baseline = summarize_group(
        [{"objective_score": 0.25, "total_cost_usd": 0.05, "wall_seconds": 60}]
    )
    delta = compute_delta(s, baseline)
    delta_ok = (
        abs(delta["quality"] - 0.50) < 1e-9
        and abs(delta["cost"] - 0.15) < 1e-9
        and abs(delta["minutes"] - 2.0) < 1e-9
    )
    check("compute_delta returns plugin-minus-baseline", delta_ok)

    # 5. YAML parser round-trips the documented shapes
    parsed = parse_yaml(
        "a: 1\nb: [x, y]\nc:\n  d: true\n  e: 2.5\nf:\n  - one\n  - two\n"
    )
    yaml_ok = (
        parsed["a"] == 1
        and parsed["b"] == ["x", "y"]
        and parsed["c"] == {"d": True, "e": 2.5}
        and parsed["f"] == ["one", "two"]
    )
    check("YAML subset parser handles nested maps/seqs/flow", yaml_ok)

    # 6. UTF-8 decode regression (Windows blocker). run_text must decode child
    # output containing non-cp1252 bytes (0x9d, and a valid UTF-8 box-drawing
    # sequence 0xe2 0x94 0x80) without raising UnicodeDecodeError and without
    # returning None -- the exact failure that crashed plugin_is_enabled().
    # Runs under the default (pytest-less) interpreter, zero API spend.
    decode_ok = False
    try:
        emitter = r"import sys; sys.stdout.buffer.write(b'x\x9d\xe2\x94\x80y')"
        rp = run_text([sys.executable, "-c", emitter], check=False)
        decode_ok = (
            isinstance(rp.stdout, str)
            and rp.stdout.startswith("x")
            and rp.stdout.endswith("y")
        )
    except UnicodeDecodeError:
        decode_ok = False
    check("run_text decodes non-cp1252 UTF-8 bytes without crashing", decode_ok)

    # 7. plugin-list parser tolerates None/empty/whitespace stdout (the decode
    # edge that previously produced None and raised on .split).
    guard_ok = (
        _plugin_enabled_from_list(None) is False
        and _plugin_enabled_from_list("") is False
        and _plugin_enabled_from_list("   \n\n  ") is False
    )
    check("plugin-list parser tolerates None/empty stdout", guard_ok)

    print()
    if failures:
        print(f"SELF-TEST FAILED: {len(failures)} check(s) failed")
        return 1
    print("SELF-TEST PASSED: all checks green")
    return 0


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def effective_arms(case: Case, arm_flag: str):
    if arm_flag == "both":
        return list(case.arms)
    return [a for a in case.arms if a == arm_flag]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="dapperpowers eval runner")
    parser.add_argument("--case", default="*", help="glob over case directory names (default: *)")
    parser.add_argument("--trials", type=int, default=None, help="override each case's trial count")
    parser.add_argument("--arm", choices=["plugin", "baseline", "both"], default="both")
    parser.add_argument("--dry-run", action="store_true", help="scaffold + print planned invocations, zero spend")
    parser.add_argument("--max-cost-usd", type=float, default=None, help="soft cumulative cost ceiling")
    parser.add_argument("--self-test", action="store_true", help="run stdlib self-tests, no CLI calls, exit")
    args = parser.parse_args(argv)

    if args.self_test:
        print("Running self-test (stdlib only, zero CLI calls, zero spend):")
        return self_test()

    try:
        cases = discover_cases(args.case)
    except CaseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"Discovered {len(cases)} case(s) matching {args.case!r} under {CASES_DIR}")
    if not cases:
        print("No cases to run (this is a valid, clean result).")
        return 0

    budget_state = {"max_cost_usd": args.max_cost_usd, "spent": 0.0}

    if args.dry_run:
        print("\n--dry-run: planned invocations (no CLI calls, $0):\n")
        planned = 0
        for case in cases:
            arms = effective_arms(case, args.arm)
            if not arms:
                print(f"  [{case.name}] skipped -- declares arms {case.arms}, --arm={args.arm}")
                continue
            trials = args.trials if args.trials is not None else case.trials
            for arm in arms:
                for t in range(trials):
                    run_trial(case, arm, t, out_dir=RESULTS_DIR, budget_state=budget_state,
                              dry_run=True, total_trials=trials)
                    planned += 1
        print(f"\nPlanned {planned} invocation(s). Dry run complete; $0 spent.")
        return 0

    # Real run.
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = RESULTS_DIR / timestamp
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"\nWriting results to {out_dir}")

    # Pre-spend advisory (non-fatal): if any queued case's objective grader needs
    # pytest and this interpreter lacks it, those cases will record objective_score
    # =null. Emitted once, before any spend. Tier-1-only selections (no pytest-based
    # grader) never trigger this -- the run proceeds unchanged.
    pytest_cases = cases_needing_pytest(cases)
    if pytest_cases and not interpreter_has_pytest():
        print(
            f"  ADVISORY: this interpreter ({sys.executable}) has no pytest; the "
            f"objective grader(s) for {', '.join(pytest_cases)} will exit non-zero "
            "and record objective_score=null for every trial (both arms). Re-launch "
            "run.py with a pytest-equipped interpreter to grade these cases. See "
            "evals/README.md ('Prerequisites').",
            file=sys.stderr,
        )

    records = []
    with strategy_b_isolation():
        for case in cases:
            arms = effective_arms(case, args.arm)
            if not arms:
                continue
            trials = args.trials if args.trials is not None else case.trials
            for arm in arms:
                for t in range(trials):
                    if (
                        budget_state["max_cost_usd"] is not None
                        and budget_state["spent"] >= budget_state["max_cost_usd"]
                    ):
                        print(
                            f"  cost ceiling reached (${budget_state['spent']:.4f} >= "
                            f"${budget_state['max_cost_usd']}); stopping."
                        )
                        break
                    print(f"  running {case.name} arm={arm} trial={t + 1}/{trials} ...")
                    rec = run_trial(case, arm, t, out_dir, budget_state, dry_run=False, total_trials=trials)
                    records.append(rec)
                    print(
                        f"    cost=${rec['total_cost_usd']:.4f} "
                        f"quality={rec['objective_score']} engaged={rec['engaged']}"
                    )

    summary_md = build_summary_markdown(records, cases)
    (out_dir / "summary.md").write_text(summary_md, encoding="utf-8")
    (out_dir / "records.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"\nTotal reported cost: ${budget_state['spent']:.4f}")
    print(f"Summary written to {out_dir / 'summary.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
