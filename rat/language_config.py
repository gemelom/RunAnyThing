#!/usr/bin/env python3
"""
Language config abstraction layer - provides a unified interface across languages.
"""

from abc import ABC, abstractmethod
from typing import Dict


class LanguageConfig(ABC):
    """Abstract base class for language environment configuration.

    Each language (Python, Java, Node.js, etc.) should implement this interface,
    providing a language-specific DockerExecutor prompt via get_docker_exec_prompt().
    """

    @property
    @abstractmethod
    def language_name(self) -> str:
        """Language name, e.g. 'Python', 'Java', 'Node.js'.

        Returns:
            str: Standard language name.
        """
        pass

    def get_docker_exec_prompt(
        self,
        image_name: str,
        container_id: str,
        volume_mounts: Dict[str, str],
        working_dir: str = "/repo",
        use_repo_dockerfile: bool = False,
        max_turn: int = 25,
    ) -> str:
        """Return a prompt for the tool-calling execution model.

        Subclasses MUST override this to provide language-specific instructions.
        The LLM interacts with the environment via OpenAI-compatible tool calls
        (bash, finish, search_web, retrieve_image, change_image, retrieve_issue)
        rather than free-form text.

        Args:
            image_name: Docker image tag (e.g. ``"python:3.11"``).
            container_id: Running container ID.
            volume_mounts: ``{host_path: container_path}`` mapping.
            working_dir: Working directory inside the container.
            use_repo_dockerfile: Whether the image was built from the repo's
                own Dockerfile.
            max_turn: Maximum interaction turns.

        Returns:
            str: System prompt for the LLM.
        """
        raise NotImplementedError(
            f"{self.language_name} did not implement get_docker_exec_prompt"
        )
