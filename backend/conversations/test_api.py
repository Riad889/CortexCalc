from unittest.mock import patch
from uuid import UUID

from django.test import TestCase
from rest_framework.test import APIClient

from conversations.models import (
    BackgroundTaskEvent,
    BackgroundTaskRun,
    ConversationSession,
    Message,
)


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

    @patch("conversations.tasks.process_message_task.apply_async")
    def test_message_submission_creates_async_task(
        self,
        enqueue_task,
    ) -> None:
        session_id = self.create_session()
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                f"/api/v1/sessions/{session_id}/messages/",
                {"content": "Add 2 and 3."},
                format="json",
            )

        run = BackgroundTaskRun.objects.get(session_id=session_id)
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["run_id"], run.id)
        self.assertEqual(response.data["status"], BackgroundTaskRun.Status.QUEUED)
        self.assertEqual(response["Location"], response.data["status_url"])
        enqueue_task.assert_called_once_with(
            args=[str(run.id), str(session_id), "Add 2 and 3."],
            task_id=str(run.id),
        )

    def test_message_job_returns_only_events_after_cursor(self) -> None:
        session = ConversationSession.objects.create()
        run = BackgroundTaskRun.objects.create(
            task_name="conversations.process_message",
            session=session,
            status=BackgroundTaskRun.Status.RUNNING,
        )
        BackgroundTaskEvent.objects.create(
            run=run,
            sequence=1,
            name="agent_started",
            data={"session_id": str(session.id)},
        )
        BackgroundTaskEvent.objects.create(
            run=run,
            sequence=2,
            name="tool_completed",
            data={
                "tool_call_id": "call-1",
                "tool_name": "add",
                "arguments": '{"a": 2, "b": 3}',
                "result": 5.0,
            },
        )

        response = self.client.get(
            f"/api/v1/sessions/{session.id}/messages/jobs/{run.id}/?after=1"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], BackgroundTaskRun.Status.RUNNING)
        self.assertEqual(response.data["next_cursor"], 2)
        self.assertEqual(
            [event["name"] for event in response.data["events"]],
            ["tool_completed"],
        )
        self.assertEqual(response.data["events"][0]["data"]["result"], 5.0)

    def test_message_job_is_scoped_to_its_session(self) -> None:
        run = BackgroundTaskRun.objects.create(
            task_name="conversations.process_message",
            session=ConversationSession.objects.create(),
        )
        other_session = ConversationSession.objects.create()

        response = self.client.get(
            f"/api/v1/sessions/{other_session.id}/messages/jobs/{run.id}/"
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "task_not_found")

    def test_message_job_rejects_negative_event_cursor(self) -> None:
        session = ConversationSession.objects.create()
        run = BackgroundTaskRun.objects.create(
            task_name="conversations.process_message",
            session=session,
        )

        response = self.client.get(
            f"/api/v1/sessions/{session.id}/messages/jobs/{run.id}/?after=-1"
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "validation_error")
