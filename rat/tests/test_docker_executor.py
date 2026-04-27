"""Tests for DockerExecutor.

NOTE: These tests require Docker to be running. They create real containers
(python:3.11-slim) and clean them up afterwards.
"""

import subprocess
import time

import pytest

from rat.docker_executor import DockerExecutor, _strip_ansi, _truncate_output

# ---------------------------------------------------------------------------
# Unit tests (no Docker needed)
# ---------------------------------------------------------------------------


class TestTruncateOutput:
    def test_short_output_unchanged(self):
        assert _truncate_output("hello", "cmd") == "hello"

    def test_long_output_truncated(self):
        long_text = "x" * 20_000
        result = _truncate_output(long_text, "my-cmd")
        assert "...[Truncated]..." in result
        assert "my-cmd" in result
        assert len(result) < len(long_text)


class TestStripAnsi:
    def test_removes_color_codes(self):
        text = "\x1b[32mgreen\x1b[0m"
        assert _strip_ansi(text) == "green"

    def test_no_ansi(self):
        assert _strip_ansi("plain") == "plain"


class TestExecutorWithoutContainer:
    def test_execute_no_container(self):
        ex = DockerExecutor()
        output, rc = ex.execute("echo hi")
        assert rc == 1
        assert "no container" in output.lower()

    def test_stop_no_container(self):
        ex = DockerExecutor()
        ex.stop_container()  # should not raise

    def test_container_id_none(self):
        ex = DockerExecutor()
        assert ex.container_id is None

    def test_execution_log_empty(self):
        ex = DockerExecutor()
        assert ex.execution_log == []


# ---------------------------------------------------------------------------
# Integration tests (need Docker)
# ---------------------------------------------------------------------------

IMAGE = "python:3.11-slim"


def _docker_available() -> bool:
    try:
        subprocess.run(["docker", "info"], capture_output=True, timeout=10, check=True)
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _docker_available(), reason="Docker not available")


@pytest.fixture
def executor():
    ex = DockerExecutor()
    cid = ex.create_container(image=IMAGE, name="rat_test_executor")
    yield ex
    ex.stop_container(cid)


class TestContainerLifecycle:
    def test_create_returns_id(self, executor):
        assert executor.container_id is not None
        assert len(executor.container_id) >= 12

    def test_stop_removes_container(self, executor):
        cid = executor.container_id
        executor.stop_container()
        assert executor.container_id is None
        result = subprocess.run(
            ["docker", "inspect", cid], capture_output=True, text=True
        )
        assert result.returncode != 0  # container gone


class TestExecute:
    def test_simple_command(self, executor):
        output, rc = executor.execute("echo hello world")
        assert rc == 0
        assert "hello world" in output

    def test_failed_command(self, executor):
        output, rc = executor.execute("exit 42")
        assert rc == 42

    def test_command_timeout(self, executor):
        output, rc = executor.execute("sleep 60", timeout=2)
        assert rc == -1
        assert "timed out" in output.lower()

    def test_multiline_output(self, executor):
        output, rc = executor.execute("echo line1 && echo line2 && echo line3")
        assert rc == 0
        assert "line1" in output
        assert "line2" in output
        assert "line3" in output

    def test_stderr_captured(self, executor):
        output, rc = executor.execute("echo err >&2")
        assert rc == 0
        assert "err" in output

    def test_working_dir(self, executor):
        output, rc = executor.execute("pwd", working_dir="/tmp")
        assert rc == 0
        assert "/tmp" in output

    def test_execution_log(self, executor):
        executor.execute("echo a")
        executor.execute("echo b")
        log = executor.execution_log
        assert len(log) == 2
        assert log[0]["command"] == "echo a"
        assert log[1]["command"] == "echo b"
        assert log[0]["returncode"] == 0


class TestVolumeMounts:
    def test_mount_host_dir(self, tmp_path):
        # Write a file on the host.
        (tmp_path / "hello.txt").write_text("from host")

        ex = DockerExecutor()
        cid = ex.create_container(
            image=IMAGE,
            volume_mounts={str(tmp_path): "/mnt/test"},
            name="rat_test_volumes",
        )
        try:
            output, rc = ex.execute("cat /mnt/test/hello.txt")
            assert rc == 0
            assert "from host" in output
        finally:
            ex.stop_container(cid)
