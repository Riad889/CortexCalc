"""Converts between the application and the LM Studio HTTP API.

LMStudioClient.complete() sends messages and tool definitions and validates
the model response. It does not decide when tools are needed or execute them.
"""

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol, Self
from urllib.parse import urlsplit

import httpx
from django.conf import settings
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .exceptions import (
    LLMConfigurationError,
    LLMRequestError,
    LLMResponseError,
    LLMTimeoutError,
)

ChatMessage = Mapping[str, object]
ToolSchema = Mapping[str, object]


@dataclass(frozen=True)
class ToolCallRequest:
    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class AssistantTurn:
    content: str | None
    tool_calls: tuple[ToolCallRequest, ...]


class CompletionClient(Protocol):
    def complete(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSchema],
    ) -> AssistantTurn: ...


class _FunctionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    name: str = Field(min_length=1)
    arguments: str


class _ToolCallResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    id: str = Field(min_length=1)
    type: Literal["function"]
    function: _FunctionResponse


class _MessageResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    role: Literal["assistant"]
    content: str | None = None
    tool_calls: list[_ToolCallResponse] = Field(default_factory=list)


class _ChoiceResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    message: _MessageResponse


class _CompletionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    choices: list[_ChoiceResponse] = Field(min_length=1)


class LMStudioClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        timeout: float,
        max_output_tokens: int = 1024,
        api_key: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        normalized_url = base_url.strip()
        parsed_url = urlsplit(normalized_url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise LLMConfigurationError(
                "LM_STUDIO_BASE_URL must be an absolute HTTP or HTTPS URL."
            )
        if not model.strip():
            raise LLMConfigurationError("LM_STUDIO_MODEL must not be empty.")
        if not math.isfinite(timeout) or timeout <= 0:
            raise LLMConfigurationError("LLM_TIMEOUT must be a positive finite number.")
        if (
            isinstance(max_output_tokens, bool)
            or not isinstance(max_output_tokens, int)
            or max_output_tokens < 1
        ):
            raise LLMConfigurationError(
                "LLM_MAX_OUTPUT_TOKENS must be a positive integer."
            )

        self._url = f"{normalized_url.rstrip('/')}/chat/completions"
        self._model = model.strip()
        self._max_output_tokens = max_output_tokens
        self._api_key = api_key.strip() if api_key and api_key.strip() else None
        self._owns_http_client = http_client is None
        self._http_client = http_client or httpx.Client(timeout=timeout)

    @classmethod
    def from_django_settings(cls) -> LMStudioClient:
        return cls(
            base_url=settings.LM_STUDIO_BASE_URL,
            model=settings.LM_STUDIO_MODEL,
            timeout=settings.LLM_TIMEOUT,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
            api_key=settings.LM_STUDIO_API_KEY,
        )

    def complete(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSchema],
    ) -> AssistantTurn:
        headers = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        payload = {
            "model": self._model,
            "max_tokens": self._max_output_tokens,
            "messages": [dict(message) for message in messages],
            "tools": [dict(tool) for tool in tools],
            "tool_choice": "auto",
        }

        try:
            response = self._http_client.post(
                self._url,
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("LM Studio request timed out.") from exc
        except httpx.HTTPError as exc:
            raise LLMRequestError("LM Studio request failed.") from exc

        try:
            response_data = response.json()
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise LLMResponseError("LM Studio returned invalid JSON.") from exc

        try:
            completion = _CompletionResponse.model_validate(response_data)
        except ValidationError as exc:
            raise LLMResponseError(
                "LM Studio returned an invalid chat completion response."
            ) from exc

        message = completion.choices[0].message
        return AssistantTurn(
            content=message.content,
            tool_calls=tuple(
                ToolCallRequest(
                    id=tool_call.id,
                    name=tool_call.function.name,
                    arguments=tool_call.function.arguments,
                )
                for tool_call in message.tool_calls
            ),
        )

    def close(self) -> None:
        if self._owns_http_client:
            self._http_client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
