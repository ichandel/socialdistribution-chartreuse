from django.urls import path

from .views import commented_collection, commented_detail, entry_comments, inbox

urlpatterns = [
    path(
        "authors/<uuid:author_serial>/entries/<str:entry_serial>/comments",
        entry_comments,
        name="entry-comments",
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
        "authors/<uuid:author_serial>/inbox",
        inbox,
        name="author-inbox",
    ),
]
