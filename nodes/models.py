from django.db import models


class RemoteNode(models.Model):
    display_name = models.CharField(max_length=200)
    api_base_url = models.URLField(
        unique=True,
        help_text="Base API URL of the remote node, e.g. https://node2.herokuapp.com/api/",
    )
    password = models.CharField(
        max_length=200,
        help_text="Shared password for this node connection. Must be the same on both sides.",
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
