from django.db import models
from django.utils import timezone

from authors.models import Author


class Entry(models.Model):
    CONTENT_TYPE_CHOICES = [
        ("text/plain", "Plain Text"),
        ("text/markdown", "Markdown"),
        ("image/png", "PNG Image"),
        ("image/jpeg", "JPEG Image"),
    ]
    VISIBILITY_CHOICES = [
        ("PUBLIC", "Public"),
        ("UNLISTED", "Unlisted"),
        ("FRIENDS", "Friends Only"),
    ]

    id = models.BigAutoField(primary_key=True)
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="entries")
    title = models.CharField(max_length=200)
    content = models.TextField(blank=True, default="")
    # Legacy disk-backed field kept temporarily for migration compatibility.
    image = models.ImageField(upload_to="entries/", blank=True, null=True)
    image_data = models.BinaryField(blank=True, null=True)
    image_name = models.CharField(max_length=255, blank=True, default="")
    content_type = models.CharField(
        max_length=30,
        choices=CONTENT_TYPE_CHOICES,
        default="text/plain",
    )
    visibility = models.CharField(
        max_length=20,
        choices=VISIBILITY_CHOICES,
        default="PUBLIC",
    )
    published_at = models.DateTimeField(default=timezone.now)
    is_deleted = models.BooleanField(default=False)
    # Full URL ID from remote node; null for locally created entries.
    fqid = models.URLField(max_length=500, unique=True, null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # US-04: stable id used to deduplicate GitHub-sourced entries; null for regular entries
    source_id = models.CharField(max_length=200, blank=True, null=True, unique=True, db_index=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]
        indexes = [
            models.Index(
                fields=["visibility", "is_deleted", "-published_at"],
                name="entry_vis_del_pub_idx",
            ),
            models.Index(
                fields=["author", "is_deleted", "-published_at"],
                name="entry_author_del_pub_idx",
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def has_image(self):
        return bool(self.image_data) or bool(self.image)

    def set_image_from_upload(self, uploaded_file):
        if not uploaded_file:
            return
        uploaded_file.seek(0)
        self.image_data = uploaded_file.read()
        self.image_name = uploaded_file.name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        self.image = None

    def clear_image(self):
        self.image_data = None
        self.image_name = ""
        self.image = None

    def save(self, *args, **kwargs):
        # Avoid writing newly uploaded entry images to filesystem storage.
        if self.image and hasattr(self.image, "_committed") and not self.image._committed:
            uploaded = self.image.file
            uploaded.seek(0)
            self.image_data = uploaded.read()
            self.image_name = (self.image.name or "").rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            self.image = None
        super().save(*args, **kwargs)
