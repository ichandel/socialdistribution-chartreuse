import uuid

from django.conf import settings
from django.db import models


class Author(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="author_profile",
    )
    fqid = models.URLField(
        unique=True,
        blank=True,
        help_text="Fully qualified URL identity for this author.",
    )
    host = models.URLField(blank=True)
    display_name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    github = models.URLField(blank=True)
    profile_image = models.ImageField(upload_to="profiles/", blank=True, null=True)
    page = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at"], name="author_created_desc_idx"),
            models.Index(fields=["display_name"], name="author_display_name_idx"),
        ]

    def __str__(self):
        return self.display_name

    def get_api_url(self):
        return f"{self.host.rstrip('/')}/api/authors/{self.id}"

    def get_profile_url(self):
        return f"{self.host.rstrip('/')}/authors/{self.id}"

    def save(self, *args, **kwargs):
        if not self.host:
            self.host = "http://127.0.0.1:8000/"
        if not self.fqid:
            self.fqid = self.get_api_url()
        if not self.page:
            self.page = self.get_profile_url()
        super().save(*args, **kwargs)
