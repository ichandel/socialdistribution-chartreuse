from django.contrib import admin

from .models import RemoteNode


@admin.register(RemoteNode)
class RemoteNodeAdmin(admin.ModelAdmin):
    list_display = ("display_name", "api_base_url", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("display_name", "api_base_url")
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "display_name",
                    "api_base_url",
                    "username",
                    "password",
                    "is_active",
                )
            },
        ),
    )
