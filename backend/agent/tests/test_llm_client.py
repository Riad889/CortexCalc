import json

import httpx
import pytest

from agent.exceptions import (
    LLMConfigurationError,
    LLMRequestError,
    LLMResponseError,
    LLMTimeoutError,
)
from agent.llm_client import LMStudioClient


def test_client_sends_openai_compatible_request_without_api_key() -> None:
    def handle_request(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert str(request.url) == "http://localhost:1234/v1/chat/completions"
        assert "authorization" not in request.headers
        assert payload["model"] == "local-model"
        assert payload["max_tokens"] == 1024
        assert payload["tool_choice"] == "auto"
        assert payload["messages"] == [{"role": "user", "content": "hello"}]
        assert payload["tools"] == [{"type": "function"}]
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": "Hi there."}}]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        with LMStudioClient(
            base_url="http://localhost:1234/v1/",
            model="local-model",
            timeout=10,
            http_client=http_client,
        ) as client:
            response = client.complete(
                [{"role": "user", "content": "hello"}],
                [{"type": "function"}],
            )

    assert response.content == "Hi there."
    assert response.tool_calls == ()


def test_client_includes_optional_api_key_and_parses_tool_calls() -> None:
    def handle_request(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer local-secret"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call-1",
                                    "type": "function",
                                    "function": {
                                        "name": "add",
                                        "arguments": '{"a": 2, "b": 3}',
                                    },
                                }
                            ],
                        }
                    }
                ]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        client = LMStudioClient(
            base_url="http://localhost/v1",
            model="local-model",
            timeout=10,
            api_key="local-secret",
            http_client=http_client,
        )
        response = client.complete([], [])

    assert response.tool_calls[0].id == "call-1"
    assert response.tool_calls[0].name == "add"
    assert response.tool_calls[0].arguments == '{"a": 2, "b": 3}'


@pytest.mark.parametrize(
    ("base_url", "model", "timeout"),
    [
        ("not-a-url", "local-model", 10),
        ("http://localhost/v1", "", 10),
        ("http://localhost/v1", "local-model", 0),
    ],
)
def test_client_rejects_invalid_configuration(
    base_url: str,
    model: str,
    timeout: float,
) -> None:
    with pytest.raises(LLMConfigurationError):
        LMStudioClient(base_url, model, timeout)


def test_client_surfaces_http_failures() -> None:
    def handle_request(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        client = LMStudioClient(
            "http://localhost/v1",
            "local-model",
            10,
            http_client=http_client,
        )
        with pytest.raises(LLMRequestError):
            client.complete([], [])


def test_client_reports_timeout() -> None:
    def handle_request(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("request timed out")

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        client = LMStudioClient(
            "http://localhost/v1",
            "local-model",
            10,
            http_client=http_client,
        )
        with pytest.raises(LLMTimeoutError):
            client.complete([], [])


@pytest.mark.parametrize(
    "response_body",
    [
        b"not-json",
        b"\xff",
        b'{"choices": []}',
        b'{"choices": [{"message": {"role": "assistant", "tool_calls": [{"id": "x"}]}}]}',
    ],
)
def test_client_rejects_invalid_model_responses(response_body: bytes) -> None:
    def handle_request(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=response_body)

    with httpx.Client(transport=httpx.MockTransport(handle_request)) as http_client:
        client = LMStudioClient(
            "http://localhost/v1",
            "local-model",
            10,
            http_client=http_client,
        )
        with pytest.raises(LLMResponseError):
            client.complete([], [])
