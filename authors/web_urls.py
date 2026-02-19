from django.urls import path

from .views import author_profile_page, edit_profile_page, my_profile_page

urlpatterns = [
    path("profile/", my_profile_page, name="my-profile-page"),
    path("profile/edit/", edit_profile_page, name="author-edit-profile"),
    path("authors/<uuid:author_id>/", author_profile_page, name="author-profile-page"),
]
