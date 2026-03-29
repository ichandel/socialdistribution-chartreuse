from django.urls import path

from .api_views import author_entries, author_entry_detail

urlpatterns = [
    path("authors/<uuid:author_id>/entries", author_entries, name="api-author-entries"),
    path("authors/<uuid:author_id>/entries/", author_entries),
    path(
        "authors/<uuid:author_id>/entries/<int:entry_serial>",
        author_entry_detail,
        name="api-author-entry-detail",
    ),
    path(
        "authors/<uuid:author_id>/entries/<int:entry_serial>/",
        author_entry_detail,
    ),
]
