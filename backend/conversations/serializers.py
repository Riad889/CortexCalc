from rest_framework import serializers

from conversations.models import (
    BackgroundTaskEvent,
    ConversationSession,
    Message,
)


class CreateSessionSerializer(serializers.Serializer):
    pass


class ConversationSessionSerializer(serializers.ModelSerializer):
    message_count = serializers.SerializerMethodField()

    class Meta:
        model = ConversationSession
        fields = ["id", "title", "created_at", "updated_at", "message_count"]
        read_only_fields = fields

    def get_message_count(self, instance: ConversationSession) -> int:
        return instance.messages.count()


class RenameSessionSerializer(serializers.Serializer):
    title = serializers.CharField(
        max_length=80, allow_blank=False, trim_whitespace=True
    )


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = [
            "id",
            "role",
            "content",
            "tool_calls",
            "tool_name",
            "tool_call_id",
            "created_at",
        ]
        read_only_fields = fields


class SendMessageRequestSerializer(serializers.Serializer):
    content = serializers.CharField(allow_blank=False, trim_whitespace=True)


class BackgroundTaskEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = BackgroundTaskEvent
        fields = ["sequence", "name", "data"]
        read_only_fields = fields
