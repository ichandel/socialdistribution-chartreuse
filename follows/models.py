import uuid

from django.db import models

from authors.models import Author

# The following model and are_friends helper from Anysphere, Cursor, "Django model for follow requests: actor and object FKs, status PENDING/APPROVED/DENIED, unique on (actor, object), plus helper that returns True only when both directions are approved", 2026-02-20.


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
        indexes = [
            models.Index(fields=["object", "status"], name="follow_obj_status_idx"),
            models.Index(fields=["actor", "status"], name="follow_actor_status_idx"),
        ]

    def __str__(self):
        return f"{self.actor} -> {self.object} ({self.status})"


def are_friends(author_a, author_b):
    """Both have approved follows in both directions (mutual follow)."""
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
