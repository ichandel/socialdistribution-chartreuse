from django.contrib import admin

from .models import Entry


@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "visibility", "published_at", "is_deleted")
    list_filter = ("visibility", "is_deleted")
    search_fields = ("title", "author__display_name")
