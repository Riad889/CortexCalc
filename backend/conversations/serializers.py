from rest_framework import serializers

from conversations.models import ConversationSession, Message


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


class ToolActivitySerializer(serializers.Serializer):
    tool_call_id = serializers.CharField()
    tool_name = serializers.CharField()
    arguments = serializers.CharField()
    status = serializers.ChoiceField(choices=["completed", "failed"])
    result = serializers.FloatField(allow_null=True)
    error = serializers.CharField(allow_null=True)


class SendMessageResponseSerializer(serializers.Serializer):
    session_id = serializers.UUIDField()
    response = serializers.CharField()
    messages = MessageSerializer(many=True)
    tool_activity = ToolActivitySerializer(many=True)
