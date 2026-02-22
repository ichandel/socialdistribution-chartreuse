import uuid

from django.db import models

from authors.models import Author


class FollowRequest(models.Model):
    STATUS_PENDING = "PENDING"
    STATUS_APPROVED = "APPROVED"
    STATUS_DENIED = "DENIED"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_DENIED, "Denied"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="sent_follow_requests",
    )
    object = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="received_follow_requests",
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["actor", "object"],
                name="follow_unique_actor_object",
            )
        ]

    def __str__(self):
        return f"{self.actor} -> {self.object} ({self.status})"


def are_friends(author_a, author_b):
    """True if both authors have approved follow requests in both directions (US-34)."""
    if author_a is None or author_b is None:
        return False
    return (
        FollowRequest.objects.filter(
            actor=author_a, object=author_b, status=FollowRequest.STATUS_APPROVED
        ).exists()
        and FollowRequest.objects.filter(
            actor=author_b, object=author_a, status=FollowRequest.STATUS_APPROVED
        ).exists()
    )
