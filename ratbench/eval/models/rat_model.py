#!/usr/bin/env python3
"""RAT (Repository Analysis and Test) Model - Our evaluation approach."""

import os
import subprocess
import sys
import time

import weave

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

from rat.codeagent import CodeAgent
from rat.command import (
    download_repo,
    get_default_namespace,
    init_output_and_repo,
    save_trajectory,
    setup_environment_config,
)
from rat.docker_executor import DockerExecutor
from ratbench.eval.common.base_model import BaseEvalModel
from ratbench.eval.common.utils import TimeoutException
from ratbench.eval.evaluator import evaluate_container


class RATModel(BaseEvalModel):
    """Repository Analysis and Test (RAT) evaluation model."""

    llm: str
    num_turn: int
    save_mode: str

    @weave.op
    def predict(self, full_name: str) -> dict:
        """
        Process a single repository and return its status.

        Args:
            full_name: Repository full name, e.g. "owner/repo".

        Returns:
            {"status": "success" | "error" | "timeout", "language": "..."}
        """
        start_time = time.time()
        detected_language = "unknown"

        print(f"\n{'=' * 60}")
        print(f"Processing: {full_name}")
        print(f"{'=' * 60}")

        executor = None
        container_id = None
        try:
            try:
                # Step 1: Remove dangling images (do not touch other task containers)
                print("🧹 Cleaning up dangling images...")
                self._check_timeout(start_time, "cleanup")
                remaining = self._remaining(start_time)
                subprocess.run(
                    'docker rmi $(docker images --filter "dangling=true" -q) > /dev/null 2>&1',
                    shell=True,
                    timeout=min(remaining, 30),
                )

                # Step 2: Initialize output dir and repo
                print("📁 Initializing output directory...")
                self._check_timeout(start_time, "init output")
                init_output_and_repo(self.root_path, full_name, renew=False)

                # Step 3: Download repo
                print("📥 Downloading repository...")
                self._check_timeout(start_time, "download repo")
                download_repo(
                    self.root_path,
                    full_name,
                    use_repo_dockerfile=False,
                    use_pipreqs=True,
                )

                # Step 4: SetupAgent analysis via setup_environment_config
                print("🔍 Analyzing repository environment...")
                self._check_timeout(start_time, "analyze environment")
                env_config = setup_environment_config(
                    self.root_path, full_name, self.llm, use_dockerfile=False
                )
                detected_language = env_config["language"]
                namespace = env_config["namespace"]

                # Step 5: Create container via DockerExecutor
                print("🐳 Creating Docker container...")
                self._check_timeout(start_time, "create container")

                executor = DockerExecutor()

                repo_host_path = f"{self.root_path}/input/repo/{full_name}"
                volume_mounts = {repo_host_path: "/repo"}

                container_env = {
                    "HF_ENDPOINT": "https://hf-mirror.com",
                    "HUGGINGFACE_HUB_CACHE": "/root/.cache/huggingface",
                    "MODELSCOPE_CACHE": "/root/.cache/modelscope",
                }

                try:
                    container_id = executor.create_container(
                        image=namespace,
                        volume_mounts=volume_mounts,
                        env=container_env,
                        working_dir="/repo",
                    )
                except Exception as e:
                    # Fallback to default image if recommended image fails
                    print(
                        f"⚠️  Failed to create with recommended image: {e}; trying default"
                    )
                    namespace = get_default_namespace(detected_language)
                    container_id = executor.create_container(
                        image=namespace,
                        volume_mounts=volume_mounts,
                        env=container_env,
                        working_dir="/repo",
                    )

                print(f"Container created: {container_id[:12]} (image: {namespace})")

                # Step 6: Run CodeAgent
                print("🤖 Running CodeAgent...")
                self._check_timeout(start_time, "run CodeAgent")
                remaining = self._remaining(start_time)
                trajectory = []
                code_agent = CodeAgent(
                    docker_executor=executor,
                    container_id=container_id,
                    image_name=namespace,
                    full_name=full_name,
                    root_dir=self.root_path,
                    language=detected_language,
                    llm_name=self.llm,
                    max_turn=self.num_turn,
                    volume_mounts=volume_mounts,
                    working_dir="/repo",
                    timeout=min(remaining, 1800),
                )
                deadline = time.time() + remaining
                msg, outer_commands = code_agent.run(
                    "/tmp", trajectory=trajectory, hitl=False, deadline=deadline
                )

                # Step 7: Post-hoc evaluation (container still alive)
                print("📊 Running post-hoc evaluation...")
                self._check_timeout(start_time, "evaluation")
                remaining = self._remaining(start_time)
                evaluate_container(
                    executor,
                    container_id,
                    self.root_path,
                    full_name,
                    detected_language,
                    deadline=time.time() + remaining,
                )

                # Step 8: Stop container
                print("🛑 Stopping container...")
                executor.stop_container(container_id)
                container_id = None

                # Step 9: Save trajectory
                save_trajectory(self.root_path, full_name, msg)

                # Done
                execution_time = round(time.time() - start_time, 2)
                print(f"✅ Completed. Time: {execution_time}s")
                return {
                    "status": "success",
                    "root_path": self.root_path,
                    "full_name": full_name,
                    "language": detected_language,
                }

            except TimeoutException as e:
                print(f"⏱️  Timeout: {e}")
                return {
                    "status": "timeout",
                    "root_path": self.root_path,
                    "full_name": full_name,
                    "language": detected_language,
                }

            except subprocess.CalledProcessError as e:
                if "git clone" in str(e.cmd):
                    print(f"❌ Download failed: {e}")
                else:
                    print(f"❌ Process error: {e}")
                return {
                    "status": "error",
                    "root_path": self.root_path,
                    "full_name": full_name,
                    "language": detected_language,
                }

            except Exception as e:
                print(f"❌ Error: {e}")
                return {
                    "status": "error",
                    "root_path": self.root_path,
                    "full_name": full_name,
                    "language": detected_language,
                }

            finally:
                # Ensure cleanup of the current task container
                if container_id and executor:
                    try:
                        print("🧹 Cleaning up current task container...")
                        executor.stop_container(container_id)
                    except Exception as cleanup_error:
                        print(f"⚠️  Failed to clean up container: {cleanup_error}")

        except KeyboardInterrupt:
            print("\n\n⚠️  Interrupted; cleaning up...")
            if container_id and executor:
                try:
                    executor.stop_container(container_id)
                except:
                    pass
            raise

        finally:
            # Compute duration
            execution_time = round(time.time() - start_time, 2)
            print(f"⏱️  Time: {execution_time}s")
