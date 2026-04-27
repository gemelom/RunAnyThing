"""OpenAI-compatible tool schemas for CodeAgent.

Defines the unified tool set passed to the LLM via the ``tools`` parameter.
All tools are language-agnostic; language-specific behaviour is handled by
the execution layer inside ``CodeAgent`` and ``DockerExecutor``.
"""

from __future__ import annotations


def get_tool_schemas() -> list[dict]:
    """Return the list of tool definitions for the OpenAI Chat API."""

    return [
        {
            "type": "function",
            "function": {
                "name": "bash",
                "description": (
                    "Execute a shell command inside the Docker container. "
                    "Use this for installing dependencies, running tests, "
                    "inspecting files, and any other shell operations."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": {
                            "type": "string",
                            "description": "The shell command to run.",
                        },
                        "timeout": {
                            "type": "integer",
                            "description": "Timeout in seconds (default 300).",
                            "default": 300,
                        },
                    },
                    "required": ["command"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "finish",
                "description": (
                    "Signal that environment configuration is complete. "
                    "Call this when you believe all dependencies are installed "
                    "and tests are passing (or no further progress can be made)."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "summary": {
                            "type": "string",
                            "description": (
                                "Brief summary of what was configured and "
                                "the final test result."
                            ),
                        },
                    },
                    "required": ["summary"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_web",
                "description": (
                    "Search the web for information about errors, packages, "
                    "or installation instructions."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search query string.",
                        },
                    },
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "retrieve_image",
                "description": (
                    "Search Docker Hub for suitable base images based on "
                    "the repository's language and dependencies."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "repo_path": {
                            "type": "string",
                            "description": "Path to the repository to analyze.",
                        },
                    },
                    "required": ["repo_path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "change_image",
                "description": (
                    "Switch the Docker container to a different base image. "
                    "This stops the current container and creates a new one with "
                    "the specified image. Volume mounts are preserved. "
                    "Use this when the current image version is incompatible "
                    "with required dependencies (e.g. Python 3.11 → 3.12)."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "image": {
                            "type": "string",
                            "description": (
                                "Full Docker image name with tag, e.g. "
                                '"python:3.12", "ubuntu:22.04".'
                            ),
                        },
                    },
                    "required": ["image"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "retrieve_issue",
                "description": (
                    "Search GitHub issues related to a specific error message "
                    "to find known solutions."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "error_message": {
                            "type": "string",
                            "description": "Error message to search for.",
                        },
                        "repo": {
                            "type": "string",
                            "description": ("GitHub repository in owner/name format."),
                        },
                    },
                    "required": ["error_message"],
                },
            },
        },
    ]
