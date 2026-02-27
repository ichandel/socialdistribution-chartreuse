from django.urls import path

from .views import (
    comment_likes,
    commented_collection,
    commented_detail,
    entry_comments,
    entry_likes,
    inbox,
    liked_collection,
    liked_detail,
)

urlpatterns = [
    path(
        "authors/<uuid:author_serial>/entries/<str:entry_serial>/comments",
        entry_comments,
        name="entry-comments",
    ),
    path(
        "authors/<uuid:author_serial>/entries/<str:entry_serial>/comments/<str:comment_serial>/likes",
        comment_likes,
        name="comment-likes",
    ),
    path(
        "authors/<uuid:author_serial>/entries/<str:entry_serial>/likes",
        entry_likes,
        name="entry-likes",
    ),
    path(
        "authors/<uuid:author_serial>/commented",
        commented_collection,
        name="commented-collection",
    ),
    path(
        "authors/<uuid:author_serial>/commented/<str:comment_serial>",
        commented_detail,
        name="commented-detail",
    ),
    path(
        "authors/<uuid:author_serial>/liked",
        liked_collection,
        name="liked-collection",
    ),
    path(
        "authors/<uuid:author_serial>/liked/<str:like_serial>",
        liked_detail,
        name="liked-detail",
    ),
    path(
        "authors/<uuid:author_serial>/inbox",
        inbox,
        name="author-inbox",
    ),
]
