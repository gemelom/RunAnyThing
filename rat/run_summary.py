#!/usr/bin/env python3
"""
Run-level memory summary generator.

Generates:
  - output/<owner>/<repo>/memory.json
  - output/<owner>/<repo>/memory.md
"""

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional


def _safe_read_json(path: Path) -> Optional[Any]:
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _format_ratio(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round(numerator / denominator, 4)


def _summarize_commands(inner_commands: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(inner_commands)
    success = 0
    failed = 0
    valid_times: List[float] = []
    failed_commands: List[Dict[str, Any]] = []
    slow_commands: List[Dict[str, Any]] = []
    install_commands: List[str] = []

    install_markers = [
        "pip install",
        "pip3 install",
        "uv pip install",
        "uv sync",
        "uv add",
        "poetry install",
        "poetry add",
        "npm install",
        "pnpm install",
        "yarn install",
        "cargo add",
        "apt-get install",
    ]

    for item in inner_commands:
        cmd = str(item.get("command", "")).strip()
        rc = item.get("returncode")
        t = item.get("time")
        d = str(item.get("dir", "/repo"))

        if isinstance(t, (int, float)) and t >= 0:
            valid_times.append(float(t))
            slow_commands.append(
                {
                    "command": cmd,
                    "returncode": rc,
                    "time_seconds": round(float(t), 3),
                    "dir": d,
                }
            )

        if rc == 0:
            success += 1
            lower = cmd.lower()
            if any(marker in lower for marker in install_markers):
                install_commands.append(cmd)
        else:
            failed += 1
            failed_commands.append({"command": cmd, "returncode": rc, "dir": d})

    slow_commands.sort(key=lambda x: x["time_seconds"], reverse=True)

    return {
        "total": total,
        "success": success,
        "failed": failed,
        "success_rate": _format_ratio(success, total),
        "avg_time_seconds": round(mean(valid_times), 3) if valid_times else 0.0,
        "failed_commands": failed_commands[:20],
        "slowest_commands": slow_commands[:10],
        "install_commands": install_commands[-30:],
    }


def _summarize_tools(tool_stats: Dict[str, Any]) -> Dict[str, Any]:
    if not tool_stats:
        return {"total_calls": 0, "tools": []}

    tools: List[Dict[str, Any]] = []
    total_calls = 0
    for tool_name, stat in tool_stats.items():
        count = int(stat.get("count", 0))
        total_calls += count
        tools.append(
            {
                "name": tool_name,
                "count": count,
                "success_count": int(stat.get("success_count", 0)),
                "failed_count": int(stat.get("failed_count", 0)),
                "avg_time_seconds": round(float(stat.get("avg_time", 0.0)), 3),
            }
        )
    tools.sort(key=lambda x: x["count"], reverse=True)
    return {"total_calls": total_calls, "tools": tools}


def _summarize_tests(
    pytest_results: Optional[Dict[str, Any]],
    collect_results: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    collect_success = None
    if isinstance(collect_results, dict):
        collect_success = bool(collect_results.get("success", False))

    if not isinstance(pytest_results, dict):
        return {
            "pytest_executed": False,
            "collect_success": collect_success,
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "errors": 0,
            "skipped": 0,
            "pass_rate": 0.0,
            "error_breakdown": {},
        }

    summary = pytest_results.get("summary", {}) or {}
    total_tests = int(summary.get("total_tests", 0))
    passed = int(summary.get("passed", 0))
    failed = int(summary.get("failed", 0))
    errors = int(summary.get("errors", 0))
    skipped = int(summary.get("skipped", 0))
    effective_total = total_tests - skipped
    pass_rate = round((passed / effective_total), 4) if effective_total > 0 else 0.0

    error_breakdown = pytest_results.get("error_breakdown", {}) or {}
    if not isinstance(error_breakdown, dict):
        error_breakdown = {}

    return {
        "pytest_executed": True,
        "collect_success": collect_success,
        "total_tests": total_tests,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "pass_rate": pass_rate,
        "error_breakdown": error_breakdown,
    }


def _summarize_trajectory(trajectory: Any) -> Dict[str, Any]:
    if not isinstance(trajectory, list):
        return {"message_count": 0, "role_counts": {}, "agent_counts": {}}

    role_counts: Counter[str] = Counter()
    agent_counts: Counter[str] = Counter()
    for item in trajectory:
        if isinstance(item, dict):
            role = str(item.get("role", "unknown"))
            agent = str(item.get("agent", "unknown"))
            role_counts[role] += 1
            agent_counts[agent] += 1

    return {
        "message_count": len(trajectory),
        "role_counts": dict(role_counts),
        "agent_counts": dict(agent_counts),
    }


def _generate_llm_summary(summary: Dict[str, Any], status: str) -> str:
    """Generate a concise LLM-based summary of the configuration process."""
    commands = summary["commands"]
    tests = summary["tests"]
    run_meta = summary["run_meta"]

    # Build detailed context for LLM
    failed_cmds = (
        "\n".join(
            [f"  - {item['command']}" for item in commands["failed_commands"][:5]]
        )
        or "  None"
    )
    install_cmds = (
        "\n".join([f"  - {cmd}" for cmd in commands["install_commands"][-8:]])
        or "  None"
    )
    test_errors = ""
    if tests["error_breakdown"]:
        test_errors = "\n".join(
            [
                f"  - {k}: {v}"
                for k, v in sorted(
                    tests["error_breakdown"].items(), key=lambda x: x[1], reverse=True
                )[:5]
            ]
        )

    context = f"""Analyze this environment configuration and provide a 2-3 sentence summary:

Repository: {run_meta["full_name"]}
Language: {run_meta.get("language")}
Base Image: {run_meta.get("namespace")}

Execution Results:
- Total commands: {commands["total"]} (Success: {commands["success"]}, Failed: {commands["failed"]})
- Success rate: {commands["success_rate"] * 100:.1f}%
- Average command time: {commands["avg_time_seconds"]:.2f}s

Test Results:
- Total tests: {tests["total_tests"]}
- Passed: {tests["passed"]}, Failed: {tests["failed"]}, Errors: {tests["errors"]}
- Pass rate: {tests["pass_rate"] * 100:.1f}%

Failed Commands:
{failed_cmds}

Key Installations:
{install_cmds}

Test Errors:
{test_errors if test_errors else "  None"}

Summary should cover:
1. What was successfully configured
2. Overall success/failure status
3. Main issues encountered (if any)

Keep it concise and technical."""

    try:
        from libkit.llm import LLMChat

        llm = LLMChat("deepseek-chat")
        response, _ = llm.chat([{"role": "user", "content": context}])
        return response.strip()
    except Exception as e:
        # Fallback if LLM fails
        if status == "✅ PASS":
            return f"Environment configured successfully. {commands['success']}/{commands['total']} commands executed, {tests['passed']}/{tests['total_tests']} tests passed."
        elif status == "⚠️ PARTIAL":
            return f"Environment partially configured. {commands['success']}/{commands['total']} commands succeeded. {commands['failed']} commands failed, {tests['failed']} tests failed."
        else:
            return f"Environment configuration failed. {commands['failed']}/{commands['total']} commands failed. {tests['failed']}/{tests['total_tests']} tests failed."


def _build_next_actions(summary: Dict[str, Any]) -> List[str]:
    actions: List[str] = []
    tests = summary["tests"]
    commands = summary["commands"]
    tool_summary = summary["tools"]

    if tests["collect_success"] is False:
        actions.append(
            "Fix pytest collect first (imports, conftest path issues, missing environment variables)."
        )

    if tests["pytest_executed"] and tests["pass_rate"] < 0.5:
        actions.append(
            "Prioritize top errors in error_breakdown and resolve dependency/runtime mismatches."
        )

    if commands["failed"] > 0:
        actions.append(
            "Replay failed setup commands in container and capture stderr for each failing step."
        )

    if tool_summary["total_calls"] == 0:
        actions.append("No tool stats found; verify tool execution and artifact copy.")

    if not actions:
        actions.append(
            "Configuration looks stable; rerun pytest to confirm reproducibility."
        )

    return actions


def _write_markdown(summary: Dict[str, Any], memory_md_path: Path) -> None:
    run_meta = summary["run_meta"]
    commands = summary["commands"]
    tools = summary["tools"]
    tests = summary["tests"]

    # Determine status
    success_rate = commands["success_rate"]
    test_pass_rate = tests["pass_rate"]
    status = (
        "✅ PASS"
        if success_rate >= 0.9 and test_pass_rate >= 0.8
        else "⚠️ PARTIAL"
        if success_rate >= 0.7
        else "❌ FAIL"
    )

    # Generate LLM summary
    llm_summary = _generate_llm_summary(summary, status)

    lines: List[str] = [
        "---",
        f"repo: {run_meta['full_name']}",
        f"status: {status}",
        f"language: {run_meta.get('language')}",
        f"image: {run_meta.get('namespace')}",
        f"save_mode: {run_meta.get('save_mode')}",
        f"generated: {summary['generated_at_utc']}",
        "---",
        "",
        f"# {run_meta['full_name']}",
        "",
        f"**Status**: {status}",
        f"**Success Rate**: {commands['success_rate'] * 100:.1f}% ({commands['success']}/{commands['total']})",
        f"**Test Pass Rate**: {test_pass_rate * 100:.1f}% ({tests['passed']}/{tests['total_tests']})",
        "",
        "## Configuration Summary",
        llm_summary,
        "",
        "## Configuration Details",
        f"- **LLM**: {run_meta.get('llm')}",
        f"- **Base Image**: {run_meta.get('namespace')}",
        f"- **Save Mode**: {run_meta.get('save_mode')}",
        f"- **Repo Dockerfile**: {'Yes' if run_meta.get('use_repo_dockerfile') else 'No'}",
        "",
        "## Key Installations",
    ]

    if commands["install_commands"]:
        for cmd in commands["install_commands"][-10:]:
            lines.append(f"- `{cmd}`")
    else:
        lines.append("- No package installations detected")

    if commands["failed_commands"]:
        lines.extend(["", "## Failed Commands (Top Issues)"])
        for item in commands["failed_commands"][:5]:
            lines.append(f"- `{item['command']}` (rc={item['returncode']})")

    if tests["pytest_executed"]:
        lines.extend(["", "## Test Results"])
        lines.append(
            f"- Total: {tests['total_tests']} | Passed: {tests['passed']} | Failed: {tests['failed']}"
        )
        if tests["error_breakdown"]:
            lines.append("- Top Errors:")
            for key, count in sorted(
                tests["error_breakdown"].items(), key=lambda x: x[1], reverse=True
            )[:3]:
                lines.append(f"  - {key}: {count}")

    lines.extend(
        [
            "",
            "## Next Steps",
        ]
    )
    for action in summary["next_actions"][:3]:
        lines.append(f"- {action}")

    lines.extend(
        [
            "",
            "## Artifacts",
            f"- trajectory.json: {summary['artifacts_presence'].get('trajectory', False)}",
            f"- pytest_results: {summary['artifacts_presence'].get('run_pytest_results', False)}",
        ]
    )

    with memory_md_path.open("w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def generate_run_memory_summary(
    full_name: str,
    root_path: str,
    run_meta: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Generate run-level memory artifacts under output/<owner>/<repo>/.
    """
    output_dir = Path(root_path) / "output" / full_name
    output_dir.mkdir(parents=True, exist_ok=True)

    inner_commands = _safe_read_json(output_dir / "inner_commands.json")
    outer_commands = _safe_read_json(output_dir / "outer_commands.json")
    tool_stats = _safe_read_json(output_dir / "tool_stats.json")
    pytest_results = _safe_read_json(output_dir / "run_pytest_results.json")
    collect_results = _safe_read_json(output_dir / "run_pytest_collect_results.json")
    trajectory = _safe_read_json(output_dir / "trajectory.json")

    if not isinstance(inner_commands, list):
        inner_commands = []
    if not isinstance(outer_commands, list):
        outer_commands = []
    if not isinstance(tool_stats, dict):
        tool_stats = {}

    summary: Dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "run_meta": run_meta,
        "artifacts_presence": {
            "inner_commands": (output_dir / "inner_commands.json").exists(),
            "outer_commands": (output_dir / "outer_commands.json").exists(),
            "tool_stats": (output_dir / "tool_stats.json").exists(),
            "run_pytest_results": (output_dir / "run_pytest_results.json").exists(),
            "run_pytest_collect_results": (
                output_dir / "run_pytest_collect_results.json"
            ).exists(),
            "trajectory": (output_dir / "trajectory.json").exists(),
        },
        "commands": _summarize_commands(inner_commands),
        "tools": _summarize_tools(tool_stats),
        "tests": _summarize_tests(pytest_results, collect_results),
        "trajectory": _summarize_trajectory(trajectory),
        "outer_command_entries": len(outer_commands),
    }
    summary["next_actions"] = _build_next_actions(summary)

    memory_json_path = output_dir / "memory.json"
    memory_md_path = output_dir / "memory.md"

    with memory_json_path.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    _write_markdown(summary, memory_md_path)
    return summary
