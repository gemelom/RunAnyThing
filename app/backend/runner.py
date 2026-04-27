"""Async pipeline runner that wraps rat/cli.py with SSE event emission."""

import asyncio
import json
import os
import re
import sys
import uuid
from asyncio import Queue
from datetime import datetime
from pathlib import Path
from typing import Optional

from rat.tool_schemas import get_tool_schemas

from .schemas import (
    LogEntry,
    Stage,
    StageStatus,
    TaskResult,
    TaskStatus,
    TestCommand,
    ToolCallEvent,
)

# ANSI color code regex
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
TOOL_EVENT_MARKER = "@@RAT_TOOL_CALL@@"
TOOL_SCHEMA_MAP = {
    tool["function"]["name"]: tool["function"] for tool in get_tool_schemas()
}


def strip_ansi(text: str) -> str:
    """Remove ANSI color codes from text."""
    return ANSI_RE.sub("", text)


def parse_tool_call_marker(line: str) -> Optional[dict]:
    """Parse structured tool-call marker lines emitted by CodeAgent."""
    if not line.startswith(TOOL_EVENT_MARKER):
        return None
    payload = line[len(TOOL_EVENT_MARKER) :].strip()
    if not payload:
        return None
    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or not data.get("tool_name"):
        return None
    if not isinstance(data.get("tool_args"), dict):
        data["tool_args"] = {}
    return data


PHASE_COMPLETE_MARKERS = {
    "Successfully cloned": Stage.CLONING,
    "SetupAgent starts": Stage.ANALYZING,
    "Create container": Stage.BUILDING,
    "Configuring environment": Stage.CONFIGURING,
    "Phase 5": Stage.TESTING,
}

# Map from Phase names to Stage for start detection
STAGE_START_MARKERS = {
    "Starting execution: Phase 1": Stage.CLONING,
    "Starting execution: Phase 2": Stage.ANALYZING,
    "Starting execution: Phase 3": Stage.BUILDING,
    "Starting execution: Phase 4": Stage.CONFIGURING,
    "Starting execution: Phase 5": Stage.TESTING,
}

# Error patterns
ERROR_PATTERNS = [
    re.compile(r"error(?:\s|:|\s+-\s+)(.+)", re.IGNORECASE),
    re.compile(r"failed(?:\s|:|\s+-\s+)(.+)", re.IGNORECASE),
    re.compile(r"exception(?:\s|:|\s+-\s+)(.+)", re.IGNORECASE),
]


def parse_stage_from_line(line: str) -> Optional[tuple[Stage, str]]:
    """Parse a line and return (Stage, event_type) if it matches a stage marker."""
    for marker, stage in STAGE_START_MARKERS.items():
        if marker in line:
            return stage, "start"
    for marker, stage in PHASE_COMPLETE_MARKERS.items():
        if marker in line:
            return stage, "complete"
    for pattern in ERROR_PATTERNS:
        match = pattern.search(line)
        if match:
            return None, f"error:{match.group(1)[:200]}"
    return None, "log"


def detect_language_from_line(line: str) -> Optional[str]:
    """Try to extract language from output lines."""
    # Look for language detection output
    match = re.search(r"Detected language:\s*(\w+)", line, re.IGNORECASE)
    if match:
        return match.group(1)
    match = re.search(r"Language:\s*(\w+)", line, re.IGNORECASE)
    if match:
        return match.group(1)
    return None


def detect_base_image(line: str) -> Optional[str]:
    """Try to extract base image from output lines."""
    match = re.search(r"FROM\s+([^\s]+)", line)
    if match:
        return match.group(1)
    match = re.search(r"Base image:\s*(.+)", line, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return None


def detect_test_result(line: str) -> Optional[bool]:
    """Try to detect test pass/fail from output lines."""
    line_lower = line.lower()
    if (
        "test result:" in line_lower
        or "tests passed" in line_lower
        or "all tests passed" in line_lower
    ):
        return True
    if "test result: failed" in line_lower or "tests failed" in line_lower:
        return False
    return None


def extract_test_command(line: str) -> Optional[str]:
    """Extract test command from output lines. Only matches actual shell commands, not descriptions."""
    # Skip lines that look like descriptions/help text
    if any(skip in line for skip in ["Behavior:", "Features:", "# ", "Usage:", "http"]):
        return None

    # Match actual command patterns (command starts with executable)
    patterns = [
        r"^(pytest(?:\s+\S+)*)",  # pytest or pytest <args>
        r"^(python3?\s+[^&\n]+)",  # python or python3 <args>
        r"^(make\s+test[^\s]*)",  # make test
        r"^(npm\s+test[^\s]*)",  # npm test
        r"^(yarn\s+test[^\s]*)",  # yarn test
        r"^(cargo\s+test[^\s]*)",  # cargo test
        r"^(go\s+test[^\s]*)",  # go test
        r"^(gradle\s+test[^\s]*)",  # gradle test
        r"^(mvn\s+test[^\s]*)",  # mvn test
        r"^(poetry\s+run\s+pytest[^\s]*)",  # poetry run pytest
        r"^(pip\s+install[^\n]+)",  # pip install
        r"^(pip3\s+install[^\n]+)",  # pip3 install
    ]
    for pattern in patterns:
        match = re.search(pattern, line, re.IGNORECASE)
        if match:
            cmd = match.group(1).strip()
            # Clean up trailing punctuation
            cmd = re.sub(r"[.,;:\s]+$", "", cmd)
            # Skip if it looks like a description (contains many spaces or special chars)
            if len(cmd) > 3 and len(cmd.split()) <= 10:
                return cmd[:150]
    return None


def extract_entry_point(line: str) -> Optional[str]:
    """Extract program entry point from output lines."""
    patterns = [
        r"(?:entry point|main|entrypoint|run|start).*?[:\s]+([^\n]+)",
        r"def (main|run|start)\(",
        r"if __name__ == ['\"]__main__['\"]",
        r"(?:python|go|node|npm|cargo|java|javac).*?\.(py|go|js|ts|rs|java|cpp|c)",
    ]
    for pattern in patterns:
        match = re.search(pattern, line, re.IGNORECASE)
        if match:
            entry = match.group(0).strip()
            # Clean up
            entry = re.sub(r"['\"`]+", "", entry).strip()
            if len(entry) > 3:
                return entry[:150]
    return None


class TaskContext:
    """Holds state for a running task."""

    def __init__(
        self,
        task_id: str,
        repo_url: str,
        repo_name: str,
        output_dir: Path,
        repo_path: Optional[str] = None,
    ):
        self.task_id = task_id
        self.repo_url = repo_url
        self.repo_name = repo_name
        self.repo_path = repo_path or repo_url
        self.output_dir = output_dir
        self.status = TaskStatus.PENDING
        self.current_stage = Stage.CLONING
        self.stages = {
            Stage.CLONING: StageStatus.PENDING,
            Stage.ANALYZING: StageStatus.PENDING,
            Stage.BUILDING: StageStatus.PENDING,
            Stage.CONFIGURING: StageStatus.PENDING,
            Stage.TESTING: StageStatus.PENDING,
        }
        self.result = TaskResult(
            task_id=task_id,
            status=TaskStatus.PENDING,
        )
        self.log_entries: list[LogEntry] = []
        self.tool_calls: list[ToolCallEvent] = []
        self.dockerfile_content: Optional[str] = None
        self.error: Optional[str] = None
        self.created_at = datetime.utcnow()
        self.completed_at: Optional[datetime] = None
        self.event_queue: Queue = Queue()
        self._log_file: Optional[Path] = None
        self._dockerfile_path: Optional[Path] = None

    def log_file(self) -> Path:
        if self._log_file is None:
            self._log_file = self.output_dir / "pipeline.log"
        return self._log_file

    def dockerfile_path(self) -> Path:
        if self._dockerfile_path is None:
            self._dockerfile_path = self.output_dir / "Dockerfile"
        return self._dockerfile_path

    async def emit(self, event_type: str, data: dict):
        """Put an event into the SSE queue."""
        await self.event_queue.put(
            {"type": event_type, "data": data, "timestamp": datetime.utcnow()}
        )

    def append_log(self, line: str, stage: Optional[Stage] = None):
        self.log_entries.append(
            LogEntry(
                timestamp=datetime.utcnow(),
                line=line,
                stage=stage or self.current_stage,
            )
        )

    async def append_tool_call(self, tool_name: str, tool_args: dict):
        schema = TOOL_SCHEMA_MAP.get(tool_name, {})
        event = ToolCallEvent(
            tool_name=tool_name,
            tool_args=tool_args,
            tool_description=schema.get("description"),
            stage=self.current_stage,
        )
        self.tool_calls.append(event)
        self.result.tool_calls.append(event)
        await self.emit(
            "tool_call",
            {
                "tool_name": event.tool_name,
                "tool_args": event.tool_args,
                "tool_description": event.tool_description,
                "stage": event.stage.value if event.stage else "unknown",
                "timestamp": event.timestamp.isoformat(),
            },
        )

    async def update_stage(self, stage: Stage, status: StageStatus, message: str = ""):
        self.stages[stage] = status
        if status == StageStatus.IN_PROGRESS:
            self.current_stage = stage
        await self.emit(
            "stage_update",
            {
                "stage": stage.value,
                "status": status.value,
                "message": message,
                "timestamp": datetime.utcnow().isoformat(),
            },
        )


def _build_env(root_path: str) -> dict:
    """Build environment variables from .env for the subprocess."""
    # Load from parent dir's .env via rat.config
    try:
        sys.path.insert(0, str(Path(__file__).parent.parent.parent))
        from rat.config import config

        env = {
            "DEEPSEEK_API_KEY": config.DEEPSEEK_API_KEY,
            "DEEPSEEK_BASE_URL": config.DEEPSEEK_BASE_URL,
            "GLM_API_KEY": config.GLM_API_KEY,
            "GLM_BASE_URL": config.GLM_BASE_URL,
            "OPENAI_API_KEY": config.OPENAI_API_KEY,
            "OPENAI_BASE_URL": config.OPENAI_BASE_URL,
            "TONGYI_API_KEY": config.TONGYI_API_KEY,
            "TONGYI_BASE_URL": config.TONGYI_BASE_URL,
            "OLLAMA_API_KEY": config.OLLAMA_API_KEY,
            "OLLAMA_BASE_URL": config.OLLAMA_BASE_URL,
            "GITHUB_TOKEN": config.GITHUB_TOKEN,
            "WANDB_API_KEY": config.WANDB_API_KEY or "",
            "WANDB_ENTITY": config.WANDB_ENTITY or "",
        }
        return env
    except Exception:
        return os.environ.copy()


async def run_pipeline(ctx: TaskContext, opts: dict):
    """Run the rat/cli.py pipeline as an async subprocess."""
    task_id = ctx.task_id
    repo_name = ctx.repo_name
    is_zip_upload = opts.get("is_zip_upload", False)

    # Build command
    root_path = str(ctx.output_dir)

    cli_path = str(Path(__file__).parent.parent.parent / "rat" / "cli.py")

    if is_zip_upload:
        # Use rat/cli.py for ZIP uploads
        cmd = [
            sys.executable,
            cli_path,
            "--zip_path",
            ctx.repo_path,
            "--root_path",
            root_path,
            "--num_turn",
            str(opts.get("max_turns", 25)),
            "--llm",
            opts.get("llm_model", "deepseek-chat"),
            "--timeout",
            str(opts.get("command_timeout", 300)),
            "--save_mode",
            "dockerfile",
        ]
    else:
        # Use rat/cli.py for GitHub repos
        cmd = [
            sys.executable,
            cli_path,
            "--full_name",
            repo_name,
            "--root_path",
            root_path,
            "--num_turn",
            str(opts.get("max_turns", 25)),
            "--llm",
            opts.get("llm_model", "deepseek-chat"),
            "--timeout",
            str(opts.get("command_timeout", 300)),
            "--save_mode",
            "dockerfile",
        ]

    if opts.get("use_repo_dockerfile"):
        cmd.append("--use-dockerfile")
    if opts.get("use_uv"):
        cmd.append("--use-uv")
    if opts.get("use_custom_plan"):
        cmd.append("--custom-plan")
    if opts.get("context_strategy"):
        cmd.extend(["--context-strategy", opts.get("context_strategy")])

    env = _build_env(root_path)
    env["PYTHONUNBUFFERED"] = "1"

    ctx.status = TaskStatus.RUNNING
    await ctx.emit("task_started", {"task_id": task_id})

    # Start async subprocess
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=env,
        cwd=str(Path(__file__).parent.parent.parent),
    )

    # Read stdout line by line
    async def read_stdout():
        nonlocal ctx
        stage_buffer = ctx.current_stage
        last_lang: Optional[str] = None
        last_image: Optional[str] = None

        while True:
            try:
                # Add timeout to prevent indefinite blocking
                line_bytes = await asyncio.wait_for(
                    process.stdout.readline(), timeout=2.0
                )
            except asyncio.TimeoutError:
                # Timeout waiting for output, continue loop
                continue
            except Exception as e:
                print(f"Error reading stdout: {e}")
                break

            if not line_bytes:
                break
            line = line_bytes.decode("utf-8", errors="replace").rstrip()
            # Create plain text version for parsing
            line_plain = strip_ansi(line)
            if not line_plain.strip():
                continue

            tool_event = parse_tool_call_marker(line_plain)
            if tool_event:
                await ctx.append_tool_call(
                    tool_event["tool_name"], tool_event.get("tool_args", {})
                )
                continue

            # Write to log file
            with open(ctx.log_file(), "a") as f:
                f.write(line + "\n")

            # Parse stage from line (use plain text for parsing)
            parsed_stage, event_type = parse_stage_from_line(line_plain)

            if event_type == "start" and parsed_stage:
                await ctx.update_stage(parsed_stage, StageStatus.IN_PROGRESS, line)
                stage_buffer = parsed_stage

            elif event_type == "complete" and parsed_stage:
                await ctx.update_stage(parsed_stage, StageStatus.COMPLETED, line)

            elif event_type == "log":
                # Try to extract useful metadata
                lang = detect_language_from_line(line)
                if lang:
                    last_lang = lang
                    ctx.result.language = lang
                img = detect_base_image(line)
                if img:
                    last_image = img
                    ctx.result.base_image = img
                test_res = detect_test_result(line)
                if test_res is not None:
                    ctx.result.test_passed = test_res
                if "test" in line.lower() and (
                    "summary" in line.lower() or "result" in line.lower()
                ):
                    ctx.result.test_summary = (
                        (ctx.result.test_summary or "") + line + "\n"
                    )
                # Extract test commands
                test_cmd = extract_test_command(line)
                if test_cmd and not any(
                    tc.command == test_cmd for tc in ctx.result.test_commands
                ):
                    ctx.result.test_commands.append(
                        TestCommand(command=test_cmd, source="log")
                    )
                # Extract entry point
                if ctx.result.entry_point is None:
                    ep = extract_entry_point(line)
                    if ep:
                        ctx.result.entry_point = ep

            elif event_type.startswith("error:"):
                ctx.error = event_type.split(":", 1)[1]
                await ctx.emit(
                    "error",
                    {
                        "message": ctx.error,
                        "stage": stage_buffer.value if stage_buffer else "unknown",
                    },
                )

            # Emit log line (send both colored and plain text)
            await ctx.emit(
                "log",
                {
                    "line": line_plain,
                    "line_colored": line,
                    "stage": stage_buffer.value if stage_buffer else "unknown",
                    "timestamp": datetime.utcnow().isoformat(),
                },
            )

            ctx.append_log(line_plain, stage_buffer)

        return process.returncode

    read_task = asyncio.create_task(read_stdout())
    returncode = await read_task

    # Check for Dockerfile output (generated by generate_final_dockerfile)
    dockerfile_path = Path(root_path) / "output" / repo_name / "Dockerfile"
    if dockerfile_path.exists():
        ctx.dockerfile_content = dockerfile_path.read_text()
        ctx.result.dockerfile_content = ctx.dockerfile_content
        with open(ctx.dockerfile_path(), "w") as f:
            f.write(ctx.dockerfile_content)

    # Read construct_test_result.json for suggested test commands
    construct_test_path = (
        Path(root_path) / "output" / repo_name / "construct_test_result.json"
    )
    if construct_test_path.exists():
        try:
            import json as json_module

            with open(construct_test_path, "r", encoding="utf-8") as f:
                construct_data = json_module.load(f)

            # Extract suggested commands from construct_test_result.json
            suggested_commands = construct_data.get("suggested_commands", [])
            for cmd_info in suggested_commands:
                if isinstance(cmd_info, dict):
                    cmd_type = cmd_info.get("type", "")
                    cmd = cmd_info.get("command", "")
                    if cmd and not any(
                        tc.command == cmd for tc in ctx.result.test_commands
                    ):
                        ctx.result.test_commands.append(
                            TestCommand(
                                command=cmd,
                                description=cmd_info.get("description"),
                                type=cmd_type,
                                source=cmd_info.get("source", "construct_test"),
                            )
                        )
                elif isinstance(cmd_info, str) and not any(
                    tc.command == cmd_info for tc in ctx.result.test_commands
                ):
                    ctx.result.test_commands.append(
                        TestCommand(command=cmd_info, source="construct_test")
                    )

            # Also extract test functions info if available
            test_functions = construct_data.get("test_info", {}).get(
                "test_functions", []
            )
            if test_functions:
                ctx.result.test_functions = test_functions[:50]  # Store for display
                # Add individual test function commands
                for func in test_functions[:20]:  # Limit to first 20
                    test_file = func.get("file", "")
                    test_name = func.get("name", "")
                    if test_file and test_name:
                        # Convert file path to pytest format
                        rel_path = test_file.replace("/repo/", "")
                        cmd = f"pytest {rel_path}::{test_name}"
                        if not any(
                            tc.command == cmd for tc in ctx.result.test_commands
                        ):
                            ctx.result.test_commands.append(
                                TestCommand(
                                    command=cmd,
                                    description=func.get("docstring", ""),
                                    type="test",
                                    source="test_function",
                                )
                            )
        except Exception as e:
            print(f"Failed to read construct_test_result.json: {e}")

    # Also check for pytest results
    pytest_results_path = (
        Path(root_path) / "output" / repo_name / "run_pytest_results.json"
    )
    if pytest_results_path.exists():
        try:
            import json as json_module

            with open(pytest_results_path, "r", encoding="utf-8") as f:
                pytest_data = json_module.load(f)

            # Extract test summary
            summary = pytest_data.get("summary", {})
            if summary:
                passed = summary.get("passed", 0)
                failed = summary.get("failed", 0)
                total = summary.get("total_tests", 0)
                if total > 0:
                    ctx.result.test_summary = (
                        f"Total: {total}, Passed: {passed}, Failed: {failed}"
                    )
                    if failed == 0 and passed > 0:
                        ctx.result.test_passed = True
                    elif failed > 0:
                        ctx.result.test_passed = False
        except Exception as e:
            print(f"Failed to read run_pytest_results.json: {e}")

    # Read memory.md for configuration summary
    # ctx.repo_path = /home/.../input/repo/{owner}/{repo}
    # Need to find root_path first (parent of input/)
    repo_input_path = ctx.repo_path
    if repo_input_path and "input/repo" in repo_input_path:
        root_path_for_memory = repo_input_path.split("input/repo")[0]
    else:
        # Fallback: use output_dir's parent
        root_path_for_memory = str(ctx.output_dir.parent.parent)

    memory_path = Path(root_path_for_memory) / "output" / repo_name / "memory.md"
    if memory_path.exists():
        try:
            ctx.result.memory_summary = memory_path.read_text(encoding="utf-8")
            print(f"Loaded memory.md from: {memory_path}")
        except Exception as e:
            print(f"Failed to read memory.md: {e}")

    # Store logs for replay
    ctx.result.logs = [
        {
            "line": entry.line,
            "stage": entry.stage.value if entry.stage else "unknown",
            "timestamp": entry.timestamp.isoformat(),
        }
        for entry in ctx.log_entries
    ]

    # Sort test commands: run first, then test, then collect, then others
    type_order = {"run": 0, "test": 1, "collect": 2}
    ctx.result.test_commands.sort(
        key=lambda tc: (type_order.get(tc.type or "", 99), tc.source or "")
    )

    # Determine final status
    if returncode == 0:
        ctx.status = TaskStatus.COMPLETED
        ctx.error = None
        # Mark all stages complete
        for stage in Stage:
            if stage != Stage.DONE:
                if ctx.stages.get(stage) != StageStatus.COMPLETED:
                    await ctx.update_stage(stage, StageStatus.COMPLETED, "Completed")
        await ctx.update_stage(Stage.DONE, StageStatus.COMPLETED, "Pipeline completed")
    else:
        ctx.status = TaskStatus.FAILED
        ctx.error = ctx.error or f"Process exited with code {returncode}"
        await ctx.update_stage(ctx.current_stage, StageStatus.ERROR, ctx.error)

    ctx.result.status = ctx.status
    ctx.result.error = ctx.error
    ctx.completed_at = datetime.utcnow()
    ctx.result.completed_at = ctx.completed_at

    await ctx.emit(
        "task_completed",
        {
            "status": ctx.status.value,
            "error": ctx.error,
            "result": ctx.result.model_dump(mode="json"),
        },
    )


# Task registry
_tasks: dict[str, TaskContext] = {}
_tasks_lock = asyncio.Lock()


async def create_task(repo_url: str, opts: dict) -> TaskContext:
    """Create and register a new task."""
    # Normalize repo URL to owner/repo
    repo_name = _normalize_repo(repo_url)

    task_id = str(uuid.uuid4())[:8]
    # Use /tmp for task output to avoid filesystem issues
    output_dir = Path("/tmp") / "runanything" / task_id
    output_dir.mkdir(parents=True, exist_ok=True)

    # For GitHub repos, repo_path is in input/repo
    root_path = str(Path(__file__).parent.parent.parent)
    repo_path = str(Path(root_path) / "input" / "repo" / repo_name)

    ctx = TaskContext(task_id, repo_url, repo_name, output_dir, repo_path=repo_path)

    async with _tasks_lock:
        _tasks[task_id] = ctx

    # Start the pipeline in background
    asyncio.create_task(run_pipeline(ctx, opts))

    return ctx


async def create_task_from_zip(zip_path: str, opts: dict) -> TaskContext:
    """Create and register a new task from a ZIP file."""
    task_id = str(uuid.uuid4())[:8]
    output_dir = Path("/tmp") / "runanything" / task_id
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Extract repo name from zip filename
        zip_filename = Path(zip_path).stem

        # Remove common suffixes like -master, -main, -develop
        if zip_filename.endswith(("-master", "-main", "-develop", "-release")):
            parts = zip_filename.rsplit("-", 1)
            repo_name = parts[0] if len(parts) > 1 else zip_filename
        else:
            repo_name = zip_filename

        # Sanitize repo name - remove problematic characters
        repo_name = re.sub(r"[^\w\-]", "", repo_name)
        repo_name = repo_name.replace(" ", "-")

        if not repo_name:
            repo_name = "uploaded-repo"

        ctx = TaskContext(task_id, zip_path, repo_name, output_dir, repo_path=zip_path)

        async with _tasks_lock:
            _tasks[task_id] = ctx

        # Start the pipeline with zip mode
        opts_with_zip = {**opts, "is_zip_upload": True}
        asyncio.create_task(run_pipeline(ctx, opts_with_zip))

        return ctx
    except Exception as e:
        raise ValueError(f"Failed to process ZIP file: {str(e)}")


def _normalize_repo(url_or_name: str) -> str:
    """Normalize GitHub URL or owner/repo to just owner/repo."""
    url = url_or_name.strip().rstrip("/")
    # Already owner/repo format
    if "/" in url and not url.startswith("http"):
        parts = url.split("/")
        if len(parts) == 2:
            return url
        # Could be a full URL
    # Handle https://github.com/owner/repo
    if "github.com" in url:
        parts = url.rstrip("/").split("/")
        # Filter out empty parts and 'github.com'
        filtered = [p for p in parts if p and p != "github.com"]
        if len(filtered) >= 2:
            return f"{filtered[-2]}/{filtered[-1]}"
    # Handle git@github.com:owner/repo.git
    if "github.com" in url and ":" in url:
        match = re.search(r"github\.com[/:]([^/]+)/([^/]+?)(?:\.git)?$", url)
        if match:
            return f"{match.group(1)}/{match.group(2)}"
    # Already owner/repo
    if "/" in url:
        return url
    raise ValueError(f"Invalid repository: {url_or_name}")


async def get_task(task_id: str) -> Optional[TaskContext]:
    async with _tasks_lock:
        return _tasks.get(task_id)


async def cancel_task(task_id: str) -> bool:
    # For now, just mark as cancelled
    async with _tasks_lock:
        if task_id in _tasks:
            _tasks[task_id].status = TaskStatus.CANCELLED
            return True
    return False
