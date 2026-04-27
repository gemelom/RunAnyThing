import json
import os
import re
import subprocess
import time
from typing import Any, Dict, List

import weave

from rat import host_tools
from rat.colors import Colors, colorize
from rat.docker_executor import DockerExecutor
from rat.language_configs import get_language_config
from rat.llm import LLMChat
from rat.message_compression import compress_extreme
from rat.tool_schemas import get_tool_schemas

TOOL_EVENT_MARKER = "@@RAT_TOOL_CALL@@"


def update_trajectory(trajectory, messages, agent: str):
    for message in messages:
        message["agent"] = agent.lower()
        trajectory.append(message)


def manage_token_usage(
    messages,
    strategy: str = "naive",
    max_tokens: int = 200000,
    llm: LLMChat = None,
):
    """
    Manage token usage for message history.

    Args:
        messages: List of message dicts
        strategy: Token management strategy
            - "naive": Simple slicing strategy
            - "extreme": LLM-based memory extraction
        max_tokens: Maximum token limit
        llm: LLMChat instance (required for extreme strategy)
    """
    total_tokens = sum(len(str(message)) for message in messages)
    if total_tokens <= max_tokens:
        return messages

    if strategy == "naive":
        print("[COMPRESS] Using naive strategy")
        new_messages = messages[:]
        while sum(len(str(message)) for message in new_messages) > max_tokens:
            new_messages = new_messages[:4] + new_messages[6:]
        return new_messages

    elif strategy == "extreme":
        print("[COMPRESS] Using extreme strategy")
        if llm is None:
            raise ValueError("extreme strategy requires llm parameter")
        return compress_extreme(
            messages,
            llm_client=llm.client,
            model=llm.model,
            max_tokens=max_tokens,
        )

    else:
        raise ValueError(f"Unknown strategy: {strategy}. Use 'naive' or 'extreme'")


class CodeAgent:
    """LLM agent that configures a Docker container environment.

    Uses OpenAI-compatible **tool calling** (function calling) to interact
    with the LLM.  Available tools are ``bash``, ``finish``,
    ``search_web``, ``retrieve_image``, ``change_image``, and ``retrieve_issue``.
    """

    # How often (in turns) to inject per-turn context reminders.
    CONTEXT_REMINDER_INTERVAL = 5
    # Maximum consecutive retries when the LLM returns no tool call.
    MAX_NO_TOOL_RETRIES = 3

    def __init__(
        self,
        docker_executor: DockerExecutor,
        container_id: str,
        image_name: str,
        full_name: str,
        root_dir: str,
        language: str = "python",
        llm_name: str = "gpt-4o-2024-05-13",
        max_turn: int = 70,
        use_color: bool = True,
        use_repo_dockerfile: bool = False,
        use_uv: bool = False,
        timeout: int = 450,
        volume_mounts: dict | None = None,
        working_dir: str = "/repo",
        container_env: dict | None = None,
        context_strategy: str = "smart",
    ):
        self.docker_executor = docker_executor
        self.container_id = container_id
        self.image_name = image_name
        self.full_name = full_name
        self.root_dir = root_dir
        self.max_turn = max_turn
        self.use_color = use_color
        self.use_repo_dockerfile = use_repo_dockerfile
        self.use_uv = use_uv
        self.language = language
        self.timeout = timeout
        self.working_dir = working_dir
        self.volume_mounts = volume_mounts or {}
        self.container_env = container_env or {}
        self.context_strategy = context_strategy

        if not use_color:
            Colors.disable()

        self.llm = LLMChat(llm_name)
        self.llm_name = llm_name
        self.language_config = get_language_config(language, use_uv=use_uv)
        self.tools = get_tool_schemas()

        self.outer_commands: list[dict] = []
        self.command_history: list[dict] = []

        # Build system prompt via the docker-exec prompt path.
        self.init_prompt = self.language_config.get_docker_exec_prompt(
            image_name=self.image_name,
            container_id=self.container_id,
            volume_mounts=self.volume_mounts,
            working_dir=self.working_dir,
            use_repo_dockerfile=self.use_repo_dockerfile,
            max_turn=self.max_turn,
        )
        print(self.init_prompt)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def colorize_output(self, text: str) -> str:
        if not self.use_color:
            return text

        text = re.sub(
            r"(### Observation:)", colorize(r"\1", Colors.BRIGHT_GREEN, bold=True), text
        )
        text = re.sub(
            r"(\[Current directory\]:)",
            colorize(r"\1", Colors.BRIGHT_BLUE, bold=True),
            text,
        )
        text = re.sub(
            r"(ENVIRONMENT REMINDER:)",
            colorize(r"\1", Colors.BRIGHT_MAGENTA, bold=True),
            text,
        )
        return text

    def print_bash_command_stats(self):
        """Print bash command execution statistics."""
        bash_commands = [
            cmd
            for cmd in self.outer_commands
            if "command" in cmd and cmd.get("time", -1) > 0
        ]
        if not bash_commands:
            return

        print("\n" + "=" * 100)
        print("Bash command execution statistics")
        print(f"\n{'No.':<6}{'Command':<60}{'RC':<10}{'Time(s)':<12}")
        print("-" * 100)

        for idx, cmd in enumerate(bash_commands, 1):
            command_str = cmd["command"]
            if len(command_str) > 57:
                command_str = command_str[:54] + "..."
            returncode = cmd["returncode"]
            exec_time = cmd["time"]
            status = "OK" if returncode == 0 else "ERR"
            print(
                f"{idx:<6}{command_str:<60}{status} {returncode:<7}{exec_time:<12.2f}"
            )

        total_time = sum(cmd["time"] for cmd in bash_commands)
        success_count = sum(1 for cmd in bash_commands if cmd["returncode"] == 0)
        failed_count = len(bash_commands) - success_count
        print("-" * 100)
        print(
            f"Total: {len(bash_commands)} commands, success: {success_count}, failed: {failed_count}"
        )
        print(
            f"Total time: {total_time:.2f}s, avg time: {total_time / len(bash_commands):.2f}s"
        )
        print("=" * 100)

    # ------------------------------------------------------------------
    # Tool execution
    # ------------------------------------------------------------------

    def _execute_tool(
        self, tool_call, deadline: float | None = None
    ) -> tuple[str, bool]:
        """Execute a single tool call.

        Returns:
            ``(result_text, should_finish)`` — *result_text* is the output
            to feed back to the LLM.  *should_finish* is ``True`` when the
            agent signalled completion via the ``finish`` tool.
        """
        name = tool_call.function.name

        # --- Parse arguments ---
        try:
            args = json.loads(tool_call.function.arguments)
        except (json.JSONDecodeError, TypeError):
            return (
                "Error: could not parse tool arguments as JSON. "
                "Please retry with valid JSON arguments.",
                False,
            )

        # --- bash ---
        if name == "bash":
            command = args.get("command", "").strip()
            if not command:
                return "Error: empty command.", False

            # If deadline is set, cap the command timeout with remaining time.
            requested_timeout = args.get("timeout", self.timeout)
            if deadline is not None:
                remaining = deadline - time.time()
                if remaining <= 0:
                    return (
                        "Error: deadline exceeded, no time left for command execution.",
                        False,
                    )
                timeout = min(requested_timeout, remaining)
            else:
                timeout = requested_timeout
            self.outer_commands.append(
                {"command": command, "returncode": -2, "time": -1}
            )

            start_time = time.time()
            output, return_code = self.docker_executor.execute(
                command,
                timeout=timeout,
                container_id=self.container_id,
            )
            elapsed = time.time() - start_time

            self.outer_commands[-1]["time"] = elapsed
            self.outer_commands[-1]["returncode"] = return_code
            self.command_history.append(
                {
                    "command": command,
                    "returncode": return_code,
                    "time": elapsed,
                    "dir": self.working_dir,
                }
            )

            result = f"{output}\nReturn code: {return_code}"
            print(self.colorize_output(f"### Observation:\n{result}"))
            return result, False

        # --- finish ---
        if name == "finish":
            summary = args.get("summary", "Environment configuration complete.")
            print(self.colorize_output(f"\n### Finish: {summary}\n"))
            self.outer_commands.append(
                {"command": "finish", "returncode": 0, "time": 0, "summary": summary}
            )
            return summary, True

        # --- search_web ---
        if name == "search_web":
            query = args.get("query", "").strip()
            if not query:
                return "Error: empty query.", False
            try:
                result = host_tools.search_web(query)
            except Exception as e:
                result = f"search_web error: {e}"
            print(self.colorize_output(f"### search_web:\n{result[:200]}..."))
            return result, False

        # --- retrieve_image ---
        if name == "retrieve_image":
            repo_path = args.get(
                "repo_path", f"{self.root_dir}/input/repo/{self.full_name}"
            )
            try:
                result = host_tools.retrieve_image(repo_path)
            except Exception as e:
                result = f"retrieve_image error: {e}"
            return result, False

        # --- retrieve_issue ---
        if name == "retrieve_issue":
            error_message = args.get("error_message", "").strip()
            if not error_message:
                return "Error: empty error_message.", False
            repo = args.get("repo", self.full_name)
            try:
                result = host_tools.retrieve_issue(error_message, repo=repo)
            except Exception as e:
                result = f"retrieve_issue error: {e}"
            return result, False

        # --- change_image ---
        if name == "change_image":
            new_image = args.get("image", "").strip()
            if not new_image:
                return "Error: empty image.", False
            old_image = self.image_name
            print(
                self.colorize_output(
                    f"\n### Changing image: {old_image} → {new_image}\n"
                )
            )
            try:
                # Pull the new image (may already exist locally).
                pull_cmd = ["docker", "pull", new_image]
                pull_result = subprocess.run(
                    pull_cmd,
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                if pull_result.returncode != 0:
                    return (
                        f"Error: docker pull failed for '{new_image}':\n"
                        f"{pull_result.stderr.strip()}",
                        False,
                    )
                # Stop and remove the old container.
                self.docker_executor.stop_container(self.container_id)
                # Create a new container with the same mounts / env / workdir.
                new_container_id = self.docker_executor.create_container(
                    image=new_image,
                    volume_mounts=self.volume_mounts,
                    env=self.container_env,
                    working_dir=self.working_dir,
                )
                self.container_id = new_container_id
                self.image_name = new_image
                result = (
                    f"Image changed: {old_image} → {new_image}\n"
                    f"New container ID: {new_container_id[:12]}"
                )
                print(self.colorize_output(f"### Observation:\n{result}"))
                return result, False
            except subprocess.TimeoutExpired:
                return (
                    f"Error: docker pull timed out (120s) for '{new_image}'.",
                    False,
                )
            except Exception as e:
                return f"Error changing image: {e}", False

        return f"Error: unknown tool '{name}'.", False

    # ------------------------------------------------------------------
    # Per-turn context
    # ------------------------------------------------------------------

    def _build_context_reminder(self, turn: int, deadline: float | None = None) -> str:
        """Build the per-turn context reminder (injected every N turns)."""
        parts: list[str] = []

        # Current directory.
        pwd_timeout = 5
        if deadline is not None:
            remaining = deadline - time.time()
            if remaining <= 0:
                pwd_timeout = 1
            else:
                pwd_timeout = min(5, remaining)
        try:
            pwd_output, pwd_rc = self.docker_executor.execute(
                "pwd",
                timeout=pwd_timeout,
                container_id=self.container_id,
            )
            if pwd_rc == 0:
                parts.append(f"[Current directory]: {pwd_output.strip()}")
            else:
                parts.append(f"[Current directory]: {self.working_dir}")
        except Exception:
            parts.append(f"[Current directory]: {self.working_dir}")

        parts.append(f"You are currently in a [{self.image_name}] container.")
        parts.append(
            f"ENVIRONMENT REMINDER: You have {self.max_turn - turn} turns left."
        )

        # Command history appendix.
        successful = [
            entry for entry in self.command_history if entry.get("returncode") == 0
        ]
        if successful:
            lines = []
            for entry in successful:
                cmd = entry["command"]
                if any(
                    cmd.strip().startswith(p) for p in ("pwd", "ls ", "cat ", "cd ")
                ):
                    continue
                lines.append(f"  [{entry.get('returncode', 0)}] {cmd}")
            if lines:
                parts.append(
                    "The container successfully executed the following commands:\n"
                    + "\n".join(lines)
                )

        return "\n".join(parts)

    # ------------------------------------------------------------------
    # Main run loop
    # ------------------------------------------------------------------

    @weave.op
    def run(self, project_path, trajectory, hitl=False, deadline: float | None = None):
        print("************** configuration **************")
        if deadline is not None:
            remaining = deadline - time.time()
            print(f"  deadline in {remaining:.0f}s")
        start_time0 = time.time()
        self.messages = []

        system_message = {"role": "system", "content": self.init_prompt}
        self.messages.append(system_message)
        user_message = {"role": "user", "content": "[Project root Path]: /repo"}
        self.messages.append(user_message)

        turn = 0
        cost_tokens = 0
        should_finish = False

        no_tool_retries = 0

        while turn < self.max_turn:
            # Check deadline before starting a new turn.
            if deadline is not None and time.time() >= deadline:
                print("Deadline reached; stopping CodeAgent.")
                break

            turn += 1

            if hitl:
                user_query = input(f" == Turn {turn} user query: ")
                if user_query != "":
                    self.messages.append({"role": "user", "content": user_query})

            # --- LLM call ---
            llm_start = time.time()
            current_messages = manage_token_usage(
                self.messages,
                strategy=self.context_strategy,
                llm=self.llm,
            )

            # Calculate and display context usage
            total_tokens = sum(len(str(msg)) for msg in self.messages)
            used_tokens = sum(len(str(msg)) for msg in current_messages)
            max_tokens = 200000
            usage_percent = (used_tokens / max_tokens) * 100

            # Show context stats
            print(
                f"\nContext: {used_tokens}/{max_tokens} tokens ({usage_percent:.1f}%)",
                end="",
            )
            if usage_percent > 80:
                print(" WARNING: APPROACHING LIMIT")
            elif usage_percent > 90:
                print(" CRITICAL")
            else:
                print()

            msg, usage = self.llm.chat(
                current_messages, tools=self.tools, tool_choice="auto"
            )
            llm_elapsed = time.time() - llm_start

            if msg is None or usage is None:
                print("LLM call failed after retries; aborting.")
                break

            self.outer_commands.append({"LLM_time": llm_elapsed})
            cost_tokens += usage.completion_tokens

            # --- Print LLM thinking ---
            if msg.content:
                print("---------------------------")
                print(self.colorize_output(msg.content))

            # --- Handle missing tool_calls (LLM replied with text only) ---
            if not msg.tool_calls:
                no_tool_retries += 1
                self.messages.append(
                    {"role": "assistant", "content": msg.content or ""}
                )
                self.messages.append(
                    {
                        "role": "user",
                        "content": (
                            "You did not call any tool. Please call one of the available "
                            "tools (bash, finish, search_web, retrieve_image, change_image, retrieve_issue) "
                            "to continue."
                        ),
                    }
                )
                if no_tool_retries >= self.MAX_NO_TOOL_RETRIES:
                    print("LLM did not call any tool after retries; stopping.")
                    break
                continue

            # --- Append assistant message (content + tool_calls) ---
            # Convert ChatCompletionMessage to dict so update_trajectory()
            # can do dict-style assignment later.
            msg_dict: dict = {"role": "assistant"}
            if msg.content:
                msg_dict["content"] = msg.content
            if msg.tool_calls:
                msg_dict["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": tc.type,
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in msg.tool_calls
                ]
            self.messages.append(msg_dict)

            # --- Execute all tool calls ---
            for tool_call in msg.tool_calls:
                tool_name = tool_call.function.name
                try:
                    tool_args = json.loads(tool_call.function.arguments or "{}")
                except (json.JSONDecodeError, TypeError):
                    tool_args = {"_raw": tool_call.function.arguments or ""}
                print(
                    f"{TOOL_EVENT_MARKER} "
                    f"{json.dumps({'tool_name': tool_name, 'tool_args': tool_args}, ensure_ascii=False)}"
                )
                print(
                    self.colorize_output(
                        f"\n### Action: {tool_name}({tool_call.function.arguments})\n"
                    )
                )

                result_text, should_finish = self._execute_tool(
                    tool_call, deadline=deadline
                )

                # Append tool result for this tool_call_id.
                self.messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result_text,
                    }
                )

                if should_finish:
                    break

            if should_finish:
                break

            # --- Per-turn context (every N turns) ---
            if turn % self.CONTEXT_REMINDER_INTERVAL == 0:
                reminder = self._build_context_reminder(turn, deadline=deadline)
                self.messages.append({"role": "user", "content": reminder})
                print(self.colorize_output(reminder))

            # --- Save per-turn state ---
            output_dir = f"{self.root_dir}/output/{self.full_name}"
            os.makedirs(output_dir, exist_ok=True)
            with open(f"{output_dir}/outer_commands.json", "w") as f:
                f.write(json.dumps(self.outer_commands, indent=4))
            with open(f"{output_dir}/inner_commands.json", "w") as f:
                f.write(json.dumps(self.command_history, indent=4))

        # --- Finalize trajectory ---
        update_trajectory(trajectory, self.messages, "configuration")

        end_time0 = time.time()
        cost_time = end_time0 - start_time0
        trajectory.append(
            {
                "agent": "configuration",
                "cost_time": cost_time,
                "cost_tokens": cost_tokens,
            }
        )

        self.print_bash_command_stats()

        return trajectory, self.outer_commands
