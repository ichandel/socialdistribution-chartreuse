from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Author


@receiver(post_save, sender=get_user_model())
def create_author_for_new_user(sender, instance, created, **kwargs):
    if not created:
        return
    Author.objects.get_or_create(
        user=instance,
        defaults={
            "display_name": instance.username,
            "host": "http://127.0.0.1:8000/",
        },
    )
