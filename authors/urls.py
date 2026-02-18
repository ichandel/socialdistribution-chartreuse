from django.urls import path

from .views import author_detail, healthcheck

urlpatterns = [
    path("health/", healthcheck, name="healthcheck"),
    path("authors/<uuid:author_id>/", author_detail, name="author-detail"),
]
