from collections.abc import Sequence
from unittest.mock import patch

from celery.exceptions import OperationalError
from django.test import TestCase

from agent.llm_client import AssistantTurn, ChatMessage, ToolCallRequest, ToolSchema
from agent.orchestration import AgentEvent
from conversations.models import (
    BackgroundTaskRun,
    CalculationRecord,
    ConversationSession,
)
from conversations.tasks import (
    enqueue_example_task,
    process_example_task,
    process_message_task,
)


class StubCompletionClient:
    def __init__(self, turns: Sequence[AssistantTurn]) -> None:
        self.turns = list(turns)
        self.closed = False

    def complete(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSchema],
    ) -> AssistantTurn:
        return self.turns.pop(0)

    def close(self) -> None:
        self.closed = True


class BackgroundTaskTests(TestCase):
    @patch("conversations.services.application.LMStudioClient.from_django_settings")
    def test_worker_runs_model_and_calculator_and_persists_chat(
        self,
        create_llm_client,
    ) -> None:
        session = ConversationSession.objects.create()
        run = BackgroundTaskRun.objects.create(
            task_name=process_message_task.name,
            session=session,
        )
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

        process_message_task.apply(
            args=[str(run.id), str(session.id), "Add 2 and 3."],
            task_id=str(run.id),
        )

        run.refresh_from_db()
        self.assertEqual(run.status, BackgroundTaskRun.Status.SUCCEEDED)
        self.assertEqual(run.result["response"], "The sum is 5.")
        self.assertEqual(
            list(session.messages.values_list("role", flat=True)),
            ["user", "assistant", "tool", "assistant"],
        )
        self.assertEqual(CalculationRecord.objects.get().result, 5.0)
        self.assertEqual(
            list(run.events.values_list("name", flat=True)),
            [
                "agent_started",
                "tool_started",
                "tool_completed",
                "message",
                "agent_completed",
            ],
        )
        self.assertTrue(llm_client.closed)

    @patch("conversations.tasks.ConversationApplicationService.stream_message")
    def test_message_task_persists_agent_events_and_result(
        self, stream_message
    ) -> None:
        session = ConversationSession.objects.create()
        run = BackgroundTaskRun.objects.create(
            task_name=process_message_task.name,
            session=session,
        )
        stream_message.return_value = iter(
            [
                AgentEvent("agent_started", {"session_id": str(session.id)}),
                AgentEvent(
                    "message",
                    {
                        "message_id": "42",
                        "role": "assistant",
                        "content": "The result is 5.",
                    },
                ),
                AgentEvent("agent_completed", {"iterations": 1}),
            ]
        )

        process_message_task.apply(
            args=[str(run.id), str(session.id), "Add 2 and 3."],
            task_id=str(run.id),
        )

        run.refresh_from_db()
        self.assertEqual(run.status, BackgroundTaskRun.Status.SUCCEEDED)
        self.assertEqual(
            run.result,
            {
                "session_id": str(session.id),
                "response": "The result is 5.",
                "message_id": "42",
            },
        )
        self.assertEqual(
            list(run.events.values_list("sequence", "name")),
            [
                (1, "agent_started"),
                (2, "message"),
                (3, "agent_completed"),
            ],
        )

    @patch("conversations.tasks.ConversationApplicationService.stream_message")
    def test_message_task_records_agent_errors_as_failed_runs(
        self,
        stream_message,
    ) -> None:
        session = ConversationSession.objects.create()
        run = BackgroundTaskRun.objects.create(
            task_name=process_message_task.name,
            session=session,
        )
        stream_message.return_value = iter(
            [
                AgentEvent("agent_started", {"session_id": str(session.id)}),
                AgentEvent(
                    "agent_error",
                    {
                        "code": "llm_error",
                        "message": "The model request failed.",
                    },
                ),
            ]
        )

        process_message_task.apply(
            args=[str(run.id), str(session.id), "Hello."],
            task_id=str(run.id),
        )

        run.refresh_from_db()
        self.assertEqual(run.status, BackgroundTaskRun.Status.FAILED)
        self.assertEqual(run.error_message, "The model request failed.")
        self.assertIsNotNone(run.finished_at)

    def test_example_task_tracks_success_with_celery_task_id(self) -> None:
        run = BackgroundTaskRun.objects.create(
            task_name=process_example_task.name,
        )

        result = process_example_task.apply(
            args=["  report ready  "],
            task_id=str(run.id),
        )

        run.refresh_from_db()
        self.assertEqual(result.get(), {"processed": "report ready"})
        self.assertEqual(run.status, BackgroundTaskRun.Status.SUCCEEDED)
        self.assertEqual(run.result, {"processed": "report ready"})
        self.assertIsNotNone(run.started_at)
        self.assertIsNotNone(run.finished_at)

    def test_example_task_tracks_failure_and_reraises(self) -> None:
        run = BackgroundTaskRun.objects.create(
            task_name=process_example_task.name,
        )

        result = process_example_task.apply(
            args=[None],
            task_id=str(run.id),
            throw=False,
        )

        run.refresh_from_db()
        self.assertEqual(result.state, "FAILURE")
        self.assertEqual(run.status, BackgroundTaskRun.Status.FAILED)
        self.assertEqual(
            run.error_message,
            "The background task failed unexpectedly.",
        )
        self.assertIsNotNone(run.finished_at)

    @patch("conversations.tasks.process_example_task.apply_async")
    def test_enqueue_creates_run_using_celery_task_id(self, apply_async) -> None:
        with self.captureOnCommitCallbacks(execute=True):
            run = enqueue_example_task("data")

        apply_async.assert_called_once_with(
            args=["data"],
            task_id=str(run.id),
        )
        self.assertEqual(run.status, BackgroundTaskRun.Status.QUEUED)

    @patch(
        "conversations.tasks.process_example_task.apply_async",
        side_effect=OperationalError("broker unavailable"),
    )
    def test_enqueue_marks_run_failed_when_broker_is_unavailable(
        self,
        apply_async,
    ) -> None:
        with (
            self.assertRaisesMessage(OperationalError, "broker unavailable"),
            self.captureOnCommitCallbacks(execute=True),
        ):
            enqueue_example_task("data")

        run = BackgroundTaskRun.objects.get()
        self.assertEqual(run.status, BackgroundTaskRun.Status.FAILED)
        self.assertEqual(run.error_message, "broker unavailable")
        self.assertIsNotNone(run.finished_at)
