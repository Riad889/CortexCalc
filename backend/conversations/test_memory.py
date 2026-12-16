from django.test import TestCase

from agent.context_builder import ConversationContextBuilder
from agent.orchestration import (
    AgentIterationLimitError,
    AgentRunResult,
    ToolCallOutcome,
)
from agent.token_counter import TokenCounter
from conversations.models import (
    CalculationRecord,
    ConversationSession,
    ConversationSummary,
    Message,
)
from conversations.services.memory import ConversationMemoryManager


class StubSummarizer:
    def __init__(self) -> None:
        self.calls: list[tuple[str | None, list[Message]]] = []

    def summarize(
        self,
        previous_summary: str | None,
        messages: list[Message],
    ) -> str:
        self.calls.append((previous_summary, messages))
        return f"Summary {len(self.calls)}"


class ConversationMemoryTests(TestCase):
    def setUp(self) -> None:
        self.token_counter = TokenCounter()
        self.context_builder = ConversationContextBuilder(
            token_counter=self.token_counter,
            context_window_tokens=160,
            max_output_tokens=1,
            safety_margin_tokens=0,
            system_prompt="Be helpful.",
        )
        self.summarizer = StubSummarizer()
        self.memory = ConversationMemoryManager(
            context_builder=self.context_builder,
            summarizer=self.summarizer,
        )
        self.session = ConversationSession.objects.create()

    def test_build_context_summarizes_old_complete_turn_once(self) -> None:
        old_user = Message.objects.create(
            session=self.session,
            role=Message.Role.USER,
            content="Historic detail " * 60,
        )
        old_assistant = Message.objects.create(
            session=self.session,
            role=Message.Role.ASSISTANT,
            content="Acknowledged " * 30,
        )
        latest_user = self.memory.save_user_message(self.session, "Latest request.")

        context = self.memory.build_context(self.session, [])

        summary = ConversationSummary.objects.get(session=self.session)
        covered_ids = set(summary.covered_messages.values_list("id", flat=True))
        self.assertEqual(covered_ids, {old_user.id, old_assistant.id})
        self.assertNotIn(latest_user.id, covered_ids)
        self.assertEqual(context[1]["role"], "user")
        self.assertIn("Summary 1", context[1]["content"])
        self.assertEqual(context[-1]["content"], "Latest request.")
        self.assertEqual(len(self.summarizer.calls), 1)

        self.memory.build_context(self.session, [])

        self.assertEqual(
            ConversationSummary.objects.filter(session=self.session).count(), 1
        )
        self.assertEqual(len(self.summarizer.calls), 1)

    def test_context_retains_complete_tool_call_sequences(self) -> None:
        tool_call: dict[str, object] = {
            "id": "call-1",
            "type": "function",
            "function": {"name": "add", "arguments": '{"a": 2, "b": 3}'},
        }
        Message.objects.create(
            session=self.session,
            role=Message.Role.USER,
            content="Add 2 and 3.",
        )
        Message.objects.create(
            session=self.session,
            role=Message.Role.ASSISTANT,
            content="",
            tool_calls=[tool_call],
        )
        Message.objects.create(
            session=self.session,
            role=Message.Role.TOOL,
            tool_name="add",
            tool_call_id="call-1",
            content='{"result": 5.0}',
        )
        Message.objects.create(
            session=self.session,
            role=Message.Role.ASSISTANT,
            content="The result is 5.",
        )
        self.memory.save_user_message(self.session, "What was that result?")

        context = self.memory.build_context(self.session, [])
        assistant_call = next(
            message for message in context if message.get("tool_calls")
        )
        tool_result = next(message for message in context if message["role"] == "tool")

        self.assertEqual(assistant_call["tool_calls"], [tool_call])
        self.assertEqual(tool_result["tool_call_id"], "call-1")
        self.assertLess(context.index(assistant_call), context.index(tool_result))

    def test_summarization_covers_a_complete_tool_exchange(self) -> None:
        old_user = Message.objects.create(
            session=self.session,
            role=Message.Role.USER,
            content="Historic calculation request " * 60,
        )
        tool_call = {
            "id": "call-1",
            "type": "function",
            "function": {"name": "add", "arguments": '{"a": 2, "b": 3}'},
        }
        assistant_tool_call = Message.objects.create(
            session=self.session,
            role=Message.Role.ASSISTANT,
            content="",
            tool_calls=[tool_call],
        )
        tool_result = Message.objects.create(
            session=self.session,
            role=Message.Role.TOOL,
            tool_name="add",
            tool_call_id="call-1",
            content='{"result": 5.0}',
        )
        old_assistant = Message.objects.create(
            session=self.session,
            role=Message.Role.ASSISTANT,
            content="Calculation complete " * 30,
        )
        self.memory.save_user_message(self.session, "Current question.")

        self.memory.build_context(self.session, [])

        summary = ConversationSummary.objects.get(session=self.session)
        self.assertEqual(
            set(summary.covered_messages.values_list("id", flat=True)),
            {
                old_user.id,
                assistant_tool_call.id,
                tool_result.id,
                old_assistant.id,
            },
        )

    def test_persisting_agent_result_saves_tool_sequence_and_calculation(self) -> None:
        tool_call: dict[str, object] = {
            "id": "call-1",
            "type": "function",
            "function": {"name": "add", "arguments": '{"a": 2, "b": 3}'},
        }
        result = AgentRunResult(
            response="The result is 5.",
            generated_messages=(
                {"role": "assistant", "content": None, "tool_calls": [tool_call]},
                {
                    "role": "tool",
                    "tool_call_id": "call-1",
                    "name": "add",
                    "content": '{"result": 5.0}',
                },
                {"role": "assistant", "content": "The result is 5."},
            ),
            tool_calls=(
                ToolCallOutcome(
                    tool_call_id="call-1",
                    tool_name="add",
                    arguments='{"a": 2, "b": 3}',
                    validated_arguments={"a": 2.0, "b": 3.0},
                    result=5.0,
                    error=None,
                ),
            ),
            iterations=2,
        )

        persisted = self.memory.persist_agent_result(self.session, result)

        self.assertEqual(
            [message.role for message in persisted],
            [Message.Role.ASSISTANT, Message.Role.TOOL, Message.Role.ASSISTANT],
        )
        calculation = CalculationRecord.objects.get(session=self.session)
        self.assertEqual(calculation.operation, CalculationRecord.Operation.ADD)
        self.assertEqual(calculation.operand_a, 2.0)
        self.assertEqual(calculation.operand_b, 3.0)
        self.assertEqual(calculation.result, 5.0)
        self.assertEqual(calculation.message_id, persisted[1].id)

    def test_iteration_limit_persists_partial_tool_exchange(self) -> None:
        tool_call: dict[str, object] = {
            "id": "call-1",
            "type": "function",
            "function": {"name": "add", "arguments": '{"a": 1, "b": 2}'},
        }
        error = AgentIterationLimitError(
            generated_messages=(
                {"role": "assistant", "content": None, "tool_calls": [tool_call]},
                {
                    "role": "tool",
                    "tool_call_id": "call-1",
                    "name": "add",
                    "content": '{"result": 3.0}',
                },
            ),
            tool_calls=(
                ToolCallOutcome(
                    tool_call_id="call-1",
                    tool_name="add",
                    arguments='{"a": 1, "b": 2}',
                    validated_arguments={"a": 1.0, "b": 2.0},
                    result=3.0,
                    error=None,
                ),
            ),
            iterations=1,
        )

        persisted = self.memory.persist_iteration_limit(self.session, error)

        self.assertEqual(len(persisted), 2)
        self.assertEqual(CalculationRecord.objects.get().result, 3.0)

    def test_failed_tool_call_is_persisted_without_a_calculation_record(self) -> None:
        tool_call: dict[str, object] = {
            "id": "call-1",
            "type": "function",
            "function": {"name": "divide", "arguments": '{"a": 1, "b": 0}'},
        }
        result = AgentRunResult(
            response="Cannot divide by zero.",
            generated_messages=(
                {"role": "assistant", "content": None, "tool_calls": [tool_call]},
                {
                    "role": "tool",
                    "tool_call_id": "call-1",
                    "name": "divide",
                    "content": '{"error": "Cannot divide by zero."}',
                },
                {"role": "assistant", "content": "Cannot divide by zero."},
            ),
            tool_calls=(
                ToolCallOutcome(
                    tool_call_id="call-1",
                    tool_name="divide",
                    arguments='{"a": 1, "b": 0}',
                    validated_arguments=None,
                    result=None,
                    error="Cannot divide by zero.",
                ),
            ),
            iterations=2,
        )

        self.memory.persist_agent_result(self.session, result)

        self.assertEqual(
            Message.objects.filter(
                session=self.session, role=Message.Role.TOOL
            ).count(),
            1,
        )
        self.assertFalse(
            CalculationRecord.objects.filter(session=self.session).exists()
        )

    def test_incomplete_tool_sequence_rolls_back_persistence(self) -> None:
        result = AgentRunResult(
            response="unreachable",
            generated_messages=(
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "type": "function",
                            "function": {
                                "name": "add",
                                "arguments": '{"a": 1, "b": 2}',
                            },
                        }
                    ],
                },
            ),
            tool_calls=(),
            iterations=1,
        )

        with self.assertRaises(ValueError):
            self.memory.persist_agent_result(self.session, result)

        self.assertFalse(Message.objects.filter(session=self.session).exists())
