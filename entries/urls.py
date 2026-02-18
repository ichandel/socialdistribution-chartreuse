from django.urls import path

from .views import entry_create, entry_list

urlpatterns = [
    path("", entry_list, name="entry-list"),
    path("new/", entry_create, name="entry-create"),
]
