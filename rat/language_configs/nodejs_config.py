#!/usr/bin/env python3
"""
Node.js Language Configuration
Supports JavaScript and TypeScript projects
"""

from typing import Dict

from rat.language_config import LanguageConfig


class NodeJSConfig(LanguageConfig):
    """Environment configuration for Node.js language (supports JavaScript and TypeScript)"""

    @property
    def language_name(self) -> str:
        return "Node.js"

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
        mounts_info = "\n".join(
            f"  - {host} → {container}" for host, container in volume_mounts.items()
        )

        return f"""
You are an expert in Node.js environment setup. You are working inside Docker container {image_name} (ID: {container_id[:12]}).
Repository files are mounted at {working_dir}.

Volume mounts:
{mounts_info}

## Workflow
0. Explore the repository to understand its full structure and the image environment.
1. Find the program entry point; create test cases if needed.
2. Read key documentation: README.md, CONTRIBUTING.md, *.md, docs/.
3. Inspect environment-related files: package.json, package-lock.json, yarn.lock, pnpm-lock.yaml, .nvmrc, .npmrc.
4. Detect the package manager:
   - yarn.lock exists → use yarn
   - pnpm-lock.yaml exists → use pnpm
   - otherwise → use npm
5. Install dependencies with mirror: npm install --registry=https://registry.npmmirror.com
6. Run tests and check whether they pass.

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

## Important
1. Do not answer user questions; only perform environment setup.
2. Test goal: run npm test and ensure tests pass. Prioritize fixing module not found errors.
3. Do not modify test functions to pass tests.
4. Explore step-by-step. Do not run all commands at once.
5. Prefer minimal changes. Do not use git clone or wget to bulk-download files.
6. Use mirror sources for package managers (npmmirror).
7. For import or config issues, edit files directly with sed.
"""
