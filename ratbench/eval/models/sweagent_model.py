#!/usr/bin/env python3
"""SWE-agent Model for Repository Analysis and Testing."""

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
from rat.utils.language_detector import detect_language
from ratbench.eval.common.base_model import BaseEvalModel
from ratbench.eval.common.utils import TimeoutException
from ratbench.eval.evaluator import evaluate_container
from ratbench.eval.models.sweagent_wrapper import SWEAgentWrapper


class SWEAgentModel(BaseEvalModel):
    """
    SWE-agent Model for Repository Analysis and Testing

    This model uses SWE-agent for environment configuration instead of
    SetupAgent + CodeAgent, but reuses the existing test infrastructure
    for fair comparison.
    """

    llm: str
    num_turn: int
    save_mode: str
    swe_agent_cost_limit: float

    @weave.op
    def predict(self, full_name: str) -> dict:
        """
        Process a single repository and return its status.

        Args:
            repo: Repository info {"full_name": "...", "clone_url": "...", ...}

        Returns:
            {"status": "success" | "error" | "timeout", "language": "..."}
        """
        start_time = time.time()
        detected_language = "unknown"

        print(f"\n{'=' * 60}")
        print(f"[SWE-agent] Processing: {full_name}")
        print(f"{'=' * 60}")

        code_environment = None
        try:
            try:
                # Step 1: Remove dangling images
                print("🧹 Cleaning up dangling images...")
                self._check_timeout(start_time, "cleanup")
                subprocess.run(
                    'docker rmi $(docker images --filter "dangling=true" -q) > /dev/null 2>&1',
                    shell=True,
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
                    has_issue=False,
                    use_repo_dockerfile=True,
                )

                # Step 4: Detect language (fast, no LLM)
                print("🔍 Detecting repository language...")
                self._check_timeout(start_time, "detect language")
                repo_path = Path(self.root_path) / "input" / "repo" / full_name
                detected_language = detect_language(
                    full_name=full_name,
                    project_path=repo_path,
                    prefer_github_api=True,
                )
                print(f"   Detected language: {detected_language}")

                # Step 5: Run SWE-agent for environment setup (keep container running)
                print("🤖 Running SWE-agent for environment setup...")
                self._check_timeout(start_time, "run SWE-agent")

                swe_wrapper = SWEAgentWrapper(
                    full_name=full_name,
                    root_path=self.root_path,
                    llm_name=self.llm,
                    max_turns=self.num_turn,
                    timeout=self.timeout
                    - int(time.time() - start_time),  # Remaining time
                    per_instance_cost_limit=self.swe_agent_cost_limit,
                )

                # Run SWE-agent and keep container running
                swe_result = swe_wrapper.run(
                    language=detected_language, keep_container=True
                )

                # Get environment object
                swe_env = swe_result.get("env")
                if not swe_env:
                    print("❌ Failed to obtain SWE-agent environment object")
                    return {
                        "status": "error",
                        "root_path": self.root_path,
                        "full_name": full_name,
                        "language": detected_language,
                    }

                # Save SWE-agent results
                output_dir = f"{self.root_path}/output/{full_name}"
                swe_result_path = f"{output_dir}/sweagent_result.json"
                # Remove non-serializable objects
                swe_result_to_save = {
                    k: v for k, v in swe_result.items() if k not in ["env", "runner"]
                }
                with open(swe_result_path, "w", encoding="utf-8") as f:
                    json.dump(swe_result_to_save, f, ensure_ascii=False, indent=2)

                # Extract statistics
                swe_stats = swe_wrapper.extract_statistics(swe_result)
                print(f"\n📊 SWE-agent stats:")
                print(f"   - Success: {swe_stats['success']}")
                print(f"   - Execution time: {swe_stats['execution_time']:.2f}s")
                print(f"   - Actions: {swe_stats['num_actions']}")
                print(f"   - Estimated cost: ${swe_stats['cost_estimate']:.4f}")

                if not swe_result["success"]:
                    print("⚠️  SWE-agent did not complete setup successfully")
                    # Continue with tests even if SWE-agent setup fails

                # Step 6: Run post-hoc evaluation via DockerExecutor
                print("\n📊 Running post-hoc evaluation...")
                self._check_timeout(start_time, "evaluation")

                try:
                    container_name = swe_env.deployment.container_name
                except Exception:
                    container_name = None

                if container_name:
                    executor = DockerExecutor()
                    evaluate_container(
                        executor,
                        container_name,
                        self.root_path,
                        full_name,
                        detected_language,
                    )
                else:
                    print(
                        "   ⚠️  Could not get container name from SWE-agent env; skipping eval"
                    )

                # Step 7: Stop container
                print("\n🛑 Stopping SWE-agent container...")
                try:
                    swe_env.close()
                except Exception as e:
                    print(f"   ⚠️  Failed to close container: {e}")

                # Done
                execution_time = round(time.time() - start_time, 2)
                print(f"✅ Completed. Total time: {execution_time}s")

                return {
                    "status": "success",
                    "root_path": self.root_path,
                    "full_name": full_name,
                    "language": detected_language,
                    "swe_agent_stats": swe_stats,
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
                import traceback

                traceback.print_exc()
                return {
                    "status": "error",
                    "root_path": self.root_path,
                    "full_name": full_name,
                    "language": detected_language,
                }

            finally:
                # Ensure cleanup of the current task container
                if code_environment and code_environment.container:
                    try:
                        print("🧹 Cleaning up current task container...")
                        code_environment.stop_container()
                    except Exception as cleanup_error:
                        print(f"⚠️  Failed to clean up container: {cleanup_error}")

        except KeyboardInterrupt:
            print("\n\n⚠️  Interrupted; cleaning up...")
            if code_environment and code_environment.container:
                try:
                    code_environment.stop_container()
                except:
                    pass
            raise

        finally:
            # Compute duration
            execution_time = round(time.time() - start_time, 2)
            print(f"⏱️  Total time: {execution_time}s")
