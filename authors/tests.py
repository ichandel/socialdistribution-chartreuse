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
        self.assertTrue(author.fqid.endswith(f"/api/authors/{author.id}"))
        self.assertTrue(author.page.endswith(f"/authors/{author.id}"))


class AuthorApiTests(TestCase):
    def test_get_single_author(self):
        user = get_user_model().objects.create_user(
            username="bob",
            password="testpass123",
        )
        author = Author.objects.create(
            user=user,
            display_name="Bob",
            host="http://127.0.0.1:8000/",
            github="https://github.com/bob",
        )

        response = self.client.get(reverse("author-detail", args=[author.id]))
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["type"], "author")
        self.assertEqual(data["id"], author.fqid)
        self.assertEqual(data["displayName"], "Bob")
        self.assertEqual(data["host"], "http://127.0.0.1:8000/")


class AuthorProfilePageTests(TestCase):
    def test_get_author_profile_page(self):
        user = get_user_model().objects.create_user(
            username="carol",
            password="testpass123",
        )
        author = Author.objects.create(
            user=user,
            display_name="Carol",
            host="http://127.0.0.1:8000/",
        )

        response = self.client.get(reverse("author-profile-page", args=[author.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Carol")
