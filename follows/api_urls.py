from django.urls import path

from .views import (
    follow_action,
    follow_request_detail,
    follow_requests_list,
    followers_list,
    following_list,
    friends_list,
    check_follower,
)

urlpatterns = [
    path("authors/<uuid:author_id>/followers/", followers_list, name="api-followers"),
    path("authors/<uuid:author_id>/followers", followers_list),
    path("authors/<uuid:author_id>/followers/<uuid:foreign_author_id>/", check_follower, name="api-check-follower"),
    path("authors/<uuid:author_id>/followers/<uuid:foreign_author_id>", check_follower),
    path("authors/<uuid:author_id>/following/", following_list, name="api-following"),
    path("authors/<uuid:author_id>/following", following_list),
    path("authors/<uuid:author_id>/friends/", friends_list, name="api-friends"),
    path("authors/<uuid:author_id>/friends", friends_list),
    path("authors/<uuid:author_id>/follow/", follow_action, name="api-follow-action"),
    path("authors/<uuid:author_id>/follow", follow_action),
    path("follow-requests/", follow_requests_list, name="api-follow-requests-list"),
    path("follow-requests", follow_requests_list),
    path("follow-requests/<uuid:request_id>/", follow_request_detail, name="api-follow-request-detail"),
    path("follow-requests/<uuid:request_id>", follow_request_detail),
]
