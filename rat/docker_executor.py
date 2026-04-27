"""Lightweight Docker execution layer using subprocess.

Replaces the pexpect-based Env.Session with a stateless execution model:
each command is an independent ``docker exec <container_id> bash -c "..."``
call via ``subprocess.run()``.
"""

import logging
import subprocess
import time
import uuid

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_MAX_OUTPUT = 6000  # characters kept from head + tail when truncating


def _truncate_output(output: str, command: str, max_chars: int = _MAX_OUTPUT) -> str:
    """Truncate long output, preserving head and tail with an indicator."""
    if len(output) <= max_chars:
        return output

    half = max_chars // 2
    return (
        f"Running `{command}`...\n"
        f"The output is too long, showing first and last {half} characters.\n"
        + output[:half]
        + "\n...[Truncated]...\n"
        + output[-half:]
    )


def _strip_ansi(text: str) -> str:
    """Remove common ANSI escape sequences."""
    import re

    return re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", text)


# ---------------------------------------------------------------------------
# DockerExecutor
# ---------------------------------------------------------------------------


class DockerExecutor:
    """Stateless Docker command executor.

    Public API:
        - ``create_container(image, volume_mounts) -> str``
        - ``execute(command, timeout) -> (output, returncode)``
        - ``stop_container(container_id)``
    """

    def __init__(self) -> None:
        self._container_id: str | None = None
        self._log: list[dict] = []

    # ------------------------------------------------------------------
    # Container lifecycle
    # ------------------------------------------------------------------

    def create_container(
        self,
        image: str,
        volume_mounts: dict[str, str] | None = None,
        env: dict[str, str] | None = None,
        name: str | None = None,
        working_dir: str = "/repo",
    ) -> str:
        """Create and start a Docker container.

        Args:
            image: Docker image tag (e.g. ``"python:3.11"``).
            volume_mounts: Mapping of ``{host_path: container_path}``.
            env: Extra environment variables inside the container.
            name: Optional container name. Auto-generated if not given.
            working_dir: Default working directory inside the container.

        Returns:
            The container ID string.
        """
        container_name = name or f"rat_exec_{uuid.uuid4().hex[:8]}"

        # Remove any previous container with the same name.
        subprocess.run(
            ["docker", "rm", "-f", container_name],
            capture_output=True,
            timeout=30,
        )

        cmd = [
            "docker",
            "run",
            "-d",
            "--name",
            container_name,
            "-w",
            working_dir,
        ]

        # Volume mounts.
        if volume_mounts:
            for host, container in volume_mounts.items():
                cmd.extend(["-v", f"{host}:{container}"])

        # Environment variables.
        if env:
            for k, v in env.items():
                cmd.extend(["-e", f"{k}={v}"])

        cmd.append(image)
        cmd.extend(["tail", "-f", "/dev/null"])  # keep container alive

        logger.info("Creating container: %s", " ".join(cmd))
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if result.returncode != 0:
            raise RuntimeError(
                f"Failed to create container (rc={result.returncode}): {result.stderr}"
            )

        self._container_id = result.stdout.strip()
        logger.info("Container created: %s", self._container_id)
        return self._container_id

    def stop_container(self, container_id: str | None = None) -> None:
        """Stop and remove a container."""
        cid = container_id or self._container_id
        if not cid:
            logger.warning("No container to stop")
            return

        subprocess.run(["docker", "stop", cid], capture_output=True, timeout=60)
        subprocess.run(["docker", "rm", cid], capture_output=True, timeout=60)
        logger.info("Container stopped and removed: %s", cid)

        if self._container_id == cid:
            self._container_id = None

    # ------------------------------------------------------------------
    # Command execution
    # ------------------------------------------------------------------

    def execute(
        self,
        command: str,
        timeout: int = 300,
        container_id: str | None = None,
        working_dir: str | None = None,
    ) -> tuple[str, int]:
        """Execute a shell command inside the container via ``docker exec``.

        Args:
            command: Shell command to run.
            timeout: Seconds before killing the command.
            container_id: Override container (uses the one from
                ``create_container`` if not given).
            working_dir: Override working directory for this command.

        Returns:
            ``(output, returncode)`` — output is stdout+stderr combined.
        """
        cid = container_id or self._container_id
        if not cid:
            return "Error: no container available", 1

        # Build the docker exec command.
        cmd = ["docker", "exec"]
        if working_dir:
            cmd.extend(["-w", working_dir])
        cmd.extend([cid, "bash", "-c", command])

        start = time.time()
        logger.info("Executing: %s", command)

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            elapsed = time.time() - start
            msg = (
                f"Command timed out after {timeout}s (elapsed {elapsed:.1f}s):\n"
                f"  {command}"
            )
            logger.warning(msg)
            self._log.append(
                {
                    "command": command,
                    "returncode": -1,
                    "time": elapsed,
                    "error": "timeout",
                }
            )
            return _truncate_output(msg, command), -1

        elapsed = time.time() - start
        output = (result.stdout + result.stderr).strip()
        output = _strip_ansi(output)
        output = _truncate_output(output, command)

        logger.info(
            "Command finished (rc=%d, %.1fs): %s",
            result.returncode,
            elapsed,
            command[:80],
        )
        self._log.append(
            {
                "command": command,
                "returncode": result.returncode,
                "time": elapsed,
            }
        )
        return output, result.returncode

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------

    @property
    def container_id(self) -> str | None:
        return self._container_id

    @property
    def execution_log(self) -> list[dict]:
        """Return a copy of all executed commands and their results."""
        return list(self._log)
