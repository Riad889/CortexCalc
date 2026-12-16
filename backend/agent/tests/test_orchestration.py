from collections.abc import Sequence

import pytest
from django.test import override_settings

from agent.exceptions import AgentProtocolError, DivisionByZeroError
from agent.llm_client import AssistantTurn, ChatMessage, ToolCallRequest, ToolSchema
from agent.orchestration import AgentIterationLimitError, AgentOrchestrator


class StubCompletionClient:
    def __init__(self, turns: Sequence[AssistantTurn]) -> None:
        self.turns = list(turns)
        self.requests: list[tuple[list[ChatMessage], list[ToolSchema]]] = []

    def complete(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSchema],
    ) -> AssistantTurn:
        self.requests.append((list(messages), list(tools)))
        return self.turns.pop(0)


def test_orchestrator_executes_tool_and_returns_final_response() -> None:
    client = StubCompletionClient(
        [
            AssistantTurn(
                content=None,
                tool_calls=(ToolCallRequest("call-1", "add", '{"a": 2, "b": 3}'),),
            ),
            AssistantTurn(content="The sum is 5.", tool_calls=()),
        ]
    )
    orchestrator = AgentOrchestrator(client, max_iterations=3)

    result = orchestrator.run([{"role": "user", "content": "Add 2 and 3."}])

    assert result.response == "The sum is 5."
    assert result.iterations == 2
    assert len(result.generated_messages) == 3
    assert result.tool_calls[0].result == 5.0
    assert result.tool_calls[0].error is None
    assert result.generated_messages[1]["role"] == "tool"
    assert result.generated_messages[1]["content"] == '{"result": 5.0}'
    assert client.requests[0][1][0]["function"]["name"] == "add"
    assert client.requests[1][0][-1]["role"] == "tool"


def test_orchestrator_returns_tool_errors_to_model_without_crashing() -> None:
    client = StubCompletionClient(
        [
            AssistantTurn(
                content=None,
                tool_calls=(ToolCallRequest("call-1", "divide", '{"a": 1, "b": 0}'),),
            ),
            AssistantTurn(
                content="Division by zero is undefined.",
                tool_calls=(),
            ),
        ]
    )
    result = AgentOrchestrator(client, max_iterations=2).run(
        [{"role": "user", "content": "Divide 1 by 0."}]
    )

    assert result.response == "Division by zero is undefined."
    assert result.tool_calls[0].result is None
    assert result.tool_calls[0].error == str(
        DivisionByZeroError("Cannot divide by zero.")
    )
    assert "Cannot divide by zero." in result.generated_messages[1]["content"]


def test_orchestrator_exposes_partial_messages_at_iteration_limit() -> None:
    client = StubCompletionClient(
        [
            AssistantTurn(
                content=None,
                tool_calls=(ToolCallRequest("call-1", "add", '{"a": 1, "b": 2}'),),
            )
        ]
    )
    orchestrator = AgentOrchestrator(client, max_iterations=1)

    with pytest.raises(AgentIterationLimitError) as error:
        orchestrator.run([{"role": "user", "content": "Add 1 and 2."}])

    assert error.value.iterations == 1
    assert len(error.value.generated_messages) == 2
    assert error.value.tool_calls[0].result == 3.0


@override_settings(MAX_AGENT_ITERATIONS=1)
def test_orchestrator_uses_configured_iteration_limit() -> None:
    client = StubCompletionClient(
        [
            AssistantTurn(
                content=None,
                tool_calls=(ToolCallRequest("call-1", "add", '{"a": 1, "b": 2}'),),
            )
        ]
    )

    with pytest.raises(AgentIterationLimitError):
        AgentOrchestrator(client).run([])


def test_orchestrator_rejects_empty_assistant_turn() -> None:
    client = StubCompletionClient([AssistantTurn(content=None, tool_calls=())])

    with pytest.raises(AgentProtocolError):
        AgentOrchestrator(client, max_iterations=1).run([])


def test_orchestrator_rejects_duplicate_tool_call_ids_in_one_turn() -> None:
    client = StubCompletionClient(
        [
            AssistantTurn(
                content=None,
                tool_calls=(
                    ToolCallRequest("duplicate", "add", '{"a": 1, "b": 2}'),
                    ToolCallRequest("duplicate", "add", '{"a": 3, "b": 4}'),
                ),
            )
        ]
    )

    with pytest.raises(AgentProtocolError):
        AgentOrchestrator(client, max_iterations=1).run([])
