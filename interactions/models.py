from django.db import models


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
    published = models.DateTimeField(auto_now_add=True)
    entry_fqid = models.CharField(max_length=500)

    class Meta:
        ordering = ["-published"]
        indexes = [
            models.Index(fields=["entry_fqid", "-published"], name="comment_entry_pub_idx"),
            models.Index(
                fields=["local_author", "-published"], name="comment_author_pub_idx"
            ),
        ]


class Like(models.Model):
    id = models.CharField(max_length=500, primary_key=True)
    author_data = models.JSONField()
    local_author = models.ForeignKey(
        "authors.Author",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    published = models.DateTimeField(auto_now_add=True)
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
