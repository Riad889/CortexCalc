import json

import pytest

from agent.llm_client import AssistantTurn, ToolCallRequest
from agent.summarization import ConversationSummarizer, SummarizationError
from conversations.models import Message


class StubCompletionClient:
    def __init__(self, response: AssistantTurn) -> None:
        self.response = response
        self.messages = []
        self.tools = None

    def complete(self, messages, tools) -> AssistantTurn:
        self.messages = list(messages)
        self.tools = list(tools)
        return self.response


def test_summarizer_omits_tool_results_and_never_requests_tools() -> None:
    client = StubCompletionClient(
        AssistantTurn(content="  The user prefers concise answers.  ", tool_calls=())
    )
    messages = [
        Message(
            role=Message.Role.ASSISTANT,
            content="",
            tool_calls=[
                {
                    "id": "call-1",
                    "type": "function",
                    "function": {"name": "add", "arguments": '{"a": 2, "b": 3}'},
                }
            ],
        ),
        Message(
            role=Message.Role.TOOL,
            tool_name="add",
            tool_call_id="call-1",
            content='{"result": 5.0}',
        ),
    ]

    summary = ConversationSummarizer(client).summarize("Earlier summary.", messages)

    serialized_input = json.loads(client.messages[1]["content"])
    assert summary == "The user prefers concise answers."
    assert client.tools == []
    assert serialized_input["previous_summary"] == "Earlier summary."
    assert serialized_input["messages"][0]["tool_names"] == ["add"]
    assert "arguments" not in serialized_input["messages"][0]
    assert "5.0" not in serialized_input["messages"][1]["content"]


@pytest.mark.parametrize(
    "response",
    [
        AssistantTurn(content=None, tool_calls=()),
        AssistantTurn(
            content=None,
            tool_calls=(ToolCallRequest("call-1", "add", '{"a": 1, "b": 2}'),),
        ),
    ],
)
def test_summarizer_rejects_empty_or_tool_request_responses(
    response: AssistantTurn,
) -> None:
    client = StubCompletionClient(response)

    with pytest.raises(SummarizationError):
        ConversationSummarizer(client).summarize(
            None,
            [Message(role=Message.Role.USER, content="Please summarize this.")],
        )


def test_summarizer_requires_source_content() -> None:
    with pytest.raises(ValueError):
        ConversationSummarizer(
            StubCompletionClient(AssistantTurn(content="unused", tool_calls=()))
        ).summarize(None, [])
