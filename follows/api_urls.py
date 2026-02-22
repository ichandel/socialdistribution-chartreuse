from django.urls import path

from .views import (
    follow_action,
    follow_request_detail,
    follow_requests_list,
    followers_list,
    following_list,
)

urlpatterns = [
    path(
        "authors/<uuid:author_id>/followers/",
        followers_list,
        name="api-followers",
    ),
    path(
        "authors/<uuid:author_id>/following/",
        following_list,
        name="api-following",
    ),
    path(
        "authors/<uuid:author_id>/follow/",
        follow_action,
        name="api-follow-action",
    ),
    path(
        "follow-requests/",
        follow_requests_list,
        name="api-follow-requests-list",
    ),
    path(
        "follow-requests/<uuid:request_id>/",
        follow_request_detail,
        name="api-follow-request-detail",
    ),
]
