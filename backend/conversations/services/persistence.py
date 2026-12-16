"""Saves agent-generated messages and calculation records.

The database write is one transaction, so an assistant/tool exchange is
either persisted completely or rolled back.
"""

import math
from collections.abc import Mapping, Sequence

from django.db import transaction

from agent.orchestration import (
    AgentIterationLimitError,
    AgentRunResult,
    ToolCallOutcome,
)
from conversations.models import (
    CalculationRecord,
    ConversationSession,
    Message,
)


class ConversationPersistenceService:
    @staticmethod
    def save_user_message(
        session: ConversationSession,
        content: str,
    ) -> Message:
        if not content.strip():
            raise ValueError("User message content must not be empty.")
        with transaction.atomic():
            message = Message.objects.create(
                session=session,
                role=Message.Role.USER,
                content=content,
            )
            session.save(update_fields=["updated_at"])
        return message

    def persist_agent_result(
        self,
        session: ConversationSession,
        result: AgentRunResult,
    ) -> list[Message]:
        return self._persist_generated_messages(
            session,
            result.generated_messages,
            result.tool_calls,
        )

    def persist_iteration_limit(
        self,
        session: ConversationSession,
        error: AgentIterationLimitError,
    ) -> list[Message]:
        return self._persist_generated_messages(
            session,
            error.generated_messages,
            error.tool_calls,
        )

    def _persist_generated_messages(
        self,
        session: ConversationSession,
        generated_messages: Sequence[Mapping[str, object]],
        tool_outcomes: Sequence[ToolCallOutcome],
    ) -> list[Message]:
        outcomes_by_id = {outcome.tool_call_id: outcome for outcome in tool_outcomes}
        if len(outcomes_by_id) != len(tool_outcomes):
            raise ValueError("Agent output contains duplicate tool-call outcomes.")

        persisted: list[Message] = []
        with transaction.atomic():
            used_call_ids = set(
                session.messages.filter(tool_call_id__isnull=False).values_list(
                    "tool_call_id",
                    flat=True,
                )
            )
            generated_call_ids: set[str] = set()
            result_call_ids: set[str] = set()
            tool_names_by_id: dict[str, str] = {}

            for raw_message in generated_messages:
                role, content, tool_calls, tool_name, tool_call_id = (
                    self._parse_generated_message(raw_message)
                )
                if role == Message.Role.ASSISTANT:
                    for tool_call in tool_calls:
                        call_id = tool_call.get("id")
                        if not isinstance(call_id, str) or not call_id:
                            raise ValueError("Assistant tool calls must include an ID.")
                        if call_id in used_call_ids or call_id in generated_call_ids:
                            raise ValueError(
                                "Agent output contains a duplicate tool-call ID."
                            )
                        function = tool_call.get("function")
                        if not isinstance(function, dict):
                            raise ValueError(
                                "Assistant tool calls must include a function."
                            )
                        tool_name = function.get("name")
                        if not isinstance(tool_name, str) or not tool_name:
                            raise ValueError(
                                "Assistant tool calls must include a function name."
                            )
                        generated_call_ids.add(call_id)
                        tool_names_by_id[call_id] = tool_name
                if role == Message.Role.TOOL:
                    if tool_call_id not in generated_call_ids:
                        raise ValueError(
                            "Tool result has no matching assistant tool call."
                        )
                    if tool_names_by_id[tool_call_id] != tool_name:
                        raise ValueError(
                            "Tool result name does not match its tool call."
                        )
                    if tool_call_id in result_call_ids:
                        raise ValueError(
                            "Agent output contains duplicate tool results."
                        )
                    result_call_ids.add(tool_call_id)

                message = Message.objects.create(
                    session=session,
                    role=role,
                    content=content,
                    tool_calls=tool_calls,
                    tool_name=tool_name,
                    tool_call_id=tool_call_id,
                )
                persisted.append(message)

                if role == Message.Role.TOOL:
                    outcome = outcomes_by_id.get(tool_call_id)
                    if outcome is None:
                        raise ValueError(
                            "Tool result has no matching execution outcome."
                        )
                    if outcome.tool_name != tool_name:
                        raise ValueError(
                            "Tool result name does not match its execution."
                        )
                    if outcome.error is None:
                        self._save_calculation_record(session, message, outcome)

            if generated_call_ids != result_call_ids:
                raise ValueError(
                    "Agent output contains an incomplete tool-call sequence."
                )
            if generated_call_ids != set(outcomes_by_id):
                raise ValueError(
                    "Tool-call outcomes do not match generated tool calls."
                )
            session.save(update_fields=["updated_at"])
        return persisted

    @staticmethod
    def _parse_generated_message(
        message: Mapping[str, object],
    ) -> tuple[str, str, list[dict[str, object]], str | None, str | None]:
        role = message.get("role")
        allowed_roles = {choice for choice, _ in Message.Role.choices}
        if not isinstance(role, str) or role not in allowed_roles:
            raise ValueError("Agent generated a message with an invalid role.")

        raw_content = message.get("content")
        if raw_content is None:
            content = ""
        elif isinstance(raw_content, str):
            content = raw_content
        else:
            raise ValueError("Agent message content must be text.")

        raw_tool_calls = message.get("tool_calls", [])
        if not isinstance(raw_tool_calls, list) or not all(
            isinstance(tool_call, dict) for tool_call in raw_tool_calls
        ):
            raise ValueError("Assistant tool calls must be a list of objects.")
        tool_calls = raw_tool_calls
        if role != Message.Role.ASSISTANT and tool_calls:
            raise ValueError("Only assistant messages may contain tool calls.")

        raw_tool_name = message.get("name")
        raw_tool_call_id = message.get("tool_call_id")
        if role == Message.Role.TOOL:
            if not isinstance(raw_tool_name, str) or not raw_tool_name:
                raise ValueError("Tool result messages must include a tool name.")
            if not isinstance(raw_tool_call_id, str) or not raw_tool_call_id:
                raise ValueError("Tool result messages must include a tool-call ID.")
            tool_name = raw_tool_name
            tool_call_id = raw_tool_call_id
        else:
            tool_name = None
            tool_call_id = None
        return role, content, tool_calls, tool_name, tool_call_id

    @staticmethod
    def _save_calculation_record(
        session: ConversationSession,
        message: Message,
        outcome: ToolCallOutcome,
    ) -> None:
        arguments = outcome.validated_arguments
        if (
            arguments is None
            or outcome.result is None
            or not math.isfinite(outcome.result)
        ):
            raise ValueError(
                "Successful calculations must have finite validated values."
            )
        if set(arguments) != {"a", "b"}:
            raise ValueError("Calculator outcomes must include operands a and b.")
        if outcome.tool_name not in CalculationRecord.Operation.values:
            raise ValueError(
                "Successful tool outcome has an unknown calculation operation."
            )

        CalculationRecord.objects.create(
            session=session,
            message=message,
            tool_call_id=outcome.tool_call_id,
            operation=outcome.tool_name,
            operand_a=arguments["a"],
            operand_b=arguments["b"],
            result=outcome.result,
        )
