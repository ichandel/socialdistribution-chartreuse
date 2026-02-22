from django.urls import path

from .views import follow_web_create, follow_web_delete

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
]
