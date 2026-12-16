"""Runs the model/tool loop.

One iteration means one model request. The agent may return a final text
answer or request a calculator tool. Tool calls are executed locally, added
to the conversation, and sent back to the model on the next iteration.
"""

import json
from collections.abc import Generator, Sequence
from dataclasses import dataclass
from typing import Any

from django.conf import settings

from .exceptions import (
    AgentError,
    AgentProtocolError,
    ToolError,
)
from .llm_client import ChatMessage, CompletionClient, ToolCallRequest
from .tool_executor import ToolExecutionEngine
from .tool_registry import DEFAULT_TOOL_REGISTRY, ToolRegistry


@dataclass(frozen=True)
class ToolCallOutcome:
    tool_call_id: str
    tool_name: str
    arguments: str
    validated_arguments: dict[str, float] | None
    result: float | None
    error: str | None


@dataclass(frozen=True)
class AgentRunResult:
    response: str
    generated_messages: tuple[dict[str, object], ...]
    tool_calls: tuple[ToolCallOutcome, ...]
    iterations: int


@dataclass(frozen=True)
class AgentEvent:
    name: str
    data: dict[str, object]


class AgentIterationLimitError(AgentError):
    def __init__(
        self,
        generated_messages: Sequence[dict[str, object]],
        tool_calls: Sequence[ToolCallOutcome],
        iterations: int,
    ) -> None:
        super().__init__(
            f"Agent reached its maximum of {iterations} iterations without a final response."
        )
        self.generated_messages = tuple(generated_messages)
        self.tool_calls = tuple(tool_calls)
        self.iterations = iterations


class AgentOrchestrator:
    def __init__(
        self,
        llm_client: CompletionClient,
        tool_registry: ToolRegistry = DEFAULT_TOOL_REGISTRY,
        tool_executor: ToolExecutionEngine | None = None,
        max_iterations: int | None = None,
    ) -> None:
        iteration_limit = (
            settings.MAX_AGENT_ITERATIONS if max_iterations is None else max_iterations
        )
        if (
            isinstance(iteration_limit, bool)
            or not isinstance(iteration_limit, int)
            or iteration_limit < 1
        ):
            raise ValueError("max_iterations must be a positive integer.")

        self._llm_client = llm_client
        self._tool_registry = tool_registry
        self._tool_executor = tool_executor or ToolExecutionEngine(tool_registry)
        self._max_iterations = iteration_limit

    @property
    def tool_schemas(self) -> list[dict[str, Any]]:
        return self._tool_registry.openai_schemas()

    def run(self, messages: Sequence[ChatMessage]) -> AgentRunResult:
        """Run with prepared context and return new messages for the caller to persist."""
        event_stream = self.run_stream(messages)
        while True:
            try:
                next(event_stream)
            except StopIteration as stop:
                return stop.value

    def run_stream(
        self,
        messages: Sequence[ChatMessage],
    ) -> Generator[AgentEvent, None, AgentRunResult]:
        context = [dict(message) for message in messages]
        generated_messages: list[dict[str, object]] = []
        tool_outcomes: list[ToolCallOutcome] = []
        tool_schemas = self.tool_schemas

        for iteration in range(1, self._max_iterations + 1):
            assistant_turn = self._llm_client.complete(context, tool_schemas)
            if not assistant_turn.tool_calls:
                if assistant_turn.content is None or not assistant_turn.content.strip():
                    raise AgentProtocolError(
                        "The model returned neither a final response nor a tool call."
                    )
                final_message: dict[str, object] = {
                    "role": "assistant",
                    "content": assistant_turn.content,
                }
                context.append(final_message)
                generated_messages.append(final_message)
                return AgentRunResult(
                    response=assistant_turn.content,
                    generated_messages=tuple(generated_messages),
                    tool_calls=tuple(tool_outcomes),
                    iterations=iteration,
                )

            assistant_message: dict[str, object] = {
                "role": "assistant",
                "content": assistant_turn.content,
                "tool_calls": [
                    self._serialize_tool_call(tool_call)
                    for tool_call in assistant_turn.tool_calls
                ],
            }
            context.append(assistant_message)
            generated_messages.append(assistant_message)

            ids_in_turn: set[str] = set()
            for tool_call in assistant_turn.tool_calls:
                if not tool_call.id or not tool_call.name:
                    raise AgentProtocolError(
                        "The model returned a tool call without an ID or name."
                    )
                if tool_call.id in ids_in_turn:
                    raise AgentProtocolError(
                        "The model returned duplicate tool-call IDs in one response."
                    )
                ids_in_turn.add(tool_call.id)
                yield AgentEvent(
                    "tool_started",
                    {
                        "tool_call_id": tool_call.id,
                        "tool_name": tool_call.name,
                        "arguments": tool_call.arguments,
                    },
                )
                outcome, tool_message = self._execute_tool_call(tool_call)
                tool_outcomes.append(outcome)
                context.append(tool_message)
                generated_messages.append(tool_message)
                if outcome.error is not None:
                    yield AgentEvent(
                        "tool_failed",
                        {
                            "tool_call_id": outcome.tool_call_id,
                            "tool_name": outcome.tool_name,
                            "arguments": outcome.arguments,
                            "error": outcome.error,
                        },
                    )
                else:
                    yield AgentEvent(
                        "tool_completed",
                        {
                            "tool_call_id": outcome.tool_call_id,
                            "tool_name": outcome.tool_name,
                            "arguments": outcome.arguments,
                            "result": outcome.result,
                        },
                    )

        raise AgentIterationLimitError(
            generated_messages=generated_messages,
            tool_calls=tool_outcomes,
            iterations=self._max_iterations,
        )

    @staticmethod
    def _serialize_tool_call(tool_call: ToolCallRequest) -> dict[str, object]:
        return {
            "id": tool_call.id,
            "type": "function",
            "function": {
                "name": tool_call.name,
                "arguments": tool_call.arguments,
            },
        }

    def _execute_tool_call(
        self,
        tool_call: ToolCallRequest,
    ) -> tuple[ToolCallOutcome, dict[str, object]]:
        try:
            execution = self._tool_executor.execute(
                tool_call.name,
                tool_call.arguments,
            )
        except ToolError as exc:
            outcome = ToolCallOutcome(
                tool_call_id=tool_call.id,
                tool_name=tool_call.name,
                arguments=tool_call.arguments,
                validated_arguments=None,
                result=None,
                error=str(exc),
            )
            tool_content = json.dumps({"error": str(exc)})
        else:
            outcome = ToolCallOutcome(
                tool_call_id=tool_call.id,
                tool_name=execution.tool_name,
                arguments=tool_call.arguments,
                validated_arguments=execution.arguments,
                result=execution.result,
                error=None,
            )
            tool_content = json.dumps({"result": execution.result}, allow_nan=False)

        tool_message: dict[str, object] = {
            "role": "tool",
            "tool_call_id": tool_call.id,
            "name": tool_call.name,
            "content": tool_content,
        }
        return outcome, tool_message
