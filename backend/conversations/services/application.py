"""Simple application entry point for conversation operations.

Read this file to understand the main chat flow:

1. Save the user message.
2. Build context for the model.
3. Run the agent.
4. Persist its assistant and tool messages.
5. Close the model client.

Memory details live in the context and persistence modules.
"""

import uuid
from collections.abc import Generator
from dataclasses import dataclass

from django.db.models import QuerySet
from django.db.utils import DatabaseError

from agent.exceptions import (
    AgentError,
    ContextWindowExceeded,
    LLMError,
)
from agent.llm_client import LMStudioClient
from agent.orchestration import (
    AgentEvent,
    AgentIterationLimitError,
    AgentOrchestrator,
    ToolCallOutcome,
)
from agent.summarization import SummarizationError
from agent.token_counter import TokenCounterConfigurationError
from conversations.models import ConversationSession, Message
from conversations.services.memory import ConversationMemoryManager


class SessionNotFoundError(LookupError):
    pass


@dataclass(frozen=True)
class MessageSubmissionResult:
    user_message: Message
    generated_messages: tuple[Message, ...]
    response: str
    tool_calls: tuple[ToolCallOutcome, ...]


class ConversationApplicationService:
    def create_session(self) -> ConversationSession:
        return ConversationSession.objects.create()

    def get_session(self, session_id: uuid.UUID) -> ConversationSession:
        try:
            return ConversationSession.objects.get(pk=session_id)
        except ConversationSession.DoesNotExist as exc:
            raise SessionNotFoundError("Conversation session was not found.") from exc

    def list_messages(self, session: ConversationSession) -> QuerySet[Message]:
        return session.messages.all()

    def delete_session(self, session: ConversationSession) -> None:
        session.delete()

    def rename_session(self, session: ConversationSession, title: str) -> None:
        session.title = title
        session.save(update_fields=["title", "updated_at"])

    def send_message(
        self,
        session: ConversationSession,
        content: str,
    ) -> MessageSubmissionResult:
        user_message = ConversationMemoryManager.save_user_message(session, content)
        llm_client = LMStudioClient.from_django_settings()
        try:
            memory = ConversationMemoryManager.from_django_settings(llm_client)
            orchestrator = AgentOrchestrator(llm_client)
            context = memory.build_context(session, orchestrator.tool_schemas)
            try:
                agent_result = orchestrator.run(context)
            except AgentIterationLimitError as exc:
                memory.persist_iteration_limit(session, exc)
                raise

            generated_messages = memory.persist_agent_result(session, agent_result)
            return MessageSubmissionResult(
                user_message=user_message,
                generated_messages=tuple(generated_messages),
                response=agent_result.response,
                tool_calls=agent_result.tool_calls,
            )
        finally:
            llm_client.close()

    def stream_message(
        self,
        session: ConversationSession,
        content: str,
    ) -> Generator[AgentEvent]:
        yield AgentEvent("agent_started", {"session_id": str(session.id)})
        try:
            ConversationMemoryManager.save_user_message(session, content)
        except DatabaseError:
            yield AgentEvent(
                "agent_error",
                {
                    "code": "persistence_error",
                    "message": "Could not save the user message.",
                },
            )
            return

        try:
            llm_client = LMStudioClient.from_django_settings()
        except LLMError as exc:
            yield AgentEvent(
                "agent_error",
                {"code": "llm_error", "message": str(exc)},
            )
            return

        try:
            memory = ConversationMemoryManager.from_django_settings(llm_client)
            orchestrator = AgentOrchestrator(llm_client)
            context = memory.build_context(session, orchestrator.tool_schemas)
            event_stream = orchestrator.run_stream(context)
            while True:
                try:
                    event = next(event_stream)
                except StopIteration as stop:
                    agent_result = stop.value
                    break
                yield event
            generated_messages = memory.persist_agent_result(session, agent_result)
        except AgentIterationLimitError as exc:
            try:
                memory.persist_iteration_limit(session, exc)
            except DatabaseError:
                yield AgentEvent(
                    "agent_error",
                    {
                        "code": "persistence_error",
                        "message": "Could not save the incomplete agent exchange.",
                    },
                )
                return
            yield AgentEvent(
                "agent_error",
                {"code": "iteration_limit", "message": str(exc)},
            )
        except ContextWindowExceeded as exc:
            yield AgentEvent(
                "agent_error",
                {"code": "context_window_exceeded", "message": str(exc)},
            )
        except LLMError as exc:
            yield AgentEvent(
                "agent_error",
                {"code": "llm_error", "message": str(exc)},
            )
        except SummarizationError as exc:
            yield AgentEvent(
                "agent_error",
                {"code": "summarization_error", "message": str(exc)},
            )
        except AgentError as exc:
            yield AgentEvent(
                "agent_error",
                {"code": "agent_error", "message": str(exc)},
            )
        except TokenCounterConfigurationError as exc:
            yield AgentEvent(
                "agent_error",
                {"code": "configuration_error", "message": str(exc)},
            )
        except DatabaseError:
            yield AgentEvent(
                "agent_error",
                {
                    "code": "persistence_error",
                    "message": "Could not persist the agent exchange.",
                },
            )
        else:
            final_message = generated_messages[-1]
            yield AgentEvent(
                "message",
                {
                    "message_id": str(final_message.id),
                    "role": final_message.role,
                    "content": agent_result.response,
                },
            )
            yield AgentEvent(
                "agent_completed",
                {"iterations": agent_result.iterations},
            )
        finally:
            llm_client.close()
