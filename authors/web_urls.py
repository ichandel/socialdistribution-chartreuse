from django.urls import path

from .views import author_profile_page

urlpatterns = [
    path("authors/<uuid:author_id>/", author_profile_page, name="author-profile-page"),
]
