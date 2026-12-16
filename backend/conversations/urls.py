from django.urls import path

from conversations.views import (
    SessionCollectionView,
    SessionDetailView,
    SessionMessageStreamView,
    SessionMessagesView,
)

app_name = "conversations"

urlpatterns = [
    path("sessions/", SessionCollectionView.as_view(), name="session-list-create"),
    path(
        "sessions/<uuid:session_id>/",
        SessionDetailView.as_view(),
        name="session-detail",
    ),
    path(
        "sessions/<uuid:session_id>/messages/",
        SessionMessagesView.as_view(),
        name="session-messages",
    ),
    path(
        "sessions/<uuid:session_id>/messages/stream/",
        SessionMessageStreamView.as_view(),
        name="session-message-stream",
    ),
]
