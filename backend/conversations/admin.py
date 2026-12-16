from django.contrib import admin

from conversations.models import (
    CalculationRecord,
    ConversationSession,
    ConversationSummary,
    Message,
)

admin.site.register(
    [ConversationSession, Message, CalculationRecord, ConversationSummary]
)
