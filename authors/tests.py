import json
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse

from .models import Author

from follows.models import FollowRequest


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


class AuthorListApiTests(TestCase):
    """US-16: paginated list of authors."""

    def test_author_list_empty(self):
        response = self.client.get(reverse("author-list"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "authors")
        self.assertEqual(data["authors"], [])

    def test_author_list_returns_authors(self):
        get_user_model().objects.create_user(username="a1", password="p")
        get_user_model().objects.create_user(username="a2", password="p")
        response = self.client.get(reverse("author-list"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "authors")
        self.assertEqual(len(data["authors"]), 2)
        for item in data["authors"]:
            self.assertEqual(item["type"], "author")
            self.assertIn("id", item)
            self.assertIn("displayName", item)
            self.assertIn("host", item)
            self.assertIn("page", item)

    def test_author_list_pagination(self):
        get_user_model().objects.create_user(username="p1", password="p")
        get_user_model().objects.create_user(username="p2", password="p")
        get_user_model().objects.create_user(username="p3", password="p")
        response = self.client.get(reverse("author-list") + "?page=1&size=2")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["authors"]), 2)
        response2 = self.client.get(reverse("author-list") + "?page=2&size=2")
        self.assertEqual(response2.status_code, 200)
        self.assertEqual(len(response2.json()["authors"]), 1)

    def test_author_list_invalid_params(self):
        response = self.client.get(reverse("author-list") + "?page=0")
        self.assertEqual(response.status_code, 400)
        response = self.client.get(reverse("author-list") + "?size=-1")
        self.assertEqual(response.status_code, 400)

    def test_author_list_method_not_allowed(self):
        response = self.client.post(reverse("author-list"), {})
        self.assertEqual(response.status_code, 405)


class AuthorPutApiTests(TestCase):
    """US-16: update own profile via PUT."""

    def test_put_owner_succeeds(self):
        user = get_user_model().objects.create_user(username="owner", password="p")
        author = Author.objects.get(user=user)
        self.client.login(username="owner", password="p")
        response = self.client.put(
            reverse("author-detail", args=[author.id]),
            data=json.dumps({"displayName": "New Name"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["displayName"], "New Name")
        author.refresh_from_db()
        self.assertEqual(author.display_name, "New Name")

    def test_put_other_user_forbidden(self):
        get_user_model().objects.create_user(username="owner", password="p")
        other = get_user_model().objects.create_user(username="other", password="p")
        other_author = Author.objects.get(user=other)
        self.client.login(username="owner", password="p")
        response = self.client.put(
            reverse("author-detail", args=[other_author.id]),
            data=json.dumps({"displayName": "Hacked"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_put_unauthenticated(self):
        user = get_user_model().objects.create_user(username="u", password="p")
        author = Author.objects.get(user=user)
        response = self.client.put(
            reverse("author-detail", args=[author.id]),
            data=json.dumps({"displayName": "X"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_put_invalid_json(self):
        user = get_user_model().objects.create_user(username="u", password="p")
        author = Author.objects.get(user=user)
        self.client.login(username="u", password="p")
        response = self.client.put(
            reverse("author-detail", args=[author.id]),
            data="not json",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)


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

    def test_author_list_page_renders(self):
        get_user_model().objects.create_user(username="listuser", password="p")
        response = self.client.get(reverse("author-list-page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Authors on this node")
        self.assertContains(response, "listuser")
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

class UserStory33NetworkTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user_main = User.objects.create_user(username="main_author", password="password123")
        self.author_main = Author.objects.get(user=self.user_main)

        self.author_follower = Author.objects.get(user=User.objects.create_user(username="pure_follower", password="password123"))
        self.author_following = Author.objects.get(user=User.objects.create_user(username="pure_following", password="password123"))
        self.author_friend = Author.objects.get(user=User.objects.create_user(username="mutual_friend", password="password123"))

        FollowRequest.objects.create(actor=self.author_follower, object=self.author_main, status=FollowRequest.STATUS_APPROVED)
        FollowRequest.objects.create(actor=self.author_main, object=self.author_following, status=FollowRequest.STATUS_APPROVED)
        FollowRequest.objects.create(actor=self.author_friend, object=self.author_main, status=FollowRequest.STATUS_APPROVED)
        FollowRequest.objects.create(actor=self.author_main, object=self.author_friend, status=FollowRequest.STATUS_APPROVED)

    def test_profile_network_context_variables(self):
        """Tests US-33: Node knows followers, following, and friends without overlap."""
        response = self.client.get(reverse("author-profile-page", args=[self.author_main.id]))
        self.assertEqual(response.status_code, 200)

        followers_list = response.context["followers"]
        following_list = response.context["following"]
        friends_list = response.context["friends"]

        self.assertIn(self.author_follower, followers_list)
        self.assertNotIn(self.author_friend, followers_list)

        self.assertIn(self.author_following, following_list)
        self.assertNotIn(self.author_friend, following_list)

        self.assertIn(self.author_friend, friends_list)
        
        self.assertEqual(len(friends_list), 1)
        self.assertEqual(len(followers_list), 1)
        self.assertEqual(len(following_list), 1)
