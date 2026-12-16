"""HTTP layer for the conversations API.

This module accepts or rejects requests, then delegates all conversation work
to ConversationApplicationService. It should not contain database or LLM
logic.
"""

import json
from uuid import UUID

from django.http import StreamingHttpResponse
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from agent.exceptions import AgentError, ContextWindowExceeded, LLMError
from agent.orchestration import AgentEvent
from agent.summarization import SummarizationError
from agent.token_counter import TokenCounterConfigurationError
from conversations.models import ConversationSession
from conversations.serializers import (
    ConversationSessionSerializer,
    CreateSessionSerializer,
    MessageSerializer,
    RenameSessionSerializer,
    SendMessageRequestSerializer,
    SendMessageResponseSerializer,
)
from conversations.services.application import (
    ConversationApplicationService,
    SessionNotFoundError,
)


def _error_response(
    code: str,
    message: str,
    status_code: int,
    details: object | None = None,
) -> Response:
    error: dict[str, object] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return Response({"error": error}, status=status_code)


def _get_session_response(
    service: ConversationApplicationService,
    session_id: UUID,
) -> ConversationSession | Response:
    try:
        return service.get_session(session_id)
    except SessionNotFoundError:
        return _error_response(
            "session_not_found",
            "Conversation session was not found.",
            status.HTTP_404_NOT_FOUND,
        )


class SessionCollectionView(APIView):
    def post(self, request: Request) -> Response:
        serializer = CreateSessionSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(
                "validation_error",
                "The request body is invalid.",
                status.HTTP_400_BAD_REQUEST,
                serializer.errors,
            )
        session = ConversationApplicationService().create_session()
        return Response(
            ConversationSessionSerializer(session).data,
            status=status.HTTP_201_CREATED,
        )


class SessionDetailView(APIView):
    def get(self, request: Request, session_id: UUID) -> Response:
        service = ConversationApplicationService()
        session = _get_session_response(service, session_id)
        if isinstance(session, Response):
            return session
        return Response(ConversationSessionSerializer(session).data)

    def delete(self, request: Request, session_id: UUID) -> Response:
        service = ConversationApplicationService()
        session = _get_session_response(service, session_id)
        if isinstance(session, Response):
            return session
        service.delete_session(session)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def patch(self, request: Request, session_id: UUID) -> Response:
        service = ConversationApplicationService()
        session = _get_session_response(service, session_id)
        if isinstance(session, Response):
            return session
        serializer = RenameSessionSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(
                "validation_error",
                "The request body is invalid.",
                status.HTTP_400_BAD_REQUEST,
                serializer.errors,
            )
        service.rename_session(session, serializer.validated_data["title"])
        return Response(ConversationSessionSerializer(session).data)


class MessagePagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 100


class SessionMessagesView(generics.GenericAPIView):
    serializer_class = MessageSerializer
    pagination_class = MessagePagination

    def get(self, request: Request, session_id: UUID) -> Response:
        service = ConversationApplicationService()
        session = _get_session_response(service, session_id)
        if isinstance(session, Response):
            return session
        messages = service.list_messages(session)
        page = self.paginate_queryset(messages)
        if page is not None:
            return self.get_paginated_response(
                self.get_serializer(page, many=True).data
            )
        return Response(self.get_serializer(messages, many=True).data)

    def post(self, request: Request, session_id: UUID) -> Response:
        request_serializer = SendMessageRequestSerializer(data=request.data)
        if not request_serializer.is_valid():
            return _error_response(
                "validation_error",
                "The request body is invalid.",
                status.HTTP_400_BAD_REQUEST,
                request_serializer.errors,
            )

        service = ConversationApplicationService()
        session = _get_session_response(service, session_id)
        if isinstance(session, Response):
            return session

        try:
            result = service.send_message(
                session,
                request_serializer.validated_data["content"],
            )
        except ContextWindowExceeded as exc:
            return _error_response(
                "context_window_exceeded",
                str(exc),
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )
        except AgentError as exc:
            return _error_response(
                "agent_error",
                str(exc),
                status.HTTP_502_BAD_GATEWAY,
            )
        except (LLMError, SummarizationError) as exc:
            return _error_response(
                "llm_error",
                str(exc),
                status.HTTP_502_BAD_GATEWAY,
            )
        except TokenCounterConfigurationError as exc:
            return _error_response(
                "configuration_error",
                str(exc),
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        tool_activity = [
            {
                "tool_call_id": outcome.tool_call_id,
                "tool_name": outcome.tool_name,
                "arguments": outcome.arguments,
                "status": "failed" if outcome.error is not None else "completed",
                "result": outcome.result,
                "error": outcome.error,
            }
            for outcome in result.tool_calls
        ]
        response_data = {
            "session_id": session.id,
            "response": result.response,
            "messages": [result.user_message, *result.generated_messages],
            "tool_activity": tool_activity,
        }
        return Response(SendMessageResponseSerializer(response_data).data)


class SessionMessageStreamView(APIView):
    def post(
        self, request: Request, session_id: UUID
    ) -> Response | StreamingHttpResponse:
        request_serializer = SendMessageRequestSerializer(data=request.data)
        if not request_serializer.is_valid():
            return _error_response(
                "validation_error",
                "The request body is invalid.",
                status.HTTP_400_BAD_REQUEST,
                request_serializer.errors,
            )

        service = ConversationApplicationService()
        session = _get_session_response(service, session_id)
        if isinstance(session, Response):
            return session

        events = service.stream_message(
            session,
            request_serializer.validated_data["content"],
        )
        response = StreamingHttpResponse(
            (self._format_event(event) for event in events),
            content_type="text/event-stream",
        )
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response

    @staticmethod
    def _format_event(event: AgentEvent) -> str:
        data = json.dumps(
            event.data,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        return f"event: {event.name}\ndata: {data}\n\n"
