import base64
import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase

from authors.models import Author
from entries.models import Entry

from .models import Comment


class CommentApiTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.author_user = user_model.objects.create_user(
            username="commenter",
            password="StrongPass123!",
        )
        self.entry_user = user_model.objects.create_user(
            username="entryowner",
            password="StrongPass123!",
        )

        self.author = Author.objects.get(user=self.author_user)
        self.author.display_name = "Comment Author"
        self.author.host = "http://127.0.0.1:8000/"
        self.author.github = ""
        self.author.save()

        self.entry_author = Author.objects.get(user=self.entry_user)
        self.entry_author.display_name = "Entry Owner"
        self.entry_author.host = "http://127.0.0.1:8000/"
        self.entry_author.github = ""
        self.entry_author.save()

        self.entry = Entry.objects.create(
            author=self.entry_author,
            title="Public entry",
            content="Entry body",
            content_type="text/plain",
            visibility="PUBLIC",
        )

        self.commented_url = f"/api/authors/{self.author.id}/commented"
        self.entry_comments_url = (
            f"/api/authors/{self.entry_author.id}/entries/{self.entry.id}/comments"
        )
        self.entry_fqid = (
            f"http://testserver/api/authors/{self.entry_author.id}/entries/{self.entry.id}"
        )

    def _login_comment_author(self):
        self.client.login(username="commenter", password="StrongPass123!")

    def _post_comment(self, text="Nice post!"):
        return self.client.post(
            self.commented_url,
            data={
                "comment": text,
                "contentType": "text/plain",
                "entry": self.entry_fqid,
            },
            content_type="application/json",
        )

    def _create_comment_direct(self, serial=None, text="seed comment"):
        serial_value = serial or str(uuid.uuid4())
        comment_id = f"http://testserver/api/authors/{self.author.id}/commented/{serial_value}"
        return Comment.objects.create(
            id=comment_id,
            author_data={
                "type": "author",
                "id": f"http://testserver/api/authors/{self.author.id}",
                "host": "http://testserver/api/",
                "displayName": self.author.display_name,
                "web": f"http://testserver/authors/{self.author.id}",
                "github": "",
                "profileImage": "",
            },
            local_author=self.author,
            comment=text,
            contentType="text/plain",
            entry_fqid=self.entry_fqid,
        )

    def test_author_can_comment_on_public_entry(self):
        self._login_comment_author()
        response = self._post_comment("Public comment")

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["type"], "comment")
        self.assertEqual(data["comment"], "Public comment")
        self.assertEqual(data["entry"], self.entry_fqid)
        self.assertTrue(Comment.objects.filter(id=data["id"]).exists())

    def test_comment_saved_to_database(self):
        self._login_comment_author()
        before_count = Comment.objects.count()

        response = self._post_comment("Count me")
        data = response.json()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Comment.objects.count(), before_count + 1)
        self.assertEqual(data["comment"], "Count me")
        self.assertTrue(Comment.objects.filter(id=data["id"]).exists())

    def test_get_comments_returns_correct_json_format(self):
        self._create_comment_direct(text="One comment")
        response = self.client.get(self.entry_comments_url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        for key in ["type", "id", "web", "page_number", "size", "count", "src"]:
            self.assertIn(key, data)
        self.assertEqual(data["type"], "comments")
        self.assertIsInstance(data["src"], list)
        self.assertEqual(data["count"], 1)

    def test_get_comments_pagination(self):
        for idx in range(6):
            self._create_comment_direct(text=f"comment {idx}")

        response_page_1 = self.client.get(f"{self.entry_comments_url}?page=1&size=5")
        response_page_2 = self.client.get(f"{self.entry_comments_url}?page=2&size=5")

        self.assertEqual(response_page_1.status_code, 200)
        self.assertEqual(response_page_2.status_code, 200)
        data_page_1 = response_page_1.json()
        data_page_2 = response_page_2.json()
        self.assertEqual(data_page_1["page_number"], 1)
        self.assertEqual(data_page_1["size"], 5)
        self.assertEqual(len(data_page_1["src"]), 5)
        self.assertEqual(data_page_2["page_number"], 2)
        self.assertEqual(data_page_2["size"], 5)
        self.assertEqual(len(data_page_2["src"]), 1)

    def test_get_commented_by_author(self):
        self._create_comment_direct(text="A")
        self._create_comment_direct(text="B")

        response = self.client.get(self.commented_url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "comments")
        self.assertEqual(data["count"], 2)
        self.assertEqual(len(data["src"]), 2)

    def test_get_single_comment(self):
        created = self._create_comment_direct(serial="single-123", text="single item")
        detail_url = f"/api/authors/{self.author.id}/commented/single-123"

        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "comment")
        self.assertEqual(data["id"], created.id)
        self.assertEqual(data["comment"], "single item")
        self.assertEqual(data["entry"], self.entry_fqid)

    def test_inbox_receives_comment(self):
        creds = base64.b64encode(b"commenter:StrongPass123!").decode("utf-8")
        inbox_url = f"/api/authors/{self.author.id}/inbox"
        inbox_comment_id = (
            f"http://testserver/api/authors/{self.entry_author.id}/commented/inbox-1"
        )
        payload = {
            "type": "comment",
            "author": {
                "type": "author",
                "id": f"http://testserver/api/authors/{self.entry_author.id}",
                "host": "http://testserver/api/",
                "displayName": self.entry_author.display_name,
                "web": f"http://testserver/authors/{self.entry_author.id}",
                "github": "",
                "profileImage": "",
            },
            "comment": "remote inbox comment",
            "contentType": "text/plain",
            "id": inbox_comment_id,
            "entry": self.entry_fqid,
        }

        response = self.client.post(
            inbox_url,
            data=payload,
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Basic {creds}",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(Comment.objects.filter(id=inbox_comment_id).exists())

    def test_comment_requires_authentication(self):
        response = self._post_comment("no auth")

        self.assertIn(response.status_code, [401, 403])
        data = response.json()
        self.assertIn("detail", data)

    def test_comment_id_is_full_url_fqid(self):
        self._login_comment_author()
        response = self._post_comment("fqid check")

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertTrue(data["id"].startswith("http://"))
        self.assertIn("/commented/", data["id"])
