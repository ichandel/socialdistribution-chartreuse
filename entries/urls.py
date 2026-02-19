from django.urls import path

from .views import entry_create, entry_delete, entry_edit, entry_list

urlpatterns = [
    path("", entry_list, name="entry-list"),
    path("new/", entry_create, name="entry-create"),
    path("<int:entry_id>/edit/", entry_edit, name="entry-edit"),
    path("<int:entry_id>/delete/", entry_delete, name="entry-delete"),
]
