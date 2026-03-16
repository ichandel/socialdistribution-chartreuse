from django.contrib import admin
from django.contrib.auth import get_user_model

from .models import Author
# Ishaan Chandel: Used ChatGPT 5.2 for logic behind these functions and how to interact with the Django Admin Panel,
# March 16, 2026. "How do I interact and edit features of the Django Admin Panel?" https://chatgpt.com/

@admin.action(description="Approve selected authors (activate their accounts)")
def approve_authors(modeladmin, request, queryset):
    user_ids = list(queryset.values_list("user_id", flat=True))
    get_user_model().objects.filter(id__in=user_ids).update(is_active=True)


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ("display_name", "user", "host", "get_is_active", "created_at")
    list_filter = ("user__is_active",)
    search_fields = ("display_name", "user__username", "fqid")
    actions = [approve_authors]

    def get_is_active(self, obj):
        return obj.user.is_active if obj.user else False
    get_is_active.boolean = True
    get_is_active.short_description = "Active"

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
