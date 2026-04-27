#!/usr/bin/env python3
"""
Java Language Configuration
"""

from typing import Dict

from rat.language_config import LanguageConfig


class JavaConfig(LanguageConfig):
    """Environment configuration for Java language"""

    def __init__(self, is_maven: bool = True, is_gradle: bool = False):
        """Initialize Java configuration

        Args:
            is_maven: Whether it's a Maven project (default True)
            is_gradle: Whether it's a Gradle project (default False)
        """
        self.is_maven = is_maven
        self.is_gradle = is_gradle

    @property
    def language_name(self) -> str:
        return "Java"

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
You are an expert in Java environment setup. You are working inside Docker container {image_name} (ID: {container_id[:12]}).
Repository files are mounted at {working_dir}.

Volume mounts:
{mounts_info}

## Workflow
0. Explore the repository to understand its full structure and the image environment.
1. Find the program entry point; identify the build system (Maven or Gradle).
2. Read key documentation: README.md, CONTRIBUTING.md, *.md, docs/.
3. Inspect environment-related files:
   - Maven: pom.xml, settings.xml, .mvn/
   - Gradle: build.gradle, build.gradle.kts, settings.gradle, gradle.properties, gradle/
4. Identify Java version from <java.version> / <maven.compiler.source> in pom.xml or sourceCompatibility in build.gradle.
5. Install dependencies:
   - Maven: mvn dependency:resolve or mvn compile
   - Gradle: gradle dependencies or gradle build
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
2. Test goal: ensure the Java project compiles and passes tests (mvn test / gradle test).
3. Prioritize compilation errors and dependency resolution errors.
4. Do not modify test functions to pass tests.
5. Explore step-by-step. Do not run all commands at once.
6. Prefer minimal changes. Do not use git clone or wget to bulk-download files.
7. Install basic tools first: curl, git if not present.
8. For config or code issues, edit files directly with sed.
"""
