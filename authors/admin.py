from django.contrib import admin
from django.contrib.auth import get_user_model

from .models import Author


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ("display_name", "user", "host", "created_at")
    search_fields = ("display_name", "user__username", "fqid")

    # Ishaan Chandel: Used ChatGPT 5.2 for logic behind the following 2 functions, March 16, 2026.
    # "How do I edit the Django Admin Panel delete button execution?" https://chatgpt.com/
    def delete_model(self, request, obj):
        # removing an unwanted author from admin should also remove the tied local user objects
        user = obj.user
        if user:
            user.delete()
            return
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        # bulk-delete through admin actions should remove linked user objects too
        user_ids = list(queryset.values_list("user_id", flat=True))
        if user_ids:
            get_user_model().objects.filter(id__in=user_ids).delete()
            return
        super().delete_queryset(request, queryset)
