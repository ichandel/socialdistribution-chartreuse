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
    github = models.URLField(blank=True)
    profile_image = models.URLField(blank=True)
    page = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.display_name
