from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


def _contains_array(value):
    if isinstance(value, (list, tuple, set)):
        return True
    if isinstance(value, dict):
        return any(_contains_array(item) for item in value.values())
    return False


def _validate_author_snapshot(value):
    if not isinstance(value, dict):
        raise ValidationError("author_data must be a JSON object, not an array/value.")
    if _contains_array(value):
        raise ValidationError("author_data must not contain arrays at any depth.")


class Comment(models.Model):
    id = models.CharField(max_length=500, primary_key=True)
    author_data = models.JSONField()
    local_author = models.ForeignKey(
        "authors.Author",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    comment = models.TextField()
    contentType = models.CharField(max_length=50, default="text/plain")
    published = models.DateTimeField(default=timezone.now)
    entry_fqid = models.CharField(max_length=500)

    class Meta:
        ordering = ["-published"]
        indexes = [
            models.Index(fields=["entry_fqid", "-published"], name="comment_entry_pub_idx"),
            models.Index(
                fields=["local_author", "-published"], name="comment_author_pub_idx"
            ),
        ]

    def clean(self):
        super().clean()
        _validate_author_snapshot(self.author_data)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class Like(models.Model):
    id = models.CharField(max_length=500, primary_key=True)
    author_data = models.JSONField()
    local_author = models.ForeignKey(
        "authors.Author",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    published = models.DateTimeField(default=timezone.now)
    object_fqid = models.CharField(max_length=500)

    class Meta:
        ordering = ["-published"]
        constraints = [
            models.UniqueConstraint(
                fields=["local_author", "object_fqid"],
                name="unique_like_per_author",
            )
        ]
        indexes = [
            models.Index(fields=["object_fqid", "-published"], name="like_object_pub_idx"),
            models.Index(fields=["local_author", "-published"], name="like_author_pub_idx"),
        ]

    def clean(self):
        super().clean()
        _validate_author_snapshot(self.author_data)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)
