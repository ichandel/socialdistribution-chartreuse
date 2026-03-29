import json

from django.contrib import admin
from django.utils.html import format_html

from .models import RemoteNode, RequestLog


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


def _pretty_payload(payload):
    """Return an HTML-safe, indented JSON block or a dash if empty."""
    if payload is None:
        return "—"
    try:
        text = json.dumps(payload, indent=2, ensure_ascii=False)
    except (TypeError, ValueError):
        text = str(payload)
    return format_html(
        '<pre style="white-space:pre-wrap;word-break:break-all;'
        'font-size:0.82rem;max-height:420px;overflow-y:auto;'
        'background:#f8f9fa;padding:0.5rem;border-radius:4px;">{}</pre>',
        text,
    )


@admin.register(RequestLog)
class RequestLogAdmin(admin.ModelAdmin):
    list_display = (
        "timestamp",
        "direction_badge",
        "method",
        "sender_url_short",
        "receiver_url_short",
        "payload_type_col",
        "status_badge",
        "http_status_code",
    )
    list_filter = ("direction", "status", "method")
    search_fields = ("sender_url", "receiver_url", "error_detail")
    date_hierarchy = "timestamp"
    ordering = ("-timestamp",)
    list_per_page = 50

    readonly_fields = (
        "timestamp",
        "direction",
        "method",
        "sender_url",
        "receiver_url",
        "status",
        "http_status_code",
        "error_detail",
        "payload_pretty",
    )

    fieldsets = (
        (
            "Request",
            {
                "fields": (
                    "timestamp",
                    "direction",
                    "method",
                    "sender_url",
                    "receiver_url",
                )
            },
        ),
        (
            "Outcome",
            {
                "fields": (
                    "status",
                    "http_status_code",
                    "error_detail",
                )
            },
        ),
        (
            "Payload",
            {
                "fields": ("payload_pretty",),
                "classes": ("collapse",),
                "description": "Full JSON payload sent or received.",
            },
        ),
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    # ── custom columns ────────────────────────────────────────────────

    @admin.display(description="Direction")
    def direction_badge(self, obj):
        colour = "#16a34a" if obj.direction == RequestLog.DIRECTION_INBOUND else "#2563eb"
        label = "⬇ Inbound" if obj.direction == RequestLog.DIRECTION_INBOUND else "⬆ Outbound"
        return format_html(
            '<span style="color:{};font-weight:600;">{}</span>', colour, label
        )

    @admin.display(description="Status")
    def status_badge(self, obj):
        colour = "#16a34a" if obj.status == RequestLog.STATUS_SUCCESS else "#dc2626"
        return format_html(
            '<span style="color:{};font-weight:600;">{}</span>',
            colour,
            obj.status.upper(),
        )

    @admin.display(description="Sender")
    def sender_url_short(self, obj):
        s = obj.sender_url or "—"
        short = s[:60] + "…" if len(s) > 60 else s
        return format_html('<span title="{}">{}</span>', s, short)

    @admin.display(description="Receiver")
    def receiver_url_short(self, obj):
        s = obj.receiver_url or "—"
        short = s[:60] + "…" if len(s) > 60 else s
        return format_html('<span title="{}">{}</span>', s, short)

    @admin.display(description="Type")
    def payload_type_col(self, obj):
        if isinstance(obj.payload, dict):
            return obj.payload.get("type", "—")
        return "—"

    @admin.display(description="Payload (JSON)")
    def payload_pretty(self, obj):
        return _pretty_payload(obj.payload)
