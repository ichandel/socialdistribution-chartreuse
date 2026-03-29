from django.db import models


class RemoteNode(models.Model):
    display_name = models.CharField(max_length=200)
    api_base_url = models.URLField(
        unique=True,
        help_text="Base API URL of the remote node, e.g. https://node2.herokuapp.com/api/",
    )
    username = models.CharField(
        max_length=200,
        help_text="Username for HTTP Basic Auth with this node (must match the partner node's RemoteNode row).",
    )
    password = models.CharField(
        max_length=200,
        help_text="Password for HTTP Basic Auth; must match the partner node's RemoteNode row.",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Uncheck to stop sharing with this node.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_name"]

    def __str__(self):
        return f"{self.display_name} ({self.api_base_url})"

    def save(self, *args, **kwargs):
        self.api_base_url = self.api_base_url.rstrip("/") + "/"
        super().save(*args, **kwargs)


class RequestLog(models.Model):
    DIRECTION_INBOUND = "inbound"
    DIRECTION_OUTBOUND = "outbound"
    DIRECTION_CHOICES = [
        (DIRECTION_INBOUND, "Inbound"),
        (DIRECTION_OUTBOUND, "Outbound"),
    ]

    STATUS_SUCCESS = "success"
    STATUS_FAILURE = "failure"
    STATUS_CHOICES = [
        (STATUS_SUCCESS, "Success"),
        (STATUS_FAILURE, "Failure"),
    ]

    direction = models.CharField(max_length=8, choices=DIRECTION_CHOICES, db_index=True)
    method = models.CharField(max_length=10)
    sender_url = models.TextField(
        help_text="For outbound: this node's base URL. For inbound: the remote node's API base URL (derived from auth credentials)."
    )
    receiver_url = models.TextField(
        help_text="For outbound: the remote inbox/endpoint URL. For inbound: this node's inbox URL."
    )
    payload = models.JSONField(null=True, blank=True)
    status = models.CharField(max_length=8, choices=STATUS_CHOICES, db_index=True)
    http_status_code = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text="HTTP status code returned. Null on connection errors (outbound) or pre-response failures (inbound).",
    )
    error_detail = models.TextField(
        blank=True,
        help_text="Exception message or truncated response body on failure.",
    )
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-timestamp"]
        verbose_name = "Request Log"
        verbose_name_plural = "Request Logs"

    def __str__(self):
        return f"[{self.direction.upper()}] {self.method} {self.receiver_url} → {self.status} ({self.timestamp:%Y-%m-%d %H:%M:%S})"
