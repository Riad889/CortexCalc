"""Compatibility facade for conversation memory.

The context and persistence modules contain the implementation. This facade
keeps one small, readable interface for callers that need to save, build,
or persist conversation data.
"""

from collections.abc import Sequence

from agent.context_builder import ConversationContextBuilder
from agent.llm_client import CompletionClient, ToolSchema
from agent.orchestration import AgentIterationLimitError, AgentRunResult
from agent.summarization import ConversationSummarizer
from conversations.models import ConversationSession, Message

from .context import ConversationContextService, Summarizer
from .persistence import ConversationPersistenceService


class ConversationMemoryManager:
    def __init__(
        self,
        context_builder: ConversationContextBuilder,
        summarizer: Summarizer,
    ) -> None:
        self._context = ConversationContextService(context_builder, summarizer)
        self._persistence = ConversationPersistenceService()

    @classmethod
    def from_django_settings(
        cls,
        llm_client: CompletionClient,
    ) -> ConversationMemoryManager:
        return cls(
            context_builder=ConversationContextBuilder.from_django_settings(),
            summarizer=ConversationSummarizer(llm_client),
        )

    @staticmethod
    def save_user_message(
        session: ConversationSession,
        content: str,
    ) -> Message:
        return ConversationPersistenceService.save_user_message(session, content)

    def build_context(
        self,
        session: ConversationSession,
        tools: Sequence[ToolSchema],
    ) -> list[dict[str, object]]:
        return self._context.build_context(session, tools)

    def persist_agent_result(
        self,
        session: ConversationSession,
        result: AgentRunResult,
    ) -> list[Message]:
        return self._persistence.persist_agent_result(session, result)

    def persist_iteration_limit(
        self,
        session: ConversationSession,
        error: AgentIterationLimitError,
    ) -> list[Message]:
        return self._persistence.persist_iteration_limit(session, error)
