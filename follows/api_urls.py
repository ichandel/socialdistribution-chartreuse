from django.urls import path

from .views import follow_action, followers_list, following_list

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
]
