#!/usr/bin/env python3
"""
Message compression helpers for long-running agent conversations.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List


def compress_smart(
    messages: List[Dict[str, Any]], max_tokens: int = 150000
) -> List[Dict[str, Any]]:
    """
    Smart compression: compress repetitive messages first.

    - Keep system messages and first few user messages
    - Skip duplicate environment reminders (keep every 5th)
    - Skip duplicate command history (keep only recent)
    """
    total_tokens = sum(len(str(message)) for message in messages)
    if total_tokens <= max_tokens:
        return messages

    compressed_messages = []
    skip_count = 0

    for i, msg in enumerate(messages):
        content = str(msg.get("content", ""))

        if msg.get("role") == "system" or i < 4:
            compressed_messages.append(msg)
            continue

        if "ENVIRONMENT REMINDER" in content or "⏱️ Turns remaining" in content:
            skip_count += 1
            if skip_count % 5 == 0:
                compressed_messages.append(msg)
            continue

        if "The container successfully executed" in content or "📋" in content:
            if i >= len(messages) - 3:
                compressed_messages.append(msg)
            continue

        compressed_messages.append(msg)

    new_messages = compressed_messages[:]
    total_tokens = sum(len(str(message)) for message in new_messages)

    if total_tokens > max_tokens:
        new_messages = new_messages[:4] + new_messages[6:]

    return new_messages


def compress_extreme(
    messages: List[Dict[str, Any]],
    llm_client,
    model: str = "deepseek-chat",
    max_tokens: int = 150000,
) -> List[Dict[str, Any]]:
    """
    Extreme compression: use an LLM to compress tool execution history.
    """
    total_tokens = sum(len(str(message)) for message in messages)
    if total_tokens <= max_tokens:
        return messages

    steps = []

    for i, msg in enumerate(messages):
        role = msg.get("role", "")

        if role == "assistant" and msg.get("tool_calls"):
            tool_call = msg["tool_calls"][0] if msg["tool_calls"] else None
            if tool_call and tool_call.get("function", {}).get("name") == "bash":
                args = tool_call["function"].get("arguments", "{}")
                try:
                    args_dict = json.loads(args)
                    command = args_dict.get("command", "")
                except Exception:
                    command = args

                result = ""
                if i + 1 < len(messages) and messages[i + 1].get("role") == "tool":
                    result = messages[i + 1].get("content", "")[:1000]

                steps.append({"command": command, "result": result})

    print(f"[EXTREME] Detected {len(steps)} steps")

    def llm_extract(command: str, result: str) -> Dict[str, Any]:
        prompt = f"""Extract from step:

Command:
{command}

Result:
{result}

Return JSON only: {{"result": "summary about environment/setup/dependencies", "status": "success|fail|partial", "key_info": ["..."]}}"""

        try:
            response = llm_client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=300,
            )
            content = response.choices[0].message.content.strip()

            match = re.search(r"\{.+?\}", content, re.DOTALL)
            parsed = {}
            if match:
                try:
                    parsed = json.loads(match.group())
                except Exception:
                    parsed = {}

            return {
                "action": command,
                "result": parsed.get("result", result[:100]),
                "status": parsed.get("status", "partial"),
                "key_info": parsed.get("key_info", []),
            }
        except Exception as e:
            return {
                "action": command,
                "result": str(e)[:100],
                "status": "partial",
                "key_info": [],
            }

    trace = []
    for i, step in enumerate(steps):
        parsed = llm_extract(step["command"], step["result"])
        parsed["step"] = i
        trace.append(parsed)

    state = {"environment": {}, "execution": {}, "constraints": [], "dependencies": {}}

    for step in trace:
        action = step.get("action", "").lower()
        result = step.get("result", "").lower()
        status = step.get("status", "")

        if "internet" in result or "proxy" in result or "connection" in result:
            state["environment"]["internet"] = False
            if "no internet" not in state["constraints"]:
                state["constraints"].append("no internet")

        if "install" in action and status == "fail":
            state["dependencies"]["install_failed"] = True

    memory = {"state": state, "trace": trace}

    print(f"[EXTREME] Memory: {json.dumps(memory, ensure_ascii=False)[:200]}...")

    debug_file = Path(__file__).resolve().parent.parent / "extreme_compressed.json"
    debug_data = {
        "original_count": len(messages),
        "original_tokens": total_tokens,
        "steps_detected": len(steps),
        "memory": memory,
    }
    with open(debug_file, "w", encoding="utf-8") as f:
        json.dump(debug_data, f, indent=2, ensure_ascii=False)
    print(f"[EXTREME] Exported to {debug_file}")

    new_messages = []

    for msg in messages:
        if msg.get("role") == "system":
            new_messages.append(msg)

    new_messages.append(
        {
            "role": "user",
            "content": f"[MEMORY]\n{json.dumps(memory, ensure_ascii=False)}",
        }
    )

    for msg in reversed(messages):
        if msg.get("role") == "user":
            new_messages.append(
                {"role": "user", "content": msg.get("content", "")[:500]}
            )
            break

    return new_messages
