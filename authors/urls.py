from django.urls import path

from .views import api_github_sync, author_detail, author_list, healthcheck

urlpatterns = [
    path("health/", healthcheck, name="healthcheck"),
    path("health", healthcheck),
    path("authors/", author_list, name="author-list"),
    path("authors", author_list),
    path("authors/<uuid:author_id>/", author_detail, name="author-detail"),
    path("authors/<uuid:author_id>", author_detail),
    path("authors/<uuid:author_id>/github-sync/", api_github_sync, name="api-github-sync"),
    path("authors/<uuid:author_id>/github-sync", api_github_sync),
]
