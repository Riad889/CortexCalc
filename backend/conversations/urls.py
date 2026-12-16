from django.urls import path

from conversations.views import (
    SessionCollectionView,
    SessionDetailView,
    SessionMessageJobDetailView,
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
        "sessions/<uuid:session_id>/messages/jobs/<uuid:run_id>/",
        SessionMessageJobDetailView.as_view(),
        name="message-job-detail",
    ),
]
