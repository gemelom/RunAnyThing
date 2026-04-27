import argparse
import os
import shutil
import subprocess
import threading
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path

from rat.analyze import analyze_config_issues
from rat.codeagent import CodeAgent
from rat.command import (
    download_repo,
    init_output_and_repo,
    print_timing_summary,
    save_trajectory,
    setup_environment_config,
    stop_and_remove_container,
    timer,
)
from rat.docker_executor import DockerExecutor
from rat.run_summary import generate_run_memory_summary

# Global variable to store timing data
_task_timings = []


@contextmanager
def task_timer(task_name):
    start = time.time()
    print(f"Starting execution: {task_name}...")
    yield
    end = time.time()
    elapsed = end - start
    _task_timings.append((task_name, elapsed))


def _interactive_mode(executor, container_id, full_name):
    """Handle post-configuration interactive mode for browsing the container."""
    print("\n" + "=" * 80)
    print("Configuration completed!")
    print("\nOptions:")
    print("  1. browse  - Open interactive shell in the configured container")
    print("  2. keep    - Keep the image and stop the container")
    print("  3. discard - Stop and remove the container (default)")

    choice = (
        input("\nEnter your choice (browse/keep/discard) [discard]: ").strip().lower()
    )

    if choice == "browse":
        print(f"\nOpening interactive shell in container {container_id[:12]}...")

        try:
            result = subprocess.run(
                ["docker", "exec", "-it", container_id, "bash"], check=False
            )
            if result.returncode == 0:
                print("\nInteractive session closed")
            else:
                print(f"\nSession exited with code {result.returncode}")
        except Exception as e:
            print(f"Error: {e}")
            return

        keep_choice = input("\nKeep the image? (yes/no) [no]: ").strip().lower()
        if keep_choice == "yes":
            print(f"Container kept: {container_id[:12]}")
        executor.stop_container(container_id)

    elif choice == "keep":
        print(f"Container kept: {container_id[:12]}")
        executor.stop_container(container_id)

    else:
        # Default: discard
        executor.stop_container(container_id)


def _extract_zip_to_repo(zip_path: str, root_path: str, full_name: str) -> str:
    """Extract ZIP file contents into the repo directory."""
    repo_host_path = f"{root_path}/input/repo/{full_name}"
    os.makedirs(repo_host_path, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        zip_ref.extractall(repo_host_path)

    items = os.listdir(repo_host_path)
    if items and len(items) == 1:
        subdir = os.path.join(repo_host_path, items[0])
        if os.path.isdir(subdir):
            for item in os.listdir(subdir):
                src = os.path.join(subdir, item)
                dst = os.path.join(repo_host_path, item)
                shutil.move(src, dst)
            os.rmdir(subdir)

    return repo_host_path


def _build_full_name_from_zip(zip_path: str) -> str:
    repo_name = Path(zip_path).stem
    for suffix in ["-master", "-main", "-develop", "-release"]:
        if repo_name.endswith(suffix):
            repo_name = repo_name[: -len(suffix)]
            break

    repo_name = "".join(c if c.isalnum() or c in "-_" else "-" for c in repo_name)
    if not repo_name:
        repo_name = "uploaded-repo"
    return f"zip-upload/{repo_name}"


def main():
    parser = argparse.ArgumentParser(
        description="Run script with either a repository full name or a ZIP archive."
    )
    parser.add_argument(
        "--full_name",
        type=str,
        help="The full name of the repository (e.g., user/repo).",
    )
    parser.add_argument(
        "--zip_path",
        type=str,
        help="Path to a ZIP archive containing the repository.",
    )
    parser.add_argument("--root_path", type=str, help="Root path for operations")
    parser.add_argument(
        "--num_turn", type=int, default=25, help="Number of interaction turns"
    )
    parser.add_argument(
        "--llm", type=str, default="deepseek-chat", help="Base LLM model name"
    )
    parser.add_argument(
        "--save_mode",
        type=str,
        default="none",
        choices=["none", "dockerfile", "image"],
        help="Save mode: none-do not save (default), dockerfile-save Dockerfile and files, image-save as local image",
    )
    parser.add_argument(
        "--use-dockerfile",
        action="store_true",
        help="Use the repository's own Dockerfile (if exists) to build the image instead of a system-generated one",
    )
    parser.add_argument(
        "--custom-plan",
        action="store_true",
        help="Use custom plan mode; LLM will use or create a /repo/plan.md file to guide environment configuration",
    )
    parser.add_argument(
        "--use-uv",
        action="store_true",
        help="Use 'uv' as the Python package manager instead of pip/poetry",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Command execution timeout (seconds), default 300s (5 minutes)",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Enable interactive mode after configuration (browse/keep/discard)",
    )
    parser.add_argument(
        "--context-strategy",
        type=str,
        default="naive",
        choices=["naive", "extreme"],
        help="Context management strategy: naive-simple slicing, extreme-LLM extraction",
    )

    args = parser.parse_args()
    root_path = args.root_path
    if not os.path.isabs(root_path):
        root_path = os.path.abspath(root_path)
    if bool(args.full_name) == bool(args.zip_path):
        parser.error("Exactly one of --full_name or --zip_path must be provided")

    is_zip_upload = bool(args.zip_path)
    full_name = args.full_name or _build_full_name_from_zip(args.zip_path)
    llm_name = args.llm
    use_dockerfile = args.use_dockerfile
    use_uv = args.use_uv
    timeout = args.timeout

    print(f"Timeout config: Default command={timeout}s")

    phase_1_name = (
        "Phase 1: Initialize output and extract ZIP file"
        if is_zip_upload
        else "Phase 1: Initialize output and download repository"
    )
    with task_timer(phase_1_name):
        init_output_and_repo(root_path, full_name, renew=True)
        if is_zip_upload:
            print(f"Processing ZIP file: {args.zip_path}")
            print(f"Repository name: {full_name}")
            repo_path = _extract_zip_to_repo(args.zip_path, root_path, full_name)
            print(f"Extracted to: {repo_path}")
        else:
            download_repo(
                root_path, full_name, has_issue=True, use_repo_dockerfile=use_dockerfile
            )

    # Phase 2: SetupAgent analysis → get image recommendation
    with task_timer("Phase 2: SetupAgent starts configuration"):
        env_config = setup_environment_config(
            root_path, full_name, llm_name, use_dockerfile
        )
        language = env_config["language"]
        namespace = env_config["namespace"]  # e.g. "python:3.11"
        repo_dockerfile_path = env_config.get("primary_dockerfile", None)
        dockerfile_content = env_config.get("dockerfile_content", None)

    # Start the timer thread
    timer_thread = threading.Thread(target=timer)
    timer_thread.daemon = True
    timer_thread.start()

    # Phase 3: Create container via DockerExecutor
    with task_timer("Phase 3: Create container"):
        executor = DockerExecutor()

        # Build volume mounts: repo directory.
        repo_host_path = f"{root_path}/input/repo/{full_name}"

        volume_mounts = {
            repo_host_path: "/repo",
        }

        # Environment variables for mirror configuration.
        container_env = {
            "HF_ENDPOINT": "https://hf-mirror.com",
            "HUGGINGFACE_HUB_CACHE": "/root/.cache/huggingface",
            "MODELSCOPE_CACHE": "/root/.cache/modelscope",
        }

        container_id = executor.create_container(
            image=namespace,
            volume_mounts=volume_mounts,
            env=container_env,
            working_dir="/repo",
        )
        print(f"Container created: {container_id[:12]} (image: {namespace})")

    # Phase 4: Run CodeAgent with DockerExecutor
    trajectory = []
    with task_timer("Phase 4: Configuring environment"):
        code_agent = CodeAgent(
            docker_executor=executor,
            container_id=container_id,
            image_name=namespace,
            full_name=full_name,
            root_dir=root_path,
            language=language,
            llm_name=llm_name,
            max_turn=args.num_turn,
            use_color=True,
            use_repo_dockerfile=use_dockerfile,
            use_uv=use_uv,
            timeout=timeout,
            volume_mounts=volume_mounts,
            working_dir="/repo",
            container_env=container_env,
            context_strategy=args.context_strategy,
        )
        msg, outer_commands = code_agent.run("/tmp", trajectory=trajectory)

        # Only show interactive mode if interactive flag is set
        if args.interactive:
            _interactive_mode(executor, container_id, full_name)
        else:
            # Default: discard container
            executor.stop_container(container_id)

        save_trajectory(root_path, full_name, msg)

    # Phase 5: Analyze configuration issues
    with task_timer("Phase 5: Analyzing configuration issues"):
        print("\n" + "=" * 80)
        print("Analyzing issues during configuration...")
        analysis_result = analyze_config_issues(
            full_name, root_path, full_analysis=False
        )
        if analysis_result:
            print(analysis_result)
        else:
            print("Analysis failed or configuration file could not be read")

    # Phase 6: Generate memory summary
    with task_timer("Phase 6: Generating memory summary"):
        run_meta = {
            "full_name": full_name,
            "llm": llm_name,
            "language": language,
            "save_mode": args.save_mode,
            "use_repo_dockerfile": use_dockerfile,
            "use_uv": use_uv,
            "timeout": timeout,
        }
        summary = generate_run_memory_summary(
            full_name=full_name, root_path=root_path, run_meta=run_meta
        )
        output_dir = f"{root_path}/output/{full_name}"
        print(f"Memory summary saved to: {output_dir}/memory.md")
        print(f"Memory JSON saved to: {output_dir}/memory.json")


if __name__ == "__main__":
    try:
        stop_and_remove_container()
        subprocess.run(
            'docker rmi $(docker images --filter "dangling=true" -q) > /dev/null 2>&1',
            shell=True,
        )
    except:
        print("No dangling images")
    main()
    print_timing_summary(_task_timings)
