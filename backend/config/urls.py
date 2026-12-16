from django.urls import URLPattern, include, path

urlpatterns: list[URLPattern] = [
    path("api/v1/", include("conversations.urls")),
]
