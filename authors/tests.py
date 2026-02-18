from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse

from .models import Author


class HealthcheckTests(TestCase):
    def test_healthcheck_returns_ok(self):
        response = self.client.get(reverse("healthcheck"))
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(
            response.content,
            {"status": "ok", "service": "socialdistribution"},
        )


class AuthorModelTests(TestCase):
    def test_create_author_profile(self):
        user = get_user_model().objects.create_user(
            username="alice",
            password="testpass123",
        )
        author = Author.objects.create(
            user=user,
            display_name="Alice",
            host="http://127.0.0.1:8000/",
        )

        self.assertEqual(author.user.username, "alice")
        self.assertEqual(str(author), "Alice")
