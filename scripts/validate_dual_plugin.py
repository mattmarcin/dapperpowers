#!/usr/bin/env python3
"""Validate dapperpowers Claude and Codex packaging stay in sync."""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
EXPECTED_CODEX_AGENTS = {
    "dapperpowers-implementer": {
        "model_reasoning_effort": "xhigh",
        "sandbox_mode": None,
    },
    "dapperpowers-implementer-lite": {
        "model_reasoning_effort": "medium",
        "sandbox_mode": None,
    },
    "dapperpowers-task-reviewer": {
        "model_reasoning_effort": "high",
        "sandbox_mode": "read-only",
    },
    "dapperpowers-branch-reviewer": {
        "model_reasoning_effort": "xhigh",
        "sandbox_mode": "read-only",
    },
    "dapperpowers-escalation-arbiter": {
        "model_reasoning_effort": "xhigh",
        "sandbox_mode": "read-only",
    },
}


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise AssertionError(f"missing required file: {path.relative_to(ROOT)}")
    except json.JSONDecodeError as exc:
        raise AssertionError(f"invalid JSON in {path.relative_to(ROOT)}: {exc}") from exc


def assert_equal(label: str, values: dict[str, str]) -> None:
    unique = set(values.values())
    if len(unique) != 1:
        rendered = ", ".join(f"{key}={value!r}" for key, value in values.items())
        raise AssertionError(f"{label} mismatch: {rendered}")


def load_toml(path: Path) -> dict:
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except FileNotFoundError:
        raise AssertionError(f"missing required file: {path.relative_to(ROOT)}")
    except tomllib.TOMLDecodeError as exc:
        raise AssertionError(f"invalid TOML in {path.relative_to(ROOT)}: {exc}") from exc


def main() -> int:
    claude_plugin = load_json(ROOT / ".claude-plugin" / "plugin.json")
    claude_marketplace = load_json(ROOT / ".claude-plugin" / "marketplace.json")
    codex_plugin = load_json(ROOT / ".codex-plugin" / "plugin.json")
    codex_marketplace = load_json(ROOT / ".agents" / "plugins" / "marketplace.json")

    claude_entry = claude_marketplace["plugins"][0]
    codex_entry = codex_marketplace["plugins"][0]

    assert_equal(
        "plugin name",
        {
            "claude plugin": claude_plugin["name"],
            "claude marketplace": claude_entry["name"],
            "codex plugin": codex_plugin["name"],
            "codex marketplace": codex_entry["name"],
        },
    )
    assert_equal(
        "plugin version",
        {
            "claude plugin": claude_plugin["version"],
            "claude marketplace": claude_entry["version"],
            "codex plugin": codex_plugin["version"],
        },
    )

    version = codex_plugin["version"]
    if not SEMVER_RE.match(version):
        raise AssertionError(f"version is not semver-like: {version!r}")

    if codex_plugin.get("skills") != "./skills/":
        raise AssertionError(".codex-plugin/plugin.json must point skills at ./skills/")

    if codex_entry.get("source", {}).get("path") != "./":
        raise AssertionError("Codex repo marketplace must point at the plugin root with ./")

    for skill_name in ("brainstorm", "plan", "implement", "verify", "debug"):
        skill_path = ROOT / "skills" / skill_name / "SKILL.md"
        if not skill_path.exists():
            raise AssertionError(f"missing shared skill: {skill_path.relative_to(ROOT)}")

    for agent_name, expected in EXPECTED_CODEX_AGENTS.items():
        agent_path = ROOT / ".codex" / "agents" / f"{agent_name}.toml"
        agent = load_toml(agent_path)
        if agent.get("name") != agent_name:
            raise AssertionError(f"{agent_path.relative_to(ROOT)} has incorrect name")
        if not agent.get("description"):
            raise AssertionError(f"{agent_path.relative_to(ROOT)} is missing description")
        if not agent.get("developer_instructions"):
            raise AssertionError(f"{agent_path.relative_to(ROOT)} is missing developer_instructions")
        if agent.get("model_reasoning_effort") != expected["model_reasoning_effort"]:
            raise AssertionError(f"{agent_path.relative_to(ROOT)} has incorrect model_reasoning_effort")
        expected_sandbox = expected["sandbox_mode"]
        if expected_sandbox is None:
            if "sandbox_mode" in agent:
                raise AssertionError(f"{agent_path.relative_to(ROOT)} should inherit sandbox_mode")
        elif agent.get("sandbox_mode") != expected_sandbox:
            raise AssertionError(f"{agent_path.relative_to(ROOT)} has incorrect sandbox_mode")

    print("dual plugin metadata is consistent")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
