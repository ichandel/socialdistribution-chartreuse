from django.db import models


class RemoteNode(models.Model):
    display_name = models.CharField(max_length=200)
    api_base_url = models.URLField(
        unique=True,
        help_text="Base API URL, e.g. https://node2.herokuapp.com/api/",
    )
    outbound_username = models.CharField(
        max_length=200,
        help_text="Must match a Django username on the REMOTE node (that node checks it for inbox Basic Auth).",
    )
    outbound_password = models.CharField(
        max_length=200,
        help_text="Password for that user on the REMOTE node.",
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
