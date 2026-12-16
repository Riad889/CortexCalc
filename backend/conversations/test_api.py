import json
from collections.abc import Sequence
from unittest.mock import patch
from uuid import UUID

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from agent.exceptions import LLMRequestError
from agent.llm_client import AssistantTurn, ChatMessage, ToolCallRequest, ToolSchema
from conversations.models import CalculationRecord, ConversationSession, Message


class StubCompletionClient:
    def __init__(
        self,
        turns: Sequence[AssistantTurn] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.turns = list(turns or [])
        self.error = error
        self.closed = False

    def complete(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSchema],
    ) -> AssistantTurn:
        if self.error is not None:
            raise self.error
        return self.turns.pop(0)

    def close(self) -> None:
        self.closed = True


class ConversationAPITests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()

    def create_session(self) -> UUID:
        response = self.client.post("/api/v1/sessions/", {}, format="json")
        self.assertEqual(response.status_code, 201)
        return response.data["id"]

    def test_create_retrieve_and_delete_session(self) -> None:
        session_id = self.create_session()

        details = self.client.get(f"/api/v1/sessions/{session_id}/")

        self.assertEqual(details.status_code, 200)
        self.assertEqual(details.data["id"], session_id)
        self.assertEqual(details.data["title"], "New conversation")
        self.assertEqual(details.data["message_count"], 0)

        deleted = self.client.delete(f"/api/v1/sessions/{session_id}/")

        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(ConversationSession.objects.filter(id=session_id).exists())
        self.assertEqual(
            self.client.get(f"/api/v1/sessions/{session_id}/").status_code,
            404,
        )

    def test_rename_session(self) -> None:
        session_id = self.create_session()

        response = self.client.patch(
            f"/api/v1/sessions/{session_id}/",
            {"title": "  Budget planning  "},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Budget planning")
        self.assertEqual(
            self.client.get(f"/api/v1/sessions/{session_id}/").data["title"],
            "Budget planning",
        )

    def test_rename_session_rejects_blank_title(self) -> None:
        session_id = self.create_session()

        response = self.client.patch(
            f"/api/v1/sessions/{session_id}/",
            {"title": "   "},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            self.client.get(f"/api/v1/sessions/{session_id}/").data["title"],
            "New conversation",
        )

    def test_unknown_session_returns_not_found(self) -> None:
        response = self.client.get(
            "/api/v1/sessions/00000000-0000-0000-0000-000000000001/"
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "session_not_found")

    def test_message_history_is_paginated_and_session_scoped(self) -> None:
        first_session = ConversationSession.objects.create()
        second_session = ConversationSession.objects.create()
        Message.objects.create(
            session=first_session,
            role=Message.Role.USER,
            content="First message",
        )
        Message.objects.create(
            session=first_session,
            role=Message.Role.ASSISTANT,
            content="First reply",
        )
        Message.objects.create(
            session=second_session,
            role=Message.Role.USER,
            content="Other session",
        )

        response = self.client.get(
            f"/api/v1/sessions/{first_session.id}/messages/?page_size=1"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertNotEqual(response.data["results"][0]["content"], "Other session")

    def test_message_submission_validates_content(self) -> None:
        session_id = self.create_session()

        response = self.client.post(
            f"/api/v1/sessions/{session_id}/messages/",
            {"content": "   "},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "validation_error")

    @patch("conversations.services.application.LMStudioClient.from_django_settings")
    def test_message_submission_runs_tool_and_persists_calculation(
        self,
        create_llm_client,
    ) -> None:
        session_id = self.create_session()
        llm_client = StubCompletionClient(
            [
                AssistantTurn(
                    content=None,
                    tool_calls=(ToolCallRequest("call-1", "add", '{"a": 2, "b": 3}'),),
                ),
                AssistantTurn(content="The sum is 5.", tool_calls=()),
            ]
        )
        create_llm_client.return_value = llm_client

        response = self.client.post(
            f"/api/v1/sessions/{session_id}/messages/",
            {"content": "Add 2 and 3."},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["response"], "The sum is 5.")
        self.assertEqual(
            [message["role"] for message in response.data["messages"]],
            ["user", "assistant", "tool", "assistant"],
        )
        self.assertEqual(response.data["tool_activity"][0]["status"], "completed")
        self.assertEqual(response.data["tool_activity"][0]["result"], 5.0)
        self.assertEqual(CalculationRecord.objects.get().result, 5.0)
        self.assertTrue(llm_client.closed)

    @patch("conversations.services.application.LMStudioClient.from_django_settings")
    def test_model_failure_returns_explicit_error_and_keeps_user_message(
        self,
        create_llm_client,
    ) -> None:
        session_id = self.create_session()
        llm_client = StubCompletionClient()
        llm_client.complete = self._raise_llm_error
        create_llm_client.return_value = llm_client

        response = self.client.post(
            f"/api/v1/sessions/{session_id}/messages/",
            {"content": "Hello."},
            format="json",
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.data["error"]["code"], "llm_error")
        self.assertEqual(
            Message.objects.filter(
                session_id=session_id,
                role=Message.Role.USER,
                content="Hello.",
            ).count(),
            1,
        )
        self.assertTrue(llm_client.closed)

    @override_settings(MAX_AGENT_ITERATIONS=1)
    @patch("conversations.services.application.LMStudioClient.from_django_settings")
    def test_iteration_limit_returns_error_and_persists_partial_exchange(
        self,
        create_llm_client,
    ) -> None:
        session_id = self.create_session()
        llm_client = StubCompletionClient(
            [
                AssistantTurn(
                    content=None,
                    tool_calls=(ToolCallRequest("call-1", "add", '{"a": 1, "b": 2}'),),
                )
            ]
        )
        create_llm_client.return_value = llm_client

        response = self.client.post(
            f"/api/v1/sessions/{session_id}/messages/",
            {"content": "Add 1 and 2."},
            format="json",
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.data["error"]["code"], "agent_error")
        self.assertEqual(
            list(
                Message.objects.filter(session_id=session_id).values_list(
                    "role",
                    flat=True,
                )
            ),
            ["user", "assistant", "tool"],
        )
        self.assertEqual(CalculationRecord.objects.get().result, 3.0)

    @patch("conversations.services.application.LMStudioClient.from_django_settings")
    def test_sse_streams_tool_activity_and_final_message(
        self,
        create_llm_client,
    ) -> None:
        session_id = self.create_session()
        llm_client = StubCompletionClient(
            [
                AssistantTurn(
                    content=None,
                    tool_calls=(ToolCallRequest("call-1", "add", '{"a": 2, "b": 3}'),),
                ),
                AssistantTurn(content="The sum is 5.", tool_calls=()),
            ]
        )
        create_llm_client.return_value = llm_client

        response = self.client.post(
            f"/api/v1/sessions/{session_id}/messages/stream/",
            {"content": "Add 2 and 3."},
            format="json",
        )
        stream_body = b"".join(response.streaming_content).decode("utf-8")
        event_names = [
            line.removeprefix("event: ")
            for line in stream_body.splitlines()
            if line.startswith("event: ")
        ]
        event_payloads = [
            json.loads(line.removeprefix("data: "))
            for line in stream_body.splitlines()
            if line.startswith("data: ")
        ]

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/event-stream")
        self.assertEqual(
            event_names,
            [
                "agent_started",
                "tool_started",
                "tool_completed",
                "message",
                "agent_completed",
            ],
        )
        self.assertEqual(event_payloads[2]["result"], 5.0)
        self.assertEqual(event_payloads[3]["content"], "The sum is 5.")
        self.assertNotIn("reasoning", stream_body.lower())
        self.assertTrue(llm_client.closed)

    @patch("conversations.services.application.LMStudioClient.from_django_settings")
    def test_sse_reports_model_failure_as_agent_error_event(
        self,
        create_llm_client,
    ) -> None:
        session_id = self.create_session()
        create_llm_client.return_value = StubCompletionClient(
            error=LLMRequestError("LM Studio request failed.")
        )

        response = self.client.post(
            f"/api/v1/sessions/{session_id}/messages/stream/",
            {"content": "Hello."},
            format="json",
        )
        stream_body = b"".join(response.streaming_content).decode("utf-8")

        self.assertIn("event: agent_started", stream_body)
        self.assertIn("event: agent_error", stream_body)
        self.assertIn('"code":"llm_error"', stream_body)

    @patch("conversations.services.application.LMStudioClient.from_django_settings")
    def test_sse_emits_tool_failed_without_exposing_model_reasoning(
        self,
        create_llm_client,
    ) -> None:
        session_id = self.create_session()
        create_llm_client.return_value = StubCompletionClient(
            [
                AssistantTurn(
                    content=None,
                    tool_calls=(
                        ToolCallRequest("call-1", "divide", '{"a": 1, "b": 0}'),
                    ),
                ),
                AssistantTurn(content="Division by zero is undefined.", tool_calls=()),
            ]
        )

        response = self.client.post(
            f"/api/v1/sessions/{session_id}/messages/stream/",
            {"content": "Divide 1 by 0."},
            format="json",
        )
        stream_body = b"".join(response.streaming_content).decode("utf-8")
        event_names = [
            line.removeprefix("event: ")
            for line in stream_body.splitlines()
            if line.startswith("event: ")
        ]

        self.assertIn("tool_failed", event_names)
        self.assertIn("agent_completed", event_names)
        self.assertNotIn("chain of thought", stream_body.lower())
        self.assertFalse(CalculationRecord.objects.exists())

    @override_settings(MAX_AGENT_ITERATIONS=1)
    @patch("conversations.services.application.LMStudioClient.from_django_settings")
    def test_sse_reports_iteration_limit_and_persists_partial_exchange(
        self,
        create_llm_client,
    ) -> None:
        session_id = self.create_session()
        llm_client = StubCompletionClient(
            [
                AssistantTurn(
                    content=None,
                    tool_calls=(ToolCallRequest("call-1", "add", '{"a": 1, "b": 2}'),),
                )
            ]
        )
        create_llm_client.return_value = llm_client

        response = self.client.post(
            f"/api/v1/sessions/{session_id}/messages/stream/",
            {"content": "Add 1 and 2."},
            format="json",
        )
        stream_body = b"".join(response.streaming_content).decode("utf-8")

        self.assertIn("event: agent_error", stream_body)
        self.assertIn('"code":"iteration_limit"', stream_body)
        self.assertEqual(
            list(
                Message.objects.filter(session_id=session_id).values_list(
                    "role",
                    flat=True,
                )
            ),
            ["user", "assistant", "tool"],
        )
        self.assertEqual(CalculationRecord.objects.get().result, 3.0)
        self.assertTrue(llm_client.closed)

    @staticmethod
    def _raise_llm_error(
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSchema],
    ) -> AssistantTurn:
        raise LLMRequestError("upstream unavailable")
