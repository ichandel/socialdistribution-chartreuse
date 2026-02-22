from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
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
        author = Author.objects.get(user=user)
        author.display_name = "Alice"
        author.host = "http://127.0.0.1:8000/"
        author.save()

        self.assertEqual(author.user.username, "alice")
        self.assertEqual(str(author), "Alice")
        self.assertTrue(author.fqid.endswith(f"/api/authors/{author.id}"))
        self.assertTrue(author.page.endswith(f"/authors/{author.id}"))

    def test_author_profile_is_auto_created_for_new_user(self):
        user = get_user_model().objects.create_user(
            username="autocreated",
            password="testpass123",
        )
        author = Author.objects.get(user=user)
        self.assertEqual(author.display_name, "autocreated")
        self.assertEqual(author.host, "http://127.0.0.1:8000/")


class AuthorApiTests(TestCase):
    def test_get_single_author(self):
        user = get_user_model().objects.create_user(
            username="bob",
            password="testpass123",
        )
        author = Author.objects.get(user=user)
        author.display_name = "Bob"
        author.host = "http://127.0.0.1:8000/"
        author.github = "https://github.com/bob"
        author.description = "Building distributed apps."
        author.save()

        response = self.client.get(reverse("author-detail", args=[author.id]))
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["type"], "author")
        self.assertEqual(data["id"], author.fqid)
        self.assertEqual(data["displayName"], "Bob")
        self.assertEqual(data["host"], "http://127.0.0.1:8000/")
        self.assertEqual(data["description"], "Building distributed apps.")


class AuthorProfilePageTests(TestCase):
    def test_get_author_profile_page(self):
        user = get_user_model().objects.create_user(
            username="carol",
            password="testpass123",
        )
        author = Author.objects.get(user=user)
        author.display_name = "Carol"
        author.host = "http://127.0.0.1:8000/"
        author.save()

        response = self.client.get(reverse("author-profile-page", args=[author.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Carol")

    def test_logged_in_author_can_edit_profile(self):
        from PIL import Image

        user = get_user_model().objects.create_user(
            username="editme",
            password="testpass123",
        )
        author = Author.objects.get(user=user)
        self.client.login(username="editme", password="testpass123")
        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        image_file = SimpleUploadedFile(
            "avatar.png",
            image_buffer.read(),
            content_type="image/png",
        )

        response = self.client.post(
            reverse("author-edit-profile"),
            {
                "display_name": "Edited Name",
                "description": "New profile description",
                "github": "https://github.com/editme",
                "profile_image": image_file,
            },
        )
        self.assertEqual(response.status_code, 302)

        author.refresh_from_db()
        self.assertEqual(author.display_name, "Edited Name")
        self.assertEqual(author.description, "New profile description")
        self.assertEqual(author.github, "https://github.com/editme")
        self.assertTrue(bool(author.profile_image))

    def test_edit_profile_requires_login(self):
        response = self.client.get(reverse("author-edit-profile"))
        self.assertEqual(response.status_code, 302)

    def test_my_profile_redirects_to_author_page(self):
        user = get_user_model().objects.create_user(
            username="myprofileuser",
            password="testpass123",
        )
        author = Author.objects.get(user=user)
        self.client.login(username="myprofileuser", password="testpass123")
        response = self.client.get(reverse("my-profile-page"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse("author-profile-page", args=[author.id]),
        )


class RegistrationViewTests(TestCase):
    def test_register_page_renders(self):
        response = self.client.get(reverse("register"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Already registered?")

    def test_register_creates_user_and_author(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "newuser",
                "password1": "ComplexPass123!",
                "password2": "ComplexPass123!",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(get_user_model().objects.filter(username="newuser").exists())
        user = get_user_model().objects.get(username="newuser")
        self.assertTrue(Author.objects.filter(user=user).exists())
