#!/usr/bin/env python3
"""Claude Code baseline model for evaluation."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import weave

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

from rat.command import download_repo, init_output_and_repo
from rat.docker_executor import DockerExecutor
from ratbench.eval.common.base_model import BaseEvalModel
from ratbench.eval.common.utils import TimeoutException
from ratbench.eval.evaluator import evaluate_container


class ClaudeCodeModel(BaseEvalModel):
    """Minimal Claude Code baseline.

    Current scope:
    - Python repositories only
    - Runs Claude Code directly on the checked out repo
    - Reuses the existing pytest runners for scoring
    """

    num_turn: int
    claude_binary: str = "claude"
    system_prompt_path: str = ""

    def _build_prompt(self, full_name: str, repo_path: str, image_name: str) -> str:
        prompt_suffix = f"""
Repository: {full_name}
Local path: {repo_path}
Required Docker image tag: {image_name}

Goal:
Directly create a local Docker image with the exact tag `{image_name}`, then make pytest collection and pytest execution succeed as much as possible when executed in a container created from that image.

Rules:
- Work only inside this repository.
- Do not read or modify the evaluation harness outside this repository.
- You may install dependencies, edit configuration, and make small compatibility fixes.
- You may create or modify a Dockerfile, entrypoint, helper scripts, or related config, but the required outcome is the Docker image itself, not just repository changes.
- You may use `docker build`, `docker run`, and other Docker commands to validate your changes.
- Prefer minimal changes that improve containerized environment setup and test execution.
- Ensure the final image can start a container where the repository is mounted at `/repo`, the working directory can be `/repo`, and Python-based pytest commands can run from that directory.
- Before finishing, make sure `docker image inspect {image_name}` succeeds on the local machine.

Important:
You possess full permissions; you should complete the task to the best of your ability without pausing to solicit user input or request additional permissions.
""".strip()

        default_prompt = f"""
You are evaluating Claude Code as a containerized repository environment setup baseline.

{prompt_suffix}
""".strip()

        if not self.system_prompt_path:
            return default_prompt

        prompt_path = Path(self.system_prompt_path)
        if not prompt_path.is_file():
            raise FileNotFoundError(
                f"Claude system prompt file not found: {self.system_prompt_path}"
            )
        custom_prompt = prompt_path.read_text(encoding="utf-8").strip()
        return f"{custom_prompt}\n\n{prompt_suffix}".strip()

    def _run_claude(
        self, full_name: str, repo_path: str, output_dir: str, image_name: str
    ) -> dict:
        prompt = self._build_prompt(full_name, repo_path, image_name)
        cmd = [
            self.claude_binary,
            "-p",
            prompt,
            "--max-turns",
            "30",
            "--dangerously-skip-permissions",
        ]

        print(f"🤖 Running Claude Code: {' '.join(cmd)}")
        result = subprocess.run(
            cmd,
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=self.timeout,
        )

        claude_result = {
            "command": cmd,
            "cwd": repo_path,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }

        result_path = os.path.join(output_dir, "claude_code_result.json")
        with open(result_path, "w", encoding="utf-8") as f:
            json.dump(claude_result, f, ensure_ascii=False, indent=2)

        return claude_result

    def _ensure_repo_image_exists(self, image_name: str, output_dir: str) -> None:
        print(f"🐳 Checking Docker image: {image_name}")
        inspect_cmd = ["docker", "image", "inspect", image_name]
        result = subprocess.run(
            inspect_cmd,
            capture_output=True,
            text=True,
            timeout=min(60, self.timeout),
        )

        inspect_result = {
            "command": inspect_cmd,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
        inspect_result_path = os.path.join(
            output_dir, "docker_image_inspect_result.json"
        )
        with open(inspect_result_path, "w", encoding="utf-8") as f:
            json.dump(inspect_result, f, ensure_ascii=False, indent=2)

        if result.returncode != 0:
            raise RuntimeError(
                f"Claude Code did not produce the required Docker image `{image_name}`: "
                f"{result.stderr[:1000]}"
            )

    def _run_evaluation_in_container(
        self,
        output_dir: str,
        container_name: str,
        image_name: str,
    ) -> None:
        """Run post-hoc evaluation using DockerExecutor + evaluate_container."""

        subprocess.run(
            f"docker rm -f {container_name} > /dev/null 2>&1",
            shell=True,
            check=False,
        )

        executor = DockerExecutor()
        eval_container_id = executor.create_container(
            image=image_name,
            working_dir="/repo",
        )
        print(f"🧪 Evaluation container: {eval_container_id[:12]}")

        evaluate_container(
            executor,
            eval_container_id,
            self.root_path,
            self._full_name,
            "python",
        )
        executor.stop_container(eval_container_id)

    @weave.op
    def predict(self, full_name: str) -> dict:
        start_time = time.time()
        output_dir = os.path.join(self.root_path, "output", full_name)
        repo_path = os.path.join(self.root_path, "input", "repo", full_name)
        image_name = f"claudecode-eval-{full_name.lower().replace('/', '-')}"
        container_name = f"{image_name}-test"

        print(f"\n{'=' * 60}")
        print(f"[Claude Code] Processing: {full_name}")
        print(f"{'=' * 60}")

        try:
            try:
                self._check_timeout(start_time, "init output")
                init_output_and_repo(self.root_path, full_name, renew=True)

                self._check_timeout(start_time, "download repo")
                download_repo(
                    self.root_path,
                    full_name,
                    has_issue=False,
                    use_repo_dockerfile=True,
                )

                claude_result = self._run_claude(
                    full_name, repo_path, output_dir, image_name
                )

                self._ensure_repo_image_exists(image_name, output_dir)

                self._full_name = full_name
                self._run_evaluation_in_container(
                    output_dir, container_name, image_name
                )

                execution_time = round(time.time() - start_time, 2)
                print(f"✅ Completed. Time: {execution_time}s")
                return {
                    "status": "success",
                    "root_path": self.root_path,
                    "full_name": full_name,
                    "language": "python",
                    "claude_code_returncode": claude_result["returncode"],
                    "image_name": image_name,
                }

            except TimeoutException as e:
                print(f"⏱️  Timeout: {e}")
                return {
                    "status": "timeout",
                    "root_path": self.root_path,
                    "full_name": full_name,
                    "language": "python",
                }

            except subprocess.TimeoutExpired as e:
                print(f"⏱️  Subprocess timeout: {e}")
                return {
                    "status": "timeout",
                    "root_path": self.root_path,
                    "full_name": full_name,
                    "language": "python",
                }

            except Exception as e:
                print(f"❌ Error: {e}")
                return {
                    "status": "error",
                    "root_path": self.root_path,
                    "full_name": full_name,
                    "language": "python",
                    "error": str(e),
                }

        finally:
            subprocess.run(
                f"docker rm -f {container_name} > /dev/null 2>&1",
                shell=True,
                check=False,
            )
            subprocess.run(
                f"docker rmi {image_name} > /dev/null 2>&1",
                shell=True,
                check=False,
            )
            execution_time = round(time.time() - start_time, 2)
            print(f"⏱️  Time: {execution_time}s")
