import json
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from django.test import Client
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from .models import Author
from entries.models import Entry
from follows.models import FollowRequest


# Sample GitHub API event payloads used in US-04 tests.
_PUSH_EVENT = {
    "id": "99991111",
    "type": "PushEvent",
    "created_at": "2026-01-15T10:00:00Z",
    "repo": {"name": "octocat/hello-world"},
    "payload": {
        "ref": "refs/heads/main",
        "size": 3,
    },
}

_ISSUES_EVENT = {
    "id": "99992222",
    "type": "IssuesEvent",
    "created_at": "2026-01-16T12:00:00Z",
    "repo": {"name": "octocat/hello-world"},
    "payload": {
        "action": "opened",
        "issue": {
            "title": "Bug in login",
            "html_url": "https://github.com/octocat/hello-world/issues/1",
        },
    },
}


class HealthcheckTests(TestCase):
    def test_healthcheck_returns_ok(self):
        response = self.client.get(reverse("healthcheck"))
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(
            response.content,
            {"status": "ok", "service": "socialdistribution"},
        )


class SingleServerArchitectureTests(TestCase):
    """US-64: one Django server serves UI + API + static."""

    def test_bare_root_redirects_to_login(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("login"))

    def test_ui_and_api_share_same_host(self):
        api_response = self.client.get(reverse("healthcheck"))
        login_response = self.client.get(reverse("login"))

        self.assertEqual(api_response.status_code, 200)
        self.assertEqual(login_response.status_code, 200)

        api_url = api_response.wsgi_request.build_absolute_uri(reverse("healthcheck"))
        login_url = login_response.wsgi_request.build_absolute_uri(reverse("login"))

        self.assertEqual(urlsplit(api_url).netloc, urlsplit(login_url).netloc)

    def test_settings_configure_single_wsgi_server_with_whitenoise(self):
        self.assertEqual(settings.WSGI_APPLICATION, "socialdistribution.wsgi.application")
        self.assertIn("whitenoise.middleware.WhiteNoiseMiddleware", settings.MIDDLEWARE)
        self.assertTrue(bool(settings.STATIC_ROOT))

    def test_procfile_declares_single_web_process(self):
        procfile_path = Path(settings.BASE_DIR) / "Procfile"
        self.assertTrue(procfile_path.exists())
        lines = [line.strip() for line in procfile_path.read_text().splitlines() if line.strip()]
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("web:"))


class RestfulInterfaceSmokeTests(TestCase):
    """US-56: alternate clients can use REST APIs for core operations."""

    def setUp(self):
        user_model = get_user_model()
        self.owner_user = user_model.objects.create_user(username="rest_owner", password="p")
        self.owner_author = Author.objects.get(user=self.owner_user)
        self.other_user = user_model.objects.create_user(username="rest_other", password="p")
        self.other_author = Author.objects.get(user=self.other_user)

        self.entry = Entry.objects.create(
            author=self.owner_author,
            title="REST entry",
            content="hello",
            visibility="PUBLIC",
        )

    def test_restful_interface_for_most_operations(self):
        # Authors collection and detail (read + update)
        self.assertEqual(self.client.get(reverse("author-list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("author-detail", args=[self.owner_author.id])).status_code, 200)

        self.assertEqual(
            self.client.put(
                reverse("author-detail", args=[self.owner_author.id]),
                data=json.dumps({"displayName": "Nope"}),
                content_type="application/json",
            ).status_code,
            401,
        )
        self.client.login(username="rest_owner", password="p")
        self.assertEqual(
            self.client.put(
                reverse("author-detail", args=[self.owner_author.id]),
                data=json.dumps({"displayName": "REST Owner"}),
                content_type="application/json",
            ).status_code,
            200,
        )

        # Entries collection/detail (GET/POST/PUT/DELETE)
        self.assertEqual(
            self.client.get(reverse("api-author-entries", args=[self.owner_author.id])).status_code,
            200,
        )
        create_response = self.client.post(
            reverse("api-author-entries", args=[self.owner_author.id]),
            data=json.dumps(
                {
                    "title": "Created via API",
                    "content": "Created from test",
                    "contentType": "text/plain",
                    "visibility": "PUBLIC",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(create_response.status_code, 201)
        created_entry_serial = int(create_response.json()["id"].rstrip("/").split("/")[-1])

        entry_detail_url = reverse(
            "api-author-entry-detail",
            args=[self.owner_author.id, created_entry_serial],
        )
        self.assertEqual(self.client.get(entry_detail_url).status_code, 200)
        self.assertEqual(
            self.client.put(
                entry_detail_url,
                data=json.dumps(
                    {
                        "title": "Updated via API",
                        "content": "Updated from test",
                        "contentType": "text/plain",
                        "visibility": "PUBLIC",
                    }
                ),
                content_type="application/json",
            ).status_code,
            200,
        )
        self.assertEqual(self.client.delete(entry_detail_url).status_code, 204)

        # Follow APIs (send request + list incoming requests)
        follow_response = self.client.post(reverse("api-follow-action", args=[self.other_author.id]))
        self.assertIn(follow_response.status_code, [200, 201])
        self.client.logout()
        self.client.login(username="rest_other", password="p")
        self.assertEqual(self.client.get(reverse("api-follow-requests-list")).status_code, 200)

        # Comments/Likes APIs (create + list)
        self.client.logout()
        self.client.login(username="rest_owner", password="p")
        entry_fqid = f"http://testserver/api/authors/{self.owner_author.id}/entries/{self.entry.id}"
        comment_response = self.client.post(
            reverse("commented-collection", args=[self.owner_author.id]),
            data=json.dumps({"comment": "REST comment", "entry": entry_fqid, "contentType": "text/plain"}),
            content_type="application/json",
        )
        self.assertEqual(comment_response.status_code, 201)
        self.assertEqual(
            self.client.get(reverse("commented-collection", args=[self.owner_author.id])).status_code,
            200,
        )

        like_response = self.client.post(
            reverse("entry-likes", args=[self.owner_author.id, self.entry.id]),
            data=json.dumps({}),
            content_type="application/json",
        )
        self.assertIn(like_response.status_code, [200, 201])
        self.assertEqual(
            self.client.get(reverse("liked-collection", args=[self.owner_author.id])).status_code,
            200,
        )


class UiSameOriginSecurityTests(TestCase):
    """US-66: browser UI communicates only with this node's web server."""

    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username="sec_user", password="p")
        self.author = Author.objects.get(user=self.user)
        self.entry = Entry.objects.create(
            author=self.author,
            title="Security Entry",
            content="hello",
            visibility="PUBLIC",
        )

    def test_csp_header_enforces_same_origin_connect(self):
        response = self.client.get(reverse("entry-detail", args=[self.entry.id]))
        self.assertEqual(response.status_code, 200)
        csp = response.get("Content-Security-Policy", "")
        self.assertIn("default-src 'self'", csp)
        self.assertIn("connect-src 'self'", csp)
        self.assertIn("form-action 'self'", csp)

    def test_ui_and_api_responses_include_security_headers(self):
        login_response = self.client.get(reverse("login"))
        api_response = self.client.get(reverse("healthcheck"))

        for response in [login_response, api_response]:
            self.assertEqual(response.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(response.get("X-Frame-Options"), "DENY")
            self.assertEqual(response.get("Referrer-Policy"), "same-origin")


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

class AuthorModerationTests(TestCase):
    """US-53: node admin can add, modify, and delete authors
    Some code and logic in this test class was derived from ChatGPT. In particular the formation
    response tracking and formatting.'How can I test changes in Django's Admin Panel?' March 16, 2026"""

    def setUp(self):
        user_model = get_user_model()
        self.admin_user = user_model.objects.create_superuser(
            username="node_admin",
            email="node_admin@example.com",
            password="AdminPass123!",
        )
        self.client.force_login(self.admin_user)

    def test_admin_can_add_author_profile(self):
        user_model = get_user_model()
        target_user = user_model.objects.create_user(
            username="author_add_target",
            password="StrongPass123!",
        )
        # Signal auto-creates an Author; remove it so we can test admin add
        Author.objects.filter(user=target_user).delete()

        add_response = self.client.post(
            reverse("admin:authors_author_add"), {
                "user": str(target_user.id),
                "display_name": "Added By Admin",
                "host": "",
                "fqid": "",
                "description": "",
                "github": "",
                "page": "",
                "_save": "Save",
            },
        )

        self.assertEqual(add_response.status_code, 302)
        added = Author.objects.get(user=target_user)
        self.assertEqual(added.display_name, "Added By Admin")

    def test_admin_can_modify_author_profile(self):
        owner = get_user_model().objects.create_user(
            username="author_edit_target",
            password="StrongPass123!",
        )
        author = Author.objects.get(user=owner)

        change_response = self.client.post(
            reverse("admin:authors_author_change", args=[author.id]), {
                "user": str(owner.id),
                "display_name": "Renamed By Admin",
                "host": author.host,
                "fqid": author.fqid,
                "description": "Updated by node admin",
                "github": "",
                "page": author.page,
                "_save": "Save",
            },
        )

        self.assertEqual(change_response.status_code, 302)
        author.refresh_from_db()
        self.assertEqual(author.display_name, "Renamed By Admin")
        self.assertEqual(author.description, "Updated by node admin")

    def test_admin_can_delete_author_profile(self):
        owner = get_user_model().objects.create_user(
            username="author_delete_target",
            password="StrongPass123!",
        )
        author = Author.objects.get(user=owner)
        owner_id = owner.id

        delete_response = self.client.post(
            reverse("admin:authors_author_delete", args=[author.id]),
            {"post": "yes"},
        )

        self.assertEqual(delete_response.status_code, 302)
        self.assertFalse(Author.objects.filter(id=author.id).exists())
        self.assertFalse(get_user_model().objects.filter(id=owner_id).exists())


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
        self.assertEqual(data["web"], author.page)
        self.assertNotIn("page", data)
        self.assertNotIn("description", data)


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
            self.assertIn("web", item)
            self.assertNotIn("page", item)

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
        self.assertContains(response, "Find Authors")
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
        self.assertTrue(author.has_profile_image)

        image_response = self.client.get(reverse("author-profile-image", args=[author.id]))
        self.assertEqual(image_response.status_code, 200)
        self.assertEqual(image_response["Content-Type"], "image/png")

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
            reverse("register"), {
                "username": "newuser",
                "password1": "ComplexPass123!",
                "password2": "ComplexPass123!",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("register"))
        pending_page = self.client.get(reverse("register"))
        self.assertContains(pending_page, "awaiting approval")
        user = get_user_model().objects.get(username="newuser")
        self.assertFalse(user.is_active)
        self.assertTrue(Author.objects.filter(user=user).exists())

class RegistrationApprovalTests(TestCase):
    """US-54: Node admin can require approval before new users can access the node.
    Some test cases and code here was derived using ChatGPT 5.2. 'What are some test cases for this user story? *User story*'
    https://chatgpt.com/ March 16, 2026, Ishaan Chandel"""

    def test_registered_user_is_inactive_pending_approval(self):
        # successful registration creates an inactive user and shows a pending message
        response = self.client.post(
            reverse("register"), {
                "username": "pending_user",
                "password1": "ComplexPass123!",
                "password2": "ComplexPass123!",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("register"))
        pending_page = self.client.get(reverse("register"))
        self.assertContains(pending_page, "awaiting approval")
        user = get_user_model().objects.get(username="pending_user")
        self.assertFalse(user.is_active)

    def test_pending_message_is_one_time_only(self):
        self.client.post(
            reverse("register"),
            {
                "username": "one_time_pending",
                "password1": "ComplexPass123!",
                "password2": "ComplexPass123!",
            },
        )

        first_get = self.client.get(reverse("register"))
        self.assertContains(first_get, "awaiting approval")

        second_get = self.client.get(reverse("register"))
        self.assertNotContains(second_get, "awaiting approval")

    def test_inactive_user_cannot_login(self):
        # a user whose account has not been approved cannot log in
        user = get_user_model().objects.create_user(
            username="blocked_user",
            password="ComplexPass123!",
            is_active=False,
        )
        response = self.client.post(
            settings.LOGIN_URL,
            {"username": "blocked_user", "password": "ComplexPass123!"},
        )
        # Refuses inactive users; the login page re-renders (200).
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_admin_can_approve_author(self):
        # node admin can approve a pending author through Django Admin Panel
        user_model = get_user_model()
        admin_user = user_model.objects.create_superuser(
            username="approver_admin",
            password="AdminPass123!",
        )
        pending_user = user_model.objects.create_user(
            username="to_approve",
            password="ComplexPass123!",
            is_active=False,
        )
        pending_author = Author.objects.get(user=pending_user)

        self.client.force_login(admin_user)
        self.client.post(
            reverse("admin:authors_author_changelist"), {
                "action": "approve_authors",
                "_selected_action": [str(pending_author.id)],
            },
        )

        pending_user.refresh_from_db()
        self.assertTrue(pending_user.is_active)

class CsrfFailureViewTests(TestCase):
    def test_register_without_csrf_shows_friendly_page(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            reverse("register"), {
                "username": "tokenless_user",
                "password1": "ComplexPass123!",
                "password2": "ComplexPass123!",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Please refresh and try again", status_code=403)
        self.assertContains(response, "Back to register", status_code=403)
        self.assertContains(response, "Go to sign in", status_code=403)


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


class UserStory05ProfilePublicEntriesTests(TestCase):
    """US-05: profile page shows an author's public entries, newest first."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(username="entryman", password="p")
        self.author = Author.objects.get(user=self.user)

    def test_profile_shows_public_entries(self):
        entry = Entry.objects.create(
            author=self.author,
            title="My Public Post",
            content="hello",
            visibility="PUBLIC",
        )
        response = self.client.get(reverse("author-profile-page", args=[self.author.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My Public Post")
        url = reverse("entry-detail", args=[entry.pk])
        self.assertContains(response, url)

    def test_profile_does_not_show_friends_or_unlisted_entries(self):
        Entry.objects.create(
            author=self.author, title="Secret", content="x", visibility="FRIENDS"
        )
        Entry.objects.create(
            author=self.author, title="Hidden", content="x", visibility="UNLISTED"
        )
        response = self.client.get(reverse("author-profile-page", args=[self.author.id]))
        self.assertNotContains(response, "Secret")
        self.assertNotContains(response, "Hidden")

    def test_profile_entries_are_newest_first(self):
        older = Entry.objects.create(
            author=self.author, title="Older Post", content="x", visibility="PUBLIC"
        )
        older.published_at = timezone.now() - timezone.timedelta(days=2)
        older.save(update_fields=["published_at"])

        newer = Entry.objects.create(
            author=self.author, title="Newer Post", content="x", visibility="PUBLIC"
        )
        newer.published_at = timezone.now()
        newer.save(update_fields=["published_at"])

        response = self.client.get(reverse("author-profile-page", args=[self.author.id]))
        content = response.content.decode()
        self.assertLess(content.index("Newer Post"), content.index("Older Post"))

    def test_profile_shows_no_entries_message_when_empty(self):
        response = self.client.get(reverse("author-profile-page", args=[self.author.id]))
        self.assertContains(response, "No public entries yet.")


class UserStory04GithubSyncTests(TestCase):
    """US-04: GitHub activity is synced as public entries."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(username="ghuser", password="p")
        self.author = Author.objects.get(user=self.user)
        self.author.github = "https://github.com/octocat"
        self.author.save()

    # --- github_sync module unit tests ---

    @patch("authors.github_sync.fetch_public_events")
    def test_sync_creates_entry_for_push_event(self, mock_fetch):
        mock_fetch.return_value = [_PUSH_EVENT]
        from authors.github_sync import sync_author_github

        count = sync_author_github(self.author)
        self.assertEqual(count, 1)
        entry = Entry.objects.get(source_id="github_99991111")
        self.assertEqual(entry.visibility, "PUBLIC")
        self.assertEqual(entry.content_type, "text/markdown")
        self.assertIn("hello-world", entry.title)
        self.assertEqual(entry.author, self.author)

    @patch("authors.github_sync.fetch_public_events")
    def test_sync_does_not_duplicate_events(self, mock_fetch):
        mock_fetch.return_value = [_PUSH_EVENT]
        from authors.github_sync import sync_author_github

        first = sync_author_github(self.author)
        second = sync_author_github(self.author)
        self.assertEqual(first, 1)
        self.assertEqual(second, 0)
        self.assertEqual(Entry.objects.filter(source_id="github_99991111").count(), 1)

    @patch("authors.github_sync.fetch_public_events")
    def test_sync_creates_entries_for_multiple_event_types(self, mock_fetch):
        mock_fetch.return_value = [_PUSH_EVENT, _ISSUES_EVENT]
        from authors.github_sync import sync_author_github

        count = sync_author_github(self.author)
        self.assertEqual(count, 2)

    def test_sync_returns_zero_when_no_github_url(self):
        from authors.github_sync import sync_author_github

        self.author.github = ""
        self.author.save()
        count = sync_author_github(self.author)
        self.assertEqual(count, 0)

    # --- extract_github_username tests ---

    def test_extract_username_from_url(self):
        from authors.github_sync import extract_github_username

        self.assertEqual(extract_github_username("https://github.com/octocat"), "octocat")
        self.assertEqual(extract_github_username("http://github.com/octocat/"), "octocat")

    def test_extract_username_plain_string(self):
        from authors.github_sync import extract_github_username

        self.assertEqual(extract_github_username("octocat"), "octocat")

    def test_extract_username_returns_none_for_empty(self):
        from authors.github_sync import extract_github_username

        self.assertIsNone(extract_github_username(""))
        self.assertIsNone(extract_github_username(None))

    # --- web sync view tests ---

    @patch("authors.github_sync.fetch_public_events")
    def test_sync_github_view_requires_login(self, mock_fetch):
        response = self.client.post(reverse("sync-github"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    @patch("authors.github_sync.fetch_public_events")
    def test_sync_github_view_creates_entries_and_redirects(self, mock_fetch):
        mock_fetch.return_value = [_PUSH_EVENT]
        self.client.login(username="ghuser", password="p")
        response = self.client.post(reverse("sync-github"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Entry.objects.filter(author=self.author).exists())

    @patch("authors.github_sync.fetch_public_events")
    def test_sync_github_view_no_github_url_redirects_with_error(self, mock_fetch):
        self.author.github = ""
        self.author.save()
        self.client.login(username="ghuser", password="p")
        response = self.client.post(reverse("sync-github"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Entry.objects.filter(author=self.author).count(), 0)

    # --- API sync endpoint tests ---

    @patch("authors.github_sync.fetch_public_events")
    def test_api_github_sync_requires_auth(self, mock_fetch):
        response = self.client.post(
            reverse("api-github-sync", args=[self.author.id]),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    @patch("authors.github_sync.fetch_public_events")
    def test_api_github_sync_returns_synced_count(self, mock_fetch):
        mock_fetch.return_value = [_PUSH_EVENT]
        self.client.login(username="ghuser", password="p")
        response = self.client.post(
            reverse("api-github-sync", args=[self.author.id]),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["synced"], 1)

    @patch("authors.github_sync.fetch_public_events")
    def test_api_github_sync_forbidden_for_other_user(self, mock_fetch):
        other = get_user_model().objects.create_user(username="other", password="p")
        self.client.login(username="other", password="p")
        response = self.client.post(
            reverse("api-github-sync", args=[self.author.id]),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    @patch("authors.github_sync.fetch_public_events")
    def test_api_github_sync_no_github_url_returns_400(self, mock_fetch):
        self.author.github = ""
        self.author.save()
        self.client.login(username="ghuser", password="p")
        response = self.client.post(
            reverse("api-github-sync", args=[self.author.id]),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    @patch("authors.github_sync.fetch_public_events")
    def test_api_github_sync_method_not_allowed(self, mock_fetch):
        self.client.login(username="ghuser", password="p")
        response = self.client.get(reverse("api-github-sync", args=[self.author.id]))
        self.assertEqual(response.status_code, 405)
