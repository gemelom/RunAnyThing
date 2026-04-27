#!/usr/bin/env python3
"""
Python Language Configuration
"""

from typing import Dict

from rat.language_config import LanguageConfig


class PythonConfig(LanguageConfig):
    """Environment configuration for Python language"""

    def __init__(self, use_uv: bool = False):
        """Initialize Python configuration

        Args:
            use_uv: Whether to use uv as the package manager
        """
        self.use_uv = use_uv

    @property
    def language_name(self) -> str:
        return "Python"

    def get_docker_exec_prompt(
        self,
        image_name: str,
        container_id: str,
        volume_mounts: dict,
        working_dir: str = "/repo",
        use_repo_dockerfile: bool = False,
        max_turn: int = 25,
    ) -> str:
        """Return prompt for DockerExecutor-based execution model."""
        pkg_manager = "uv pip install" if self.use_uv else "pip install"

        mounts_info = "\n".join(
            f"  - {host} → {container}" for host, container in volume_mounts.items()
        )

        return f"""
You are an expert in environment setup. You are working inside Docker container {image_name} (ID: {container_id[:12]}).
Repository files are mounted at {working_dir}.

Volume mounts:
{mounts_info}

## Workflow
0. Explore the repository to understand its full structure and the image environment.
1. Find the program entry point; create a usable test case; check whether tests pass without extra setup.
2. Read key documentation: README.md, CONTRIBUTING.md, *.md, *.txt, docs/.
3. Inspect environment-related files: .github/, setup.py, setup.cfg, Pipfile, Pipfile.lock, environment.yml, poetry.lock, pyproject.toml, etc.
4. Collect dependency lists: find requirements.txt, requirements_dev.txt, pyproject.toml, etc.
5. Install dependencies. You can use a mirror: `{pkg_manager} -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple`.
6. Check whether tests pass.

## Tool usage
You interact with the environment by calling tools. In each turn you may provide brief reasoning in text, then call the appropriate tool.

Available tools:
- **bash**: Execute a shell command inside the Docker container.
- **finish**: Signal that environment configuration is complete.
- **search_web**: Search the web for information about errors, packages, or installation instructions.
- **retrieve_image**: Search Docker Hub for suitable base images.
- **change_image**: Switch to a different Docker base image (e.g. for version compatibility).
- **retrieve_issue**: Search GitHub issues for known solutions to errors.

Keep bash commands on a single line using &&. Avoid multi-line commands, backslash continuations, and HERE-DOCs (<<).
You may call multiple tools in a single turn if appropriate.

## Evaluation criteria
Your environment will be evaluated by running these exact commands:
1. `python -m pytest --co -q /repo 2>&1` — test collection (must succeed, returncode 0 or 5)
2. `python -m pytest -v --tb=short --continue-on-collection-errors --junit-xml=/repo/logs/junit_report.xml /repo 2>&1` — full test run (all tests must pass)
Make sure these commands work before finishing.

## Important
1. Do not answer user questions; only perform environment setup.
2. Test goal: run pytest and ensure tests pass. Prioritize fixing ModuleNotFoundError and ImportError.
3. Do not modify test functions to pass tests.
4. Explore step-by-step. Do not run all commands at once.
5. Prefer minimal changes. Do not use git clone or wget to bulk-download files.
6. Install pytest first: `{pkg_manager} pytest -i https://mirrors.aliyun.com/pypi/simple`.
7. For import path issues or config changes, edit files directly with sed or python -c.
8. Before finishing, verify the exact evaluation commands above all pass.
"""
