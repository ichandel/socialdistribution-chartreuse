from django.urls import path

from .views import (
    follow_remote,
    follow_request_approve,
    follow_request_deny,
    follow_requests_page,
    follow_web_create,
    follow_web_delete,
)

urlpatterns = [
    path(
        "follow/<uuid:author_id>/",
        follow_web_create,
        name="follow-create",
    ),
    path(
        "unfollow/<uuid:author_id>/",
        follow_web_delete,
        name="follow-delete",
    ),
    path(
        "follow-requests/",
        follow_requests_page,
        name="follow-requests-page",
    ),
    path(
        "follow-requests/<uuid:request_id>/approve/",
        follow_request_approve,
        name="follow-request-approve",
    ),
    path(
        "follow-requests/<uuid:request_id>/deny/",
        follow_request_deny,
        name="follow-request-deny",
    ),
    path(
        "follow-remote/",
        follow_remote,
        name="follow-remote",
    ),
]
