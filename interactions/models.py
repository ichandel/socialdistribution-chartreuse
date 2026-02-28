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
