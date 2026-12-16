"""Builds the messages that are sent to the model.

It combines the system instructions, a summary of older messages, and recent
messages. When the context is too large, it summarizes old complete turns.
"""

from collections.abc import Sequence
from typing import Protocol

from django.db import transaction

from agent.context_builder import ConversationContextBuilder
from agent.exceptions import ContextWindowExceeded
from agent.llm_client import ToolSchema
from conversations.models import ConversationSession, ConversationSummary, Message


class Summarizer(Protocol):
    def summarize(
        self,
        previous_summary: str | None,
        messages: Sequence[Message],
    ) -> str: ...


class ConversationContextService:
    def __init__(
        self,
        context_builder: ConversationContextBuilder,
        summarizer: Summarizer,
    ) -> None:
        self._context_builder = context_builder
        self._summarizer = summarizer

    def build_context(
        self,
        session: ConversationSession,
        tools: Sequence[ToolSchema],
    ) -> list[dict[str, object]]:
        all_messages = list(session.messages.order_by("created_at", "id"))
        summary = session.summaries.order_by("-created_at", "-id").first()
        covered_ids = self._covered_message_ids(summary)
        uncovered_messages = [
            message for message in all_messages if message.id not in covered_ids
        ]
        summary_compacted = False

        while True:
            try:
                return self._context_builder.build(
                    summary,
                    uncovered_messages,
                    tools,
                )
            except ContextWindowExceeded:
                turns = self._context_builder.group_into_turns(uncovered_messages)
                if len(turns) > 1:
                    messages_to_summarize = turns[0]
                    summary_text = self._summarizer.summarize(
                        summary.content if summary is not None else None,
                        messages_to_summarize,
                    )
                    summary = self._save_summary(
                        session,
                        summary,
                        messages_to_summarize,
                        summary_text,
                    )
                    summarized_ids = {message.id for message in messages_to_summarize}
                    uncovered_messages = [
                        message
                        for message in uncovered_messages
                        if message.id not in summarized_ids
                    ]
                    continue

                if summary is not None and not summary_compacted:
                    compacted_text = self._summarizer.summarize(summary.content, [])
                    if self._context_builder.count_text_tokens(
                        compacted_text
                    ) >= self._context_builder.count_text_tokens(summary.content):
                        raise
                    summary = self._save_summary(
                        session,
                        summary,
                        [],
                        compacted_text,
                    )
                    summary_compacted = True
                    continue
                raise

    def _save_summary(
        self,
        session: ConversationSession,
        previous_summary: ConversationSummary | None,
        messages: Sequence[Message],
        content: str,
    ) -> ConversationSummary:
        normalized_content = content.strip()
        if not normalized_content:
            raise ValueError("Conversation summaries must not be empty.")

        with transaction.atomic():
            summary = ConversationSummary.objects.create(
                session=session,
                content=normalized_content,
                token_count=self._context_builder.count_text_tokens(normalized_content),
            )
            if previous_summary is not None:
                summary.covered_messages.set(previous_summary.covered_messages.all())
            if messages:
                summary.covered_messages.add(*messages)
        return summary

    @staticmethod
    def _covered_message_ids(
        summary: ConversationSummary | None,
    ) -> set[int]:
        if summary is None:
            return set()
        return set(summary.covered_messages.values_list("id", flat=True))
