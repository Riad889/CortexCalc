import uuid

from django.db import models
from django.db.models import Q


class ConversationSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=80, default="New conversation")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["-updated_at", "id"]


class Message(models.Model):
    class Role(models.TextChoices):
        SYSTEM = "system", "System"
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"
        TOOL = "tool", "Tool"

    session = models.ForeignKey(
        ConversationSession,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    role = models.CharField(max_length=16, choices=Role.choices)
    content = models.TextField(blank=True, default="")
    tool_calls = models.JSONField(default=list, blank=True)
    tool_name = models.CharField(max_length=64, blank=True, null=True)
    tool_call_id = models.CharField(max_length=128, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(
                fields=["session", "created_at"],
                name="msg_session_created_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["session", "tool_call_id"],
                condition=Q(tool_call_id__isnull=False),
                name="uniq_session_tool_call_id",
            ),
            models.CheckConstraint(
                condition=~Q(role="tool")
                | (
                    Q(tool_call_id__isnull=False)
                    & ~Q(tool_call_id="")
                    & Q(tool_name__isnull=False)
                    & ~Q(tool_name="")
                ),
                name="tool_message_has_call_metadata",
            ),
        ]


class CalculationRecord(models.Model):
    class Operation(models.TextChoices):
        ADD = "add", "Add"
        SUBTRACT = "subtract", "Subtract"
        MULTIPLY = "multiply", "Multiply"
        DIVIDE = "divide", "Divide"

    session = models.ForeignKey(
        ConversationSession,
        on_delete=models.CASCADE,
        related_name="calculations",
    )
    message = models.OneToOneField(
        Message,
        on_delete=models.SET_NULL,
        related_name="calculation_record",
        blank=True,
        null=True,
    )
    tool_call_id = models.CharField(max_length=128)
    operation = models.CharField(max_length=16, choices=Operation.choices)
    operand_a = models.FloatField()
    operand_b = models.FloatField()
    result = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(
                fields=["session", "created_at"],
                name="calc_session_created_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["session", "tool_call_id"],
                name="uniq_session_calc_call_id",
            ),
        ]


class ConversationSummary(models.Model):
    session = models.ForeignKey(
        ConversationSession,
        on_delete=models.CASCADE,
        related_name="summaries",
    )
    covered_messages = models.ManyToManyField(
        Message,
        related_name="covered_by_summaries",
        blank=True,
    )
    content = models.TextField()
    token_count = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(
                fields=["session", "created_at"],
                name="summary_session_created_idx",
            ),
        ]


class BackgroundTaskRun(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task_name = models.CharField(max_length=200)
    session = models.ForeignKey(
        ConversationSession,
        on_delete=models.CASCADE,
        related_name="task_runs",
        blank=True,
        null=True,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.QUEUED,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(blank=True, null=True)
    finished_at = models.DateTimeField(blank=True, null=True)
    result = models.JSONField(blank=True, null=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(
                fields=["status", "created_at"],
                name="task_run_status_created_idx",
            ),
        ]


class BackgroundTaskEvent(models.Model):
    run = models.ForeignKey(
        BackgroundTaskRun,
        on_delete=models.CASCADE,
        related_name="events",
    )
    sequence = models.PositiveIntegerField()
    name = models.CharField(max_length=64)
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["run", "sequence"],
                name="uniq_task_event_sequence",
            ),
        ]
