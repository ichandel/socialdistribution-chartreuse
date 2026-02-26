from django.urls import path

from .views import author_detail, author_list, healthcheck

urlpatterns = [
    path("health/", healthcheck, name="healthcheck"),
    path("authors/", author_list, name="author-list"),
    path("authors/<uuid:author_id>/", author_detail, name="author-detail"),
]
