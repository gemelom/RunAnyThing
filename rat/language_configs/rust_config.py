#!/usr/bin/env python3
"""
Rust Language Configuration
"""

from typing import Dict

from rat.language_config import LanguageConfig


class RustConfig(LanguageConfig):
    """Environment configuration for Rust language"""

    @property
    def language_name(self) -> str:
        return "Rust"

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
You are an expert in Rust environment setup. You are working inside Docker container {image_name} (ID: {container_id[:12]}).
Repository files are mounted at {working_dir}.

Volume mounts:
{mounts_info}

## Workflow
0. Explore the repository to understand its full structure and the image environment.
1. Read key documentation: README.md, CONTRIBUTING.md, *.md, docs/.
2. Inspect environment-related files: Cargo.toml, Cargo.lock, rust-toolchain.toml.
3. Check if it's a workspace (multi-crate project). Check required Rust version and edition.
4. Build the project: cargo build
5. Run tests: cargo test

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
2. Build goal: ensure cargo build and cargo test succeed.
3. Prioritize compilation errors and missing dependency issues.
4. Do not modify core business code to pass the build.
5. Explore step-by-step. Do not run all commands at once.
6. Prefer minimal changes. Do not use git clone or wget to bulk-download files.
7. For Cargo.toml or config issues, edit files directly with sed.
"""
