from django.test import TestCase
from django.db import IntegrityError, transaction

from .models import (
    CalculationRecord,
    ConversationSession,
    ConversationSummary,
    Message,
)


class ConversationModelTests(TestCase):
    def test_sessions_have_distinct_uuids_and_isolated_messages(self) -> None:
        first_session = ConversationSession.objects.create()
        second_session = ConversationSession.objects.create()
        Message.objects.create(
            session=first_session,
            role=Message.Role.USER,
            content="What is 2 + 2?",
        )

        self.assertNotEqual(first_session.id, second_session.id)
        self.assertEqual(first_session.messages.count(), 1)
        self.assertEqual(second_session.messages.count(), 0)

    def test_tool_messages_require_call_metadata(self) -> None:
        session = ConversationSession.objects.create()

        for tool_name, tool_call_id in ((None, None), ("", "")):
            with self.subTest(tool_name=tool_name, tool_call_id=tool_call_id):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        Message.objects.create(
                            session=session,
                            role=Message.Role.TOOL,
                            tool_name=tool_name,
                            tool_call_id=tool_call_id,
                        )

    def test_tool_call_ids_are_unique_within_a_session(self) -> None:
        session = ConversationSession.objects.create()
        Message.objects.create(
            session=session,
            role=Message.Role.TOOL,
            tool_name="add",
            tool_call_id="call-1",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Message.objects.create(
                    session=session,
                    role=Message.Role.TOOL,
                    tool_name="add",
                    tool_call_id="call-1",
                )

    def test_deleting_session_cascades_to_related_records(self) -> None:
        session = ConversationSession.objects.create()
        tool_message = Message.objects.create(
            session=session,
            role=Message.Role.TOOL,
            tool_name="add",
            tool_call_id="call-1",
            content="4",
        )
        calculation = CalculationRecord.objects.create(
            session=session,
            message=tool_message,
            tool_call_id="call-1",
            operation=CalculationRecord.Operation.ADD,
            operand_a=2.0,
            operand_b=2.0,
            result=4.0,
        )
        summary = ConversationSummary.objects.create(
            session=session,
            content="The user asked to add two and two.",
            token_count=9,
        )
        summary.covered_messages.add(tool_message)
        session_id = session.id
        message_id = tool_message.id
        calculation_id = calculation.id
        summary_id = summary.id

        session.delete()

        self.assertFalse(ConversationSession.objects.filter(id=session_id).exists())
        self.assertFalse(Message.objects.filter(id=message_id).exists())
        self.assertFalse(CalculationRecord.objects.filter(id=calculation_id).exists())
        self.assertFalse(ConversationSummary.objects.filter(id=summary_id).exists())
