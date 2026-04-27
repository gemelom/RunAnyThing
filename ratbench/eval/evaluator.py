#!/usr/bin/env python3
"""Post-hoc container evaluation.

Runs language-specific test commands inside a still-running container,
parses the results on the host, and writes structured JSON files that
the scorers in ``ratbench.eval.common.scorers`` expect.
"""

import json
import os
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from typing import Dict, List

# ---------------------------------------------------------------------------
# Error categorisation (mirrors rat/tools/run_pytest.py)
# ---------------------------------------------------------------------------

_ERROR_PATTERNS = [
    (r"ModuleNotFoundError:", "ModuleNotFoundError"),
    (r"ImportError:", "ImportError"),
    (r"AttributeError:", "AttributeError"),
    (r"AssertionError", "AssertionError"),
    (r"TypeError:", "TypeError"),
    (r"ValueError:", "ValueError"),
    (r"KeyError:", "KeyError"),
    (r"IndexError:", "IndexError"),
    (r"NameError:", "NameError"),
    (r"FileNotFoundError:", "FileNotFoundError"),
    (r"RuntimeError:", "RuntimeError"),
    (r"OSError:", "OSError"),
    (r"IOError:", "IOError"),
    (r"ZeroDivisionError:", "ZeroDivisionError"),
    (r"SyntaxError:", "SyntaxError"),
    (r"IndentationError:", "IndentationError"),
    (r"MemoryError:", "MemoryError"),
    (r"RecursionError:", "RecursionError"),
    (r"TimeoutError:", "TimeoutError"),
    (r"ConnectionError:", "ConnectionError"),
    (r"PermissionError:", "PermissionError"),
]


def _categorize_error(text: str) -> str:
    for pattern, error_type in _ERROR_PATTERNS:
        if re.search(pattern, text):
            return error_type
    return "OtherError"


# ---------------------------------------------------------------------------
# JUnit XML parsing (host-side)
# ---------------------------------------------------------------------------


def _parse_junit_xml(xml_path: str) -> dict:
    """Parse a JUnit XML file into the scorer-expected dict."""
    result = {
        "summary": {
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": 0,
            "xfailed": 0,
            "xpassed": 0,
        },
        "error_breakdown": defaultdict(int),
        "failed_tests": [],
        "error_tests": [],
        "raw_output": "",
    }

    tree = ET.parse(xml_path)
    root = tree.getroot()

    testsuites = root.findall(".//testsuite") if root.tag == "testsuites" else [root]

    for testsuite in testsuites:
        result["summary"]["total_tests"] += int(testsuite.get("tests", 0))
        result["summary"]["failed"] += int(testsuite.get("failures", 0))
        result["summary"]["errors"] += int(testsuite.get("errors", 0))
        result["summary"]["skipped"] += int(testsuite.get("skipped", 0))

        for testcase in testsuite.findall("testcase"):
            classname = testcase.get("classname", "")
            name = testcase.get("name", "")
            test_id = f"{classname}::{name}" if classname else name

            failure = testcase.find("failure")
            error = testcase.find("error")
            skipped = testcase.find("skipped")

            if failure is not None:
                msg = failure.get("message", "") + "\n" + (failure.text or "")
                error_type = _categorize_error(msg)
                result["failed_tests"].append(
                    {
                        "test_id": test_id,
                        "error_type": error_type,
                        "error_message": (failure.get("message", ""))[:200],
                    }
                )
                result["error_breakdown"][error_type] += 1

            elif error is not None:
                msg = error.get("message", "") + "\n" + (error.text or "")
                error_type = _categorize_error(msg)
                result["error_tests"].append(
                    {
                        "test_id": test_id,
                        "error_type": error_type,
                        "error_message": (error.get("message", ""))[:200],
                    }
                )
                result["error_breakdown"][error_type] += 1

            elif skipped is None:
                result["summary"]["passed"] += 1

    result["error_breakdown"] = dict(result["error_breakdown"])
    return result


# ---------------------------------------------------------------------------
# Host-side: docker cp helper
# ---------------------------------------------------------------------------


def _docker_cp(container_id: str, source: str, dest: str) -> bool:
    """Copy a file from container to host via ``docker cp``."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    result = subprocess.run(
        ["docker", "cp", f"{container_id}:{source}", dest],
        capture_output=True,
        text=True,
        timeout=30,
    )
    return result.returncode == 0


# ---------------------------------------------------------------------------
# Python evaluator
# ---------------------------------------------------------------------------

_PYTEST_XML_CONTAINER = "/repo/logs/junit_report.xml"
_COLLECT_ERROR_RE = re.compile(
    r"^(ERROR|FAILED|ERRORS|E\s+)|"
    r"(ImportError|ModuleNotFoundError|SyntaxError|AttributeError):|"
    r":\s*(ERROR|FAILED)\s*$",
    re.IGNORECASE,
)


def _evaluate_python(
    executor,
    container_id: str,
    root_path: str,
    full_name: str,
    test_timeout: int = 600,
    collect_timeout: int = 120,
    deadline: float | None = None,
    **_kwargs,
) -> dict:
    """Run pytest collect + pytest inside the container, write result JSONs."""

    output_dir = f"{root_path}/output/{full_name}"
    os.makedirs(output_dir, exist_ok=True)

    results = {}

    def _remaining(default: int) -> int:
        if deadline is None:
            return default
        rem = deadline - time.time()
        if rem <= 0:
            return 0
        return int(min(rem, default))

    # --- 1. pytest --collect-only ---
    print("  [eval] Running pytest --collect-only ...")
    ct = _remaining(collect_timeout)
    if ct <= 0:
        print("  [eval] Deadline reached before collect; skipping.")
        return results
    collect_output, collect_rc = executor.execute(
        "python -m pytest --co -q /repo 2>&1",
        timeout=ct,
        container_id=container_id,
    )

    # Detect error lines in collect output
    collect_errors = [
        line.strip()
        for line in collect_output.splitlines()
        if _COLLECT_ERROR_RE.search(line.strip())
    ]
    collect_success = collect_rc in (0, 5)

    collect_result = {
        "success": collect_success,
        "returncode": collect_rc,
        "errors": collect_errors,
        "raw_output": collect_output,
    }

    collect_path = f"{output_dir}/run_pytest_collect_results.json"
    with open(collect_path, "w", encoding="utf-8") as f:
        json.dump(collect_result, f, indent=2, ensure_ascii=False)
    results["collect"] = collect_result

    # --- 2. pytest (full run with JUnit XML) ---
    print("  [eval] Running pytest ...")
    tt = _remaining(test_timeout)
    if tt <= 0:
        print("  [eval] Deadline reached before pytest; skipping.")
        return results
    pytest_cmd = (
        "python -m pytest -v --tb=short "
        "--continue-on-collection-errors "
        f"--junit-xml={_PYTEST_XML_CONTAINER} /repo 2>&1"
    )
    pytest_output, pytest_rc = executor.execute(
        pytest_cmd,
        timeout=tt,
        container_id=container_id,
    )

    # Copy JUnit XML from container to host
    host_xml_path = f"{output_dir}/junit_report.xml"
    xml_copied = _docker_cp(container_id, _PYTEST_XML_CONTAINER, host_xml_path)

    if xml_copied and os.path.exists(host_xml_path):
        try:
            parsed = _parse_junit_xml(host_xml_path)
            parsed["returncode"] = pytest_rc
            parsed["parse_method"] = "junit_xml"
            parsed["raw_output"] = ""
        except Exception as e:
            print(f"  [eval] Failed to parse JUnit XML: {e}")
            parsed = _fallback_parse_pytest_output(pytest_output)
            parsed["returncode"] = pytest_rc
            parsed["parse_method"] = "regex_fallback"
    else:
        parsed = _fallback_parse_pytest_output(pytest_output)
        parsed["returncode"] = pytest_rc
        parsed["parse_method"] = "regex_fallback"

    pytest_path = f"{output_dir}/run_pytest_results.json"
    with open(pytest_path, "w", encoding="utf-8") as f:
        json.dump(parsed, f, indent=2, ensure_ascii=False)
    results["pytest"] = parsed

    return results


def _fallback_parse_pytest_output(output: str) -> dict:
    """Regex-based fallback when JUnit XML is not available."""
    result = {
        "summary": {
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": 0,
            "xfailed": 0,
            "xpassed": 0,
        },
        "error_breakdown": defaultdict(int),
        "failed_tests": [],
        "error_tests": [],
        "raw_output": "",
    }

    patterns = [
        (r"(\d+)\s+passed", "passed"),
        (r"(\d+)\s+failed", "failed"),
        (r"(\d+)\s+error", "errors"),
        (r"(\d+)\s+skipped", "skipped"),
        (r"(\d+)\s+xfailed", "xfailed"),
        (r"(\d+)\s+xpassed", "xpassed"),
    ]
    for pattern, key in patterns:
        m = re.search(pattern, output)
        if m:
            result["summary"][key] = int(m.group(1))

    result["summary"]["total_tests"] = sum(result["summary"].values())

    # Extract failed/error test ids
    for m in re.finditer(r"FAILED\s+([\w/._:-]+)", output):
        result["failed_tests"].append(
            {
                "test_id": m.group(1),
                "error_type": "OtherError",
                "error_message": "",
            }
        )
    for m in re.finditer(r"ERROR\s+([\w/._:-]+)", output):
        result["error_tests"].append(
            {
                "test_id": m.group(1),
                "error_type": "OtherError",
                "error_message": "",
            }
        )

    result["error_breakdown"] = dict(result["error_breakdown"])
    return result


# ---------------------------------------------------------------------------
# Node.js evaluator (npm/yarn/pnpm install + test)
# ---------------------------------------------------------------------------


def _detect_npm_package_manager(executor, container_id: str) -> str:
    """Detect the package manager inside the container."""
    for lockfile, pm in [("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn")]:
        output, rc = executor.execute(
            f"test -f /repo/{lockfile} && echo yes || echo no",
            timeout=5,
            container_id=container_id,
        )
        if "yes" in output:
            return pm
    return "npm"


def _evaluate_nodejs(
    executor,
    container_id: str,
    root_path: str,
    full_name: str,
    test_timeout: int = 600,
    install_timeout: int = 300,
    deadline: float | None = None,
    **_kwargs,
) -> dict:
    """Run npm install + npm test inside the container, write result JSONs."""

    output_dir = f"{root_path}/output/{full_name}"
    os.makedirs(output_dir, exist_ok=True)
    results = {}

    def _remaining(default: int) -> int:
        if deadline is None:
            return default
        rem = deadline - time.time()
        if rem <= 0:
            return 0
        return int(min(rem, default))

    # --- 1. Detect package manager ---
    pkg_manager = _detect_npm_package_manager(executor, container_id)
    print(f"  [eval] Detected package manager: {pkg_manager}")

    if pkg_manager == "pnpm":
        install_cmd = "pnpm install"
        test_cmd = "pnpm test"
    elif pkg_manager == "yarn":
        install_cmd = "yarn install"
        test_cmd = "yarn test"
    else:
        install_cmd = "npm install"
        test_cmd = "npm test"

    # --- 2. npm install ---
    print(f"  [eval] Running {install_cmd} ...")
    it = _remaining(install_timeout)
    if it <= 0:
        print("  [eval] Deadline reached before install; skipping.")
        return results
    install_output, install_rc = executor.execute(
        f"cd /repo && CI=true {install_cmd} 2>&1",
        timeout=it,
        container_id=container_id,
    )

    install_result = _parse_npm_install_output(install_output, pkg_manager)
    install_result["returncode"] = install_rc
    install_result["success"] = install_rc == 0
    install_result["package_manager"] = pkg_manager

    install_path = f"{output_dir}/run_npm_install_results.json"
    with open(install_path, "w", encoding="utf-8") as f:
        json.dump(install_result, f, indent=2, ensure_ascii=False)
    results["install"] = install_result

    # --- 3. npm test ---
    print(f"  [eval] Running {test_cmd} ...")
    tt = _remaining(test_timeout)
    if tt <= 0:
        print("  [eval] Deadline reached before test; skipping.")
        return results
    test_output, test_rc = executor.execute(
        f"cd /repo && CI=true {test_cmd} 2>&1",
        timeout=tt,
        container_id=container_id,
    )

    test_result = _parse_npm_test_output(test_output, pkg_manager)
    test_result["returncode"] = test_rc
    test_result["success"] = test_rc == 0
    test_result["package_manager"] = pkg_manager

    test_path = f"{output_dir}/run_npm_test_results.json"
    with open(test_path, "w", encoding="utf-8") as f:
        json.dump(test_result, f, indent=2, ensure_ascii=False)
    results["test"] = test_result

    return results


def _parse_npm_install_output(output: str, pkg_manager: str) -> dict:
    """Parse npm/yarn/pnpm install output."""
    result = {
        "command": f"{pkg_manager} install",
        "success": False,
        "summary": {},
        "errors": 0,
        "warnings": 0,
        "error_messages": [],
        "warning_messages": [],
    }

    if pkg_manager == "npm":
        if "added" in output.lower() or "up to date" in output.lower():
            result["success"] = True
            result["summary"]["status"] = "SUCCESS"
        result["errors"] = len(re.findall(r"npm ERR!", output))
        result["error_messages"] = re.findall(r"npm ERR! (.+)", output)[:10]
    elif pkg_manager == "yarn":
        if "Done in" in output or "Already up-to-date" in output:
            result["success"] = True
            result["summary"]["status"] = "SUCCESS"
        result["errors"] = len(re.findall(r"error ", output, re.IGNORECASE))
        result["error_messages"] = re.findall(r"error (.+)", output, re.IGNORECASE)[:10]
    elif pkg_manager == "pnpm":
        if "dependencies:" in output.lower() or "up to date" in output.lower():
            result["success"] = True
            result["summary"]["status"] = "SUCCESS"
        result["errors"] = len(re.findall(r"ERR_", output))
        result["error_messages"] = re.findall(r"ERR_\w+ (.+)", output)[:10]

    result["warnings"] = len(re.findall(r"warn", output, re.IGNORECASE))
    result["warning_messages"] = re.findall(
        r"warn(?:ing)? (.+)", output, re.IGNORECASE
    )[:10]

    time_match = re.search(r"Done in ([\d.]+)s", output)
    result["summary"]["install_time"] = (
        f"{time_match.group(1)}s" if time_match else "N/A"
    )

    if result["errors"] > 0:
        result["success"] = False
        result["summary"]["status"] = "FAILURE"

    return result


def _parse_npm_test_output(output: str, pkg_manager: str) -> dict:
    """Parse npm test output (Jest, Mocha, etc.)."""
    result = {
        "command": f"{pkg_manager} test",
        "success": False,
        "summary": {
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "status": "UNKNOWN",
        },
        "error_breakdown": {},
    }

    # Jest format: "Tests: 5 failed, 10 passed, 15 total"
    jest_match = re.search(
        r"Tests?:\s+(?:(\d+)\s+failed,?\s*)?(?:(\d+)\s+passed,?\s*)?(\d+)\s+total",
        output,
        re.IGNORECASE,
    )
    if jest_match:
        failed = int(jest_match.group(1) or 0)
        passed = int(jest_match.group(2) or 0)
        total = int(jest_match.group(3) or 0)
        result["summary"]["total_tests"] = total
        result["summary"]["passed"] = passed
        result["summary"]["failed"] = failed
        result["success"] = failed == 0 and total > 0
        result["summary"]["status"] = "SUCCESS" if result["success"] else "FAILURE"

    # Mocha format: "15 passing" / "5 failing"
    elif "passing" in output or "failing" in output:
        passing_m = re.search(r"(\d+)\s+passing", output)
        failing_m = re.search(r"(\d+)\s+failing", output)
        pending_m = re.search(r"(\d+)\s+pending", output)
        passed = int(passing_m.group(1)) if passing_m else 0
        failed = int(failing_m.group(1)) if failing_m else 0
        skipped = int(pending_m.group(1)) if pending_m else 0
        result["summary"]["total_tests"] = passed + failed + skipped
        result["summary"]["passed"] = passed
        result["summary"]["failed"] = failed
        result["summary"]["skipped"] = skipped
        result["success"] = failed == 0 and (passed + failed) > 0
        result["summary"]["status"] = "SUCCESS" if result["success"] else "FAILURE"

    # Generic
    else:
        if "error" in output.lower() or "fail" in output.lower():
            result["summary"]["status"] = "FAILURE"
        elif "all tests passed" in output.lower() or "ok" in output.lower():
            result["summary"]["status"] = "SUCCESS"
            result["success"] = True

    # Test time
    for pattern in [r"Time:\s+([\d.]+)\s*s", r"\(([\d.]+)s\)", r"in\s+([\d.]+)\s*s"]:
        time_m = re.search(pattern, output)
        if time_m:
            result["summary"]["test_time"] = f"{time_m.group(1)}s"
            break
    else:
        result["summary"]["test_time"] = "N/A"

    # Error types
    error_types = {}
    for pattern, name in [
        (r"ReferenceError", "ReferenceError"),
        (r"TypeError", "TypeError"),
        (r"SyntaxError", "SyntaxError"),
        (r"AssertionError", "AssertionError"),
        (r"Error: Cannot find module", "ModuleNotFoundError"),
        (r"ENOENT", "FileNotFoundError"),
    ]:
        count = len(re.findall(pattern, output))
        if count:
            error_types[name] = count
    result["error_breakdown"] = error_types

    return result


# ---------------------------------------------------------------------------
# Rust evaluator (cargo build + cargo test)
# ---------------------------------------------------------------------------


def _evaluate_rust(
    executor,
    container_id: str,
    root_path: str,
    full_name: str,
    test_timeout: int = 600,
    build_timeout: int = 600,
    deadline: float | None = None,
    **_kwargs,
) -> dict:
    """Run cargo build + cargo test inside the container, write result JSONs."""

    output_dir = f"{root_path}/output/{full_name}"
    os.makedirs(output_dir, exist_ok=True)
    results = {}

    def _remaining(default: int) -> int:
        if deadline is None:
            return default
        rem = deadline - time.time()
        if rem <= 0:
            return 0
        return int(min(rem, default))

    # --- 1. cargo build ---
    print("  [eval] Running cargo build ...")
    bt = _remaining(build_timeout)
    if bt <= 0:
        print("  [eval] Deadline reached before build; skipping.")
        return results
    build_output, build_rc = executor.execute(
        "cd /repo && cargo build 2>&1",
        timeout=bt,
        container_id=container_id,
    )

    build_result = _parse_cargo_build_output(build_output)
    build_result["returncode"] = build_rc
    build_result["success"] = build_rc == 0

    build_path = f"{output_dir}/run_cargo_build_results.json"
    with open(build_path, "w", encoding="utf-8") as f:
        json.dump(build_result, f, indent=2, ensure_ascii=False)
    results["build"] = build_result

    # --- 2. cargo test ---
    print("  [eval] Running cargo test ...")
    tt = _remaining(test_timeout)
    if tt <= 0:
        print("  [eval] Deadline reached before test; skipping.")
        return results
    test_output, test_rc = executor.execute(
        "cd /repo && cargo test 2>&1",
        timeout=tt,
        container_id=container_id,
    )

    test_result = _parse_cargo_test_output(test_output, test_rc)
    test_result["returncode"] = test_rc

    test_path = f"{output_dir}/run_cargo_test_results.json"
    with open(test_path, "w", encoding="utf-8") as f:
        json.dump(test_result, f, indent=2, ensure_ascii=False)
    results["test"] = test_result

    return results


def _parse_cargo_build_output(output: str) -> dict:
    """Parse cargo build output."""
    result = {
        "command": "cargo build",
        "success": False,
        "summary": {},
        "error_count": 0,
        "warning_count": 0,
        "error_messages": [],
        "warning_messages": [],
    }

    if "Finished" in output and "error" not in output.lower():
        result["success"] = True
        result["summary"]["status"] = "SUCCESS"
    elif "error" in output.lower():
        result["summary"]["status"] = "FAILURE"
    else:
        result["summary"]["status"] = "UNKNOWN"

    result["error_count"] = len(re.findall(r"error(?:\[E\d+\])?:", output))
    result["error_messages"] = re.findall(
        r"error(?:\[E\d+\])?: ([^\n]+)", output, re.MULTILINE
    )[:10]
    result["warning_count"] = len(re.findall(r"warning:", output))
    result["warning_messages"] = re.findall(r"warning: ([^\n]+)", output, re.MULTILINE)[
        :10
    ]

    time_match = re.search(r"Finished .+ in ([\d.]+)s", output)
    result["summary"]["build_time"] = f"{time_match.group(1)}s" if time_match else "N/A"

    target_match = re.search(r"Finished (.+) target", output)
    if target_match:
        result["summary"]["build_target"] = target_match.group(1).strip()

    if result["error_count"] > 0:
        result["success"] = False
        result["summary"]["status"] = "FAILURE"
        result["error_message"] = f"Compilation failed: {result['error_count']} errors"

    return result


def _parse_cargo_test_output(output: str, returncode: int) -> dict:
    """Parse cargo test output."""
    result = {
        "command": "cargo test",
        "success": returncode == 0,
        "summary": {
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "ignored": 0,
            "status": "UNKNOWN",
        },
        "error_breakdown": {},
    }

    result_match = re.search(
        r"test result: (\w+)\.\s+(\d+) passed;\s+(\d+) failed;\s+(\d+) ignored",
        output,
        re.MULTILINE,
    )
    if result_match:
        status = result_match.group(1).upper()
        passed = int(result_match.group(2))
        failed = int(result_match.group(3))
        ignored = int(result_match.group(4))
        total = passed + failed + ignored
        result["summary"]["status"] = status
        result["summary"]["total_tests"] = total
        result["summary"]["passed"] = passed
        result["summary"]["failed"] = failed
        result["summary"]["ignored"] = ignored
    else:
        if "test result: ok" in output.lower():
            result["summary"]["status"] = "OK"
        elif "test result: FAILED" in output or "error" in output.lower():
            result["summary"]["status"] = "FAILED"

    time_match = re.search(r"Finished .+ in ([\d.]+)s", output)
    if not time_match:
        time_match = re.search(r"in ([\d.]+)s", output)
    result["summary"]["test_time"] = f"{time_match.group(1)}s" if time_match else "N/A"

    # Error types
    error_types = {}
    panic_count = len(re.findall(r"thread .+ panicked at", output))
    if panic_count:
        error_types["Panic"] = panic_count
    assertion_count = len(re.findall(r"assertion failed", output, re.IGNORECASE))
    if assertion_count:
        error_types["AssertionError"] = assertion_count
    if "no such file or directory" in output.lower():
        error_types["FileNotFoundError"] = error_types.get("FileNotFoundError", 0) + 1
    result["error_breakdown"] = error_types

    return result


# ---------------------------------------------------------------------------
# Go evaluator (go build + go test)
# ---------------------------------------------------------------------------


def _evaluate_go(
    executor,
    container_id: str,
    root_path: str,
    full_name: str,
    test_timeout: int = 600,
    build_timeout: int = 300,
    deadline: float | None = None,
    **_kwargs,
) -> dict:
    """Run go build + go test inside the container, write result JSONs."""

    output_dir = f"{root_path}/output/{full_name}"
    os.makedirs(output_dir, exist_ok=True)
    results = {}

    def _remaining(default: int) -> int:
        if deadline is None:
            return default
        rem = deadline - time.time()
        if rem <= 0:
            return 0
        return int(min(rem, default))

    # --- 1. go build ---
    print("  [eval] Running go build ./... ...")
    bt = _remaining(build_timeout)
    if bt <= 0:
        print("  [eval] Deadline reached before build; skipping.")
        return results
    build_output, build_rc = executor.execute(
        "cd /repo && go build ./... 2>&1",
        timeout=bt,
        container_id=container_id,
    )

    build_result = _parse_go_build_output(build_output)
    build_result["returncode"] = build_rc
    build_result["success"] = build_rc == 0

    build_path = f"{output_dir}/run_go_build_results.json"
    with open(build_path, "w", encoding="utf-8") as f:
        json.dump(build_result, f, indent=2, ensure_ascii=False)
    results["build"] = build_result

    # --- 2. go test ---
    print("  [eval] Running go test ./... ...")
    tt = _remaining(test_timeout)
    if tt <= 0:
        print("  [eval] Deadline reached before test; skipping.")
        return results
    test_output, test_rc = executor.execute(
        "cd /repo && go test ./... 2>&1",
        timeout=tt,
        container_id=container_id,
    )

    test_result = _parse_go_test_output(test_output, test_rc)

    test_path = f"{output_dir}/run_go_test_results.json"
    with open(test_path, "w", encoding="utf-8") as f:
        json.dump(test_result, f, indent=2, ensure_ascii=False)
    results["test"] = test_result

    return results


def _parse_go_build_output(output: str) -> dict:
    """Parse go build output."""
    result = {
        "command": "go build ./...",
        "success": False,
        "summary": {},
        "error_count": 0,
        "warning_count": 0,
        "error_messages": [],
        "warning_messages": [],
    }

    if not output.strip():
        result["success"] = True
        result["summary"]["status"] = "SUCCESS"
    elif "error" in output.lower():
        result["summary"]["status"] = "FAILURE"
    else:
        result["success"] = True
        result["summary"]["status"] = "SUCCESS"

    result["error_count"] = len(re.findall(r"^.+error.+$", output, re.MULTILINE))
    result["error_messages"] = re.findall(
        r"(?:^|\n)(?:#\s+)?[\S]+:\s*(.+)", output, re.MULTILINE
    )[:10]
    result["warning_count"] = len(re.findall(r"warning", output, re.IGNORECASE))

    if result["error_count"] > 0:
        result["success"] = False
        result["summary"]["status"] = "FAILURE"
        result["error_message"] = f"Compilation failed: {result['error_count']} errors"

    return result


def _parse_go_test_output(output: str, returncode: int) -> dict:
    """Parse go test output."""
    result = {
        "command": "go test ./...",
        "success": returncode == 0,
        "summary": {
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "status": "UNKNOWN",
        },
        "error_breakdown": {},
    }

    passed = len(re.findall(r"--- PASS:", output))
    failed = len(re.findall(r"--- FAIL:", output))
    skipped = len(re.findall(r"--- SKIP:", output))
    pkgs_ok = len(re.findall(r"^ok\s+\S+", output, re.MULTILINE))
    pkgs_fail = len(re.findall(r"^FAIL\s+\S+", output, re.MULTILINE))
    total = passed + failed + skipped

    if total == 0:
        passed = pkgs_ok
        failed = pkgs_fail
        total = passed + failed

    result["summary"]["total_tests"] = total
    result["summary"]["passed"] = passed
    result["summary"]["failed"] = failed
    result["summary"]["skipped"] = skipped

    if failed > 0:
        result["summary"]["status"] = "FAILED"
    elif total > 0:
        result["summary"]["status"] = "OK"
    elif returncode == 0:
        result["summary"]["status"] = "OK"
    else:
        result["summary"]["status"] = "FAILED"

    # Error types
    error_types = {}
    build_fail = len(re.findall(r"build failed", output, re.IGNORECASE))
    if build_fail:
        error_types["BuildError"] = build_fail
    compile_err = len(
        re.findall(r"cannot find package|undefined:|syntax error", output)
    )
    if compile_err:
        error_types["CompileError"] = compile_err
    panic_count = len(re.findall(r"panic:", output))
    if panic_count:
        error_types["Panic"] = panic_count
    assert_count = len(re.findall(r"Error Trace|Error:", output))
    if assert_count:
        error_types["AssertionError"] = assert_count
    result["error_breakdown"] = error_types

    return result


# ---------------------------------------------------------------------------
# Java evaluator (Maven or Gradle build)
# ---------------------------------------------------------------------------


def _detect_java_build_tool(executor, container_id: str) -> str:
    """Detect whether to use Maven Wrapper, Maven, Gradle Wrapper, or Gradle."""
    # Check for Maven Wrapper
    output, rc = executor.execute(
        "test -x /repo/mvnw && echo yes || echo no",
        timeout=5,
        container_id=container_id,
    )
    if "yes" in output:
        return "mvnw"
    # Check for Gradle Wrapper
    output, rc = executor.execute(
        "test -x /repo/gradlew && echo yes || echo no",
        timeout=5,
        container_id=container_id,
    )
    if "yes" in output:
        return "gradlew"
    # Check for global mvn
    output, rc = executor.execute(
        "which mvn 2>/dev/null && echo yes || echo no",
        timeout=5,
        container_id=container_id,
    )
    if "yes" in output:
        return "mvn"
    # Check for global gradle
    output, rc = executor.execute(
        "which gradle 2>/dev/null && echo yes || echo no",
        timeout=5,
        container_id=container_id,
    )
    if "yes" in output:
        return "gradle"
    # Fallback to mvn (will likely fail, but produces output)
    return "mvn"


def _evaluate_java(
    executor,
    container_id: str,
    root_path: str,
    full_name: str,
    test_timeout: int = 600,
    build_timeout: int = 600,
    deadline: float | None = None,
    **_kwargs,
) -> dict:
    """Run Maven or Gradle build (skip tests) inside the container."""

    output_dir = f"{root_path}/output/{full_name}"
    os.makedirs(output_dir, exist_ok=True)
    results = {}

    def _remaining(default: int) -> int:
        if deadline is None:
            return default
        rem = deadline - time.time()
        if rem <= 0:
            return 0
        return int(min(rem, default))

    build_tool = _detect_java_build_tool(executor, container_id)
    print(f"  [eval] Detected Java build tool: {build_tool}")

    if build_tool == "mvnw":
        cmd = "./mvnw clean install -DskipTests"
        maven_type = "Maven Wrapper (./mvnw)"
    elif build_tool == "mvn":
        cmd = "mvn clean install -DskipTests"
        maven_type = "Maven (global)"
    elif build_tool == "gradlew":
        cmd = "./gradlew clean build -x test"
        maven_type = "Gradle Wrapper (./gradlew)"
    else:
        cmd = "gradle clean build -x test"
        maven_type = "Gradle (global)"

    print(f"  [eval] Running {cmd} ...")
    bt = _remaining(build_timeout)
    if bt <= 0:
        print("  [eval] Deadline reached before build; skipping.")
        return results
    build_output, build_rc = executor.execute(
        f"cd /repo && {cmd} 2>&1",
        timeout=bt,
        container_id=container_id,
    )

    is_maven = build_tool in ("mvnw", "mvn")
    build_result = _parse_java_build_output(build_output, is_maven, build_tool)
    build_result["returncode"] = build_rc
    build_result["success"] = build_rc == 0

    # Write to the filename the scorer expects
    if is_maven:
        filename = "run_maven_install_results.json"
    else:
        filename = "run_gradle_build_results.json"
    build_path = f"{output_dir}/{filename}"
    with open(build_path, "w", encoding="utf-8") as f:
        json.dump(build_result, f, indent=2, ensure_ascii=False)
    results["build"] = build_result

    return results


def _parse_java_build_output(output: str, is_maven: bool, build_tool: str) -> dict:
    """Parse Maven or Gradle build output."""
    tool_cmd = (
        "./mvnw"
        if build_tool == "mvnw"
        else (
            "mvn"
            if build_tool == "mvn"
            else ("./gradlew" if build_tool == "gradlew" else "gradle")
        )
    )
    if is_maven:
        command = f"{tool_cmd} clean install -DskipTests"
    else:
        command = f"{tool_cmd} clean build -x test"

    result = {
        "command": command,
        "success": False,
        "summary": {"status": "UNKNOWN", "build_time": "N/A"},
        "error_message": "",
    }

    if is_maven:
        if "BUILD SUCCESS" in output:
            result["success"] = True
            result["summary"]["status"] = "SUCCESS"
        elif "BUILD FAILURE" in output:
            result["summary"]["status"] = "FAILURE"
        time_match = re.search(r"Total time:\s+(.+?)(?:\n|$)", output, re.IGNORECASE)
        if time_match:
            result["summary"]["build_time"] = time_match.group(1).strip()
    else:
        if "BUILD SUCCESSFUL" in output:
            result["success"] = True
            result["summary"]["status"] = "SUCCESS"
        elif "BUILD FAILED" in output:
            result["summary"]["status"] = "FAILURE"
        time_match = re.search(
            r"BUILD (?:SUCCESSFUL|FAILED) in (.+?)(?:\n|$)", output, re.IGNORECASE
        )
        if time_match:
            result["summary"]["build_time"] = time_match.group(1).strip()

    # Extract error messages on failure
    if not result["success"]:
        error_patterns = (
            [
                r"\[ERROR\]\s+(.+?)(?:\n|$)",
                r"Failed to execute goal.*?(?:\n|$)",
                r"Compilation failure.*?(?:\n|$)",
            ]
            if is_maven
            else [
                r"FAILURE: (.+?)(?:\n\n|\* Try:)",
                r"\* What went wrong:.*?(?=\n\*|\n\n|$)",
                r"> (.+?)(?:\n|$)",
                r"Compilation failed.*?(?:\n|$)",
            ]
        )
        error_messages = []
        for pattern in error_patterns:
            matches = re.findall(pattern, output, re.DOTALL | re.IGNORECASE)
            error_messages.extend(matches[:3])
        if error_messages:
            cleaned = [msg.strip()[:200] for msg in error_messages if msg.strip()]
            result["error_message"] = "\n".join(cleaned[:5])

    return result


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def evaluate_container(
    executor,
    container_id: str,
    root_path: str,
    full_name: str,
    language: str,
    test_timeout: int = 600,
    collect_timeout: int = 120,
    deadline: float | None = None,
) -> dict:
    """Run post-hoc evaluation inside a running container.

    Dispatches to language-specific evaluators.  Returns a dict of
    evaluation results keyed by evaluation step name.
    """
    evaluators = {
        "python": _evaluate_python,
        "nodejs": _evaluate_nodejs,
        "rust": _evaluate_rust,
        "go": _evaluate_go,
        "java": _evaluate_java,
    }

    fn = evaluators.get(language.lower())
    if fn is None:
        print(f"  [eval] No evaluator for language '{language}'; skipping")
        return {}

    return fn(
        executor,
        container_id,
        root_path,
        full_name,
        test_timeout=test_timeout,
        collect_timeout=collect_timeout,
        deadline=deadline,
    )
