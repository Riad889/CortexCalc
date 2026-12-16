from celery import Task, shared_task
from django.db import transaction
from django.utils import timezone

from conversations.models import BackgroundTaskRun


@shared_task(bind=True, name="conversations.process_example_task")
def process_example_task(self: Task, payload: str) -> dict[str, str]:
    run = BackgroundTaskRun.objects.get(pk=self.request.id)
    run.status = BackgroundTaskRun.Status.RUNNING
    run.started_at = timezone.now()
    run.save(update_fields=["status", "started_at"])

    try:
        result = {"processed": payload.strip()}
    except Exception as exc:
        run.status = BackgroundTaskRun.Status.FAILED
        run.error_message = str(exc)
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "error_message", "finished_at"])
        raise

    run.status = BackgroundTaskRun.Status.SUCCEEDED
    run.result = result
    run.finished_at = timezone.now()
    run.save(update_fields=["status", "result", "finished_at"])
    return result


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
        except Exception as exc:
            BackgroundTaskRun.objects.filter(pk=run.id).update(
                status=BackgroundTaskRun.Status.FAILED,
                error_message=str(exc),
                finished_at=timezone.now(),
            )
            raise

    transaction.on_commit(enqueue)
    return run
