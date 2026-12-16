"""HTTP layer for the conversations API."""

from uuid import UUID

from celery.exceptions import OperationalError
from django.urls import reverse
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from conversations.models import BackgroundTaskRun, ConversationSession
from conversations.serializers import (
    BackgroundTaskEventSerializer,
    ConversationSessionSerializer,
    CreateSessionSerializer,
    MessageSerializer,
    RenameSessionSerializer,
    SendMessageRequestSerializer,
)
from conversations.services.application import (
    ConversationApplicationService,
    SessionNotFoundError,
)
from conversations.tasks import enqueue_message_task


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
            run = enqueue_message_task(
                session,
                request_serializer.validated_data["content"],
            )
        except OperationalError:
            return _error_response(
                "task_queue_unavailable",
                "The message could not be queued. Please try again.",
                status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        status_url = reverse(
            "conversations:message-job-detail",
            kwargs={"session_id": session.id, "run_id": run.id},
        )
        return Response(
            {
                "run_id": run.id,
                "session_id": session.id,
                "status": run.status,
                "status_url": status_url,
            },
            status=status.HTTP_202_ACCEPTED,
            headers={"Location": status_url},
        )


class SessionMessageJobDetailView(APIView):
    def get(self, request: Request, session_id: UUID, run_id: UUID) -> Response:
        service = ConversationApplicationService()
        session = _get_session_response(service, session_id)
        if isinstance(session, Response):
            return session

        run = BackgroundTaskRun.objects.filter(
            id=run_id,
            session=session,
        ).first()
        if run is None:
            return _error_response(
                "task_not_found",
                "Message task was not found.",
                status.HTTP_404_NOT_FOUND,
            )

        try:
            after = int(request.query_params.get("after", "0"))
        except ValueError:
            return _error_response(
                "validation_error",
                "The event cursor must be a non-negative integer.",
                status.HTTP_400_BAD_REQUEST,
            )
        if after < 0:
            return _error_response(
                "validation_error",
                "The event cursor must be a non-negative integer.",
                status.HTTP_400_BAD_REQUEST,
            )

        events = list(run.events.filter(sequence__gt=after))
        next_cursor = events[-1].sequence if events else after
        return Response(
            {
                "run_id": run.id,
                "session_id": session.id,
                "status": run.status,
                "events": BackgroundTaskEventSerializer(events, many=True).data,
                "next_cursor": next_cursor,
                "result": run.result,
                "error": run.error_message or None,
            }
        )
