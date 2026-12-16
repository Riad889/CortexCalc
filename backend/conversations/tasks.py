from celery import Task, shared_task
from celery.exceptions import OperationalError
from django.db import transaction
from django.utils import timezone

from conversations.models import (
    BackgroundTaskEvent,
    BackgroundTaskRun,
    ConversationSession,
)
from conversations.services.application import ConversationApplicationService


class TrackedTask(Task):
    abstract = True

    def on_failure(self, exc, task_id, args, kwargs, einfo) -> None:
        with transaction.atomic():
            run = BackgroundTaskRun.objects.filter(pk=task_id).first()
            if run is None:
                return

            message = "The background task failed unexpectedly."
            run.status = BackgroundTaskRun.Status.FAILED
            run.error_message = message
            run.finished_at = timezone.now()
            run.save(update_fields=["status", "error_message", "finished_at"])

            if run.session_id is not None:
                sequence = (
                    run.events.order_by("-sequence")
                    .values_list("sequence", flat=True)
                    .first()
                    or 0
                ) + 1
                BackgroundTaskEvent.objects.create(
                    run=run,
                    sequence=sequence,
                    name="agent_error",
                    data={
                        "code": "background_task_error",
                        "message": message,
                    },
                )


@shared_task(
    bind=True,
    base=TrackedTask,
    name="conversations.process_example_task",
)
def process_example_task(self: Task, payload: str) -> dict[str, str]:
    run = BackgroundTaskRun.objects.get(pk=self.request.id)
    run.status = BackgroundTaskRun.Status.RUNNING
    run.started_at = timezone.now()
    run.save(update_fields=["status", "started_at"])

    result = {"processed": payload.strip()}
    run.status = BackgroundTaskRun.Status.SUCCEEDED
    run.result = result
    run.finished_at = timezone.now()
    run.save(update_fields=["status", "result", "finished_at"])
    return result


@shared_task(
    bind=True,
    base=TrackedTask,
    name="conversations.process_message",
)
def process_message_task(
    self: Task,
    run_id: str,
    session_id: str,
    content: str,
) -> None:
    run = BackgroundTaskRun.objects.get(pk=run_id)
    if self.request.id != run_id:
        raise ValueError("Celery task ID does not match the tracked run ID.")
    if run.status in {
        BackgroundTaskRun.Status.SUCCEEDED,
        BackgroundTaskRun.Status.FAILED,
    }:
        return

    run.status = BackgroundTaskRun.Status.RUNNING
    run.started_at = timezone.now()
    run.save(update_fields=["status", "started_at"])

    next_sequence = 1
    result = None
    error_message = ""
    session = ConversationSession.objects.get(pk=session_id)
    events = ConversationApplicationService().stream_message(session, content)
    for event in events:
        BackgroundTaskEvent.objects.create(
            run=run,
            sequence=next_sequence,
            name=event.name,
            data=event.data,
        )
        next_sequence += 1
        if event.name == "message":
            result = {
                "session_id": str(session.id),
                "response": event.data["content"],
                "message_id": event.data["message_id"],
            }
        elif event.name == "agent_error":
            error_message = str(event.data["message"])

    if not result and not error_message:
        error_message = "The background task ended without a final response."
        BackgroundTaskEvent.objects.create(
            run=run,
            sequence=next_sequence,
            name="agent_error",
            data={
                "code": "task_incomplete",
                "message": error_message,
            },
        )

    run.status = (
        BackgroundTaskRun.Status.FAILED
        if error_message
        else BackgroundTaskRun.Status.SUCCEEDED
    )
    run.result = result
    run.error_message = error_message
    run.finished_at = timezone.now()
    run.save(
        update_fields=["status", "result", "error_message", "finished_at"],
    )


def enqueue_message_task(
    session: ConversationSession,
    content: str,
) -> BackgroundTaskRun:
    run = BackgroundTaskRun.objects.create(
        task_name=process_message_task.name,
        session=session,
    )

    def enqueue() -> None:
        try:
            process_message_task.apply_async(
                args=[str(run.id), str(session.id), content],
                task_id=str(run.id),
            )
        except OperationalError:
            message = "Could not enqueue the message task."
            BackgroundTaskRun.objects.filter(pk=run.id).update(
                status=BackgroundTaskRun.Status.FAILED,
                error_message=message,
                finished_at=timezone.now(),
            )
            BackgroundTaskEvent.objects.create(
                run=run,
                sequence=1,
                name="agent_error",
                data={"code": "queue_error", "message": message},
            )
            raise

    transaction.on_commit(enqueue)
    return run


def enqueue_example_task(payload: str) -> BackgroundTaskRun:
    run = BackgroundTaskRun.objects.create(
        task_name=process_example_task.name,
    )

    def enqueue() -> None:
        try:
            process_example_task.apply_async(
                args=[payload],
                task_id=str(run.id),
            )
        except OperationalError as exc:
            BackgroundTaskRun.objects.filter(pk=run.id).update(
                status=BackgroundTaskRun.Status.FAILED,
                error_message=str(exc),
                finished_at=timezone.now(),
            )
            raise

    transaction.on_commit(enqueue)
    return run
