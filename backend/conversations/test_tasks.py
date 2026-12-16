from unittest.mock import patch

from django.test import TestCase

from conversations.models import BackgroundTaskRun
from conversations.tasks import enqueue_example_task, process_example_task


class BackgroundTaskTests(TestCase):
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
        self.assertIn("strip", run.error_message)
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
        side_effect=ConnectionError("broker unavailable"),
    )
    def test_enqueue_marks_run_failed_when_broker_is_unavailable(
        self,
        apply_async,
    ) -> None:
        with (
            self.assertRaisesMessage(ConnectionError, "broker unavailable"),
            self.captureOnCommitCallbacks(execute=True),
        ):
            enqueue_example_task("data")

        run = BackgroundTaskRun.objects.get()
        self.assertEqual(run.status, BackgroundTaskRun.Status.FAILED)
        self.assertEqual(run.error_message, "broker unavailable")
        self.assertIsNotNone(run.finished_at)
