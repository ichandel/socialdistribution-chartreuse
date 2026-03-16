from django.urls import path

from .views import (
    author_list_page,
    author_profile_image,
    author_profile_page,
    edit_profile_page,
    my_profile_page,
    sync_github_view,
)

urlpatterns = [
    path("profile/", my_profile_page, name="my-profile-page"),
    path("profile/edit/", edit_profile_page, name="author-edit-profile"),
    path("profile/sync-github/", sync_github_view, name="sync-github"),
    path("authors/", author_list_page, name="author-list-page"),
    path("authors/<uuid:author_id>/image/", author_profile_image, name="author-profile-image"),
    path("authors/<uuid:author_id>/", author_profile_page, name="author-profile-page"),
]
