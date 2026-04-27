import time

from openai import OpenAI

from rat.config import config


class LLMChat:
    def __init__(self, model: str):
        self.model = model

        model_config = config.get_llm_config(self.model)
        self.client = OpenAI(
            base_url=model_config["base_url"], api_key=model_config["key"]
        )

    def chat(
        self,
        messages,
        tools=None,
        tool_choice="auto",
        temperature=0.0,
        max_tokens=4096,
    ):
        """Send a chat completion request.

        Args:
            messages: Conversation history.
            tools: Optional list of OpenAI-format tool definitions.
            tool_choice: ``"auto"`` | ``"none"`` | ``"required"``
                or a specific ``{"type": "function", "function": {"name": ...}}``.
            temperature: Sampling temperature.
            max_tokens: Maximum tokens in the response.

        Returns:
            ``(message, usage)`` — *message* is the full
            ``ChatCompletionMessage`` object (with ``.content`` and
            ``.tool_calls``).  *usage* is the ``CompletionUsage`` object.
            On exhausted retries returns ``(None, None)``.
        """
        max_retry = 5
        count = 0
        while count < max_retry:
            try:
                kwargs = {
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                if tools:
                    kwargs["tools"] = tools
                    kwargs["tool_choice"] = tool_choice
                    kwargs["parallel_tool_calls"] = False
                response = self.client.chat.completions.create(**kwargs)
                return response.choices[0].message, response.usage
            except Exception as e:
                print(f"Error: {e}")
                count += 1
                time.sleep(3)
        return None, None
