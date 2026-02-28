from django.contrib import admin

from .models import FollowRequest


@admin.register(FollowRequest)
class FollowRequestAdmin(admin.ModelAdmin):
    list_display = ["actor", "object", "status", "created_at"]
    list_filter = ["status"]
    search_fields = ["actor__display_name", "object__display_name"]
    ordering = ["-created_at"]
