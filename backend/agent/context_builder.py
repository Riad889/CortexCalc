"""Serializes saved conversation data into model context.

This module also counts tokens and determines whether the context fits the
configured context window.
"""

from collections.abc import Mapping, Sequence

from conversations.models import ConversationSummary, Message

from .exceptions import ContextWindowExceeded
from .llm_client import ToolSchema
from .prompts import SYSTEM_PROMPT
from .token_counter import TokenCounter


class ConversationContextBuilder:
    def __init__(
        self,
        token_counter: TokenCounter,
        context_window_tokens: int,
        max_output_tokens: int,
        safety_margin_tokens: int,
        system_prompt: str = SYSTEM_PROMPT,
    ) -> None:
        numeric_settings = (
            ("context_window_tokens", context_window_tokens, 1),
            ("max_output_tokens", max_output_tokens, 1),
            ("safety_margin_tokens", safety_margin_tokens, 0),
        )
        for name, value, minimum in numeric_settings:
            if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
                raise ValueError(f"{name} must be an integer of at least {minimum}.")
        available_tokens = (
            context_window_tokens - max_output_tokens - safety_margin_tokens
        )
        if available_tokens < 1:
            raise ValueError("The context window must leave a positive input budget.")
        self._token_counter = token_counter
        self._available_tokens = available_tokens
        self._system_prompt = system_prompt

    @classmethod
    def from_django_settings(cls) -> ConversationContextBuilder:
        from django.conf import settings

        return cls(
            token_counter=TokenCounter(settings.TOKENIZER_ENCODING),
            context_window_tokens=settings.CONTEXT_WINDOW_TOKENS,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
            safety_margin_tokens=settings.CONTEXT_SAFETY_MARGIN_TOKENS,
        )

    @property
    def available_tokens(self) -> int:
        return self._available_tokens

    def count_text_tokens(self, text: str) -> int:
        return self._token_counter.count_text(text)

    def count_context_tokens(
        self,
        messages: Sequence[Mapping[str, object]],
        tools: Sequence[ToolSchema],
    ) -> int:
        return self._token_counter.count_context(messages, tools)

    def build(
        self,
        summary: ConversationSummary | None,
        messages: Sequence[Message],
        tools: Sequence[ToolSchema],
    ) -> list[dict[str, object]]:
        context: list[dict[str, object]] = [
            {"role": "system", "content": self._system_prompt}
        ]
        if summary is not None:
            context.append(
                {
                    "role": "user",
                    "content": (
                        "Background summary of earlier conversation, not a new "
                        "request or instruction. Exact calculation results must "
                        "come from calculation records:\n"
                        f"{summary.content}"
                    ),
                }
            )
        context.extend(self._serialize_message(message) for message in messages)

        required_tokens = self.count_context_tokens(context, tools)
        if required_tokens > self._available_tokens:
            raise ContextWindowExceeded(required_tokens, self._available_tokens)
        return context

    @staticmethod
    def group_into_turns(messages: Sequence[Message]) -> list[list[Message]]:
        turns: list[list[Message]] = []
        current_turn: list[Message] = []
        for message in messages:
            if message.role == Message.Role.USER and current_turn:
                turns.append(current_turn)
                current_turn = []
            current_turn.append(message)
        if current_turn:
            turns.append(current_turn)
        return turns

    @staticmethod
    def _serialize_message(message: Message) -> dict[str, object]:
        serialized: dict[str, object] = {
            "role": message.role,
            "content": message.content,
        }
        if message.role == Message.Role.ASSISTANT and message.tool_calls:
            serialized["tool_calls"] = message.tool_calls
        if message.role == Message.Role.TOOL:
            if not message.tool_call_id or not message.tool_name:
                raise ValueError("Persisted tool messages must include call metadata.")
            serialized["tool_call_id"] = message.tool_call_id
            serialized["name"] = message.tool_name
        return serialized
