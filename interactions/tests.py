import base64
import uuid

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from authors.models import Author
from entries.models import Entry
from follows.models import FollowRequest

from .models import Comment, Like


class DatabaseIndexCoverageTests(TestCase):
    def _index_fields(self, model):
        return {tuple(index.fields) for index in model._meta.indexes}

    def test_us62_models_have_hot_path_indexes(self):
        entry_indexes = self._index_fields(Entry)
        self.assertIn(("visibility", "is_deleted", "-published_at"), entry_indexes)
        self.assertIn(("author", "is_deleted", "-published_at"), entry_indexes)

        author_indexes = self._index_fields(Author)
        self.assertIn(("-created_at",), author_indexes)
        self.assertIn(("display_name",), author_indexes)

        follow_indexes = self._index_fields(FollowRequest)
        self.assertIn(("object", "status"), follow_indexes)
        self.assertIn(("actor", "status"), follow_indexes)

        comment_indexes = self._index_fields(Comment)
        self.assertIn(("entry_fqid", "-published"), comment_indexes)
        self.assertIn(("local_author", "-published"), comment_indexes)

        like_indexes = self._index_fields(Like)
        self.assertIn(("object_fqid", "-published"), like_indexes)
        self.assertIn(("local_author", "-published"), like_indexes)


class DatabaseNoArrayStorageTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="schema_guard_user",
            password="StrongPass123!",
        )
        self.author = Author.objects.get(user=self.user)
        self.author.display_name = "Schema Guard"
        self.author.host = "http://127.0.0.1:8000/"
        self.author.github = ""
        self.author.save()

    def test_no_model_uses_arrayfield(self):
        for model in apps.get_models():
            for field in model._meta.get_fields():
                if not hasattr(field, "get_internal_type"):
                    continue
                self.assertNotEqual(
                    field.get_internal_type(),
                    "ArrayField",
                    msg=f"{model.__name__}.{field.name} must not be an ArrayField",
                )

    def test_comment_author_data_rejects_top_level_array(self):
        with self.assertRaises(ValidationError):
            Comment.objects.create(
                id="http://testserver/api/authors/a/commented/bad-array",
                author_data=[],
                local_author=self.author,
                comment="bad author payload",
                contentType="text/plain",
                entry_fqid="http://testserver/api/authors/a/entries/1",
            )

    def test_like_author_data_rejects_nested_arrays(self):
        with self.assertRaises(ValidationError):
            Like.objects.create(
                id="http://testserver/api/authors/a/liked/bad-array",
                author_data={
                    "type": "author",
                    "displayName": "Remote Author",
                    "roles": ["reader", "writer"],
                },
                local_author=self.author,
                object_fqid="http://testserver/api/authors/a/entries/1",
            )


class InteractionApiTests(TestCase):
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

    def _basic_auth_header(self, username, password):
        token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("utf-8")
        return f"Basic {token}"

    def _assert_collection_shape(self, data):
        for key in ["type", "id", "web", "page_number", "size", "count", "src"]:
            self.assertIn(key, data)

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
        self._assert_collection_shape(data)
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
            HTTP_AUTHORIZATION=self._basic_auth_header("commenter", "StrongPass123!"),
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

    def _entry_likes_url(self, author_id, entry_id):
        return f"/api/authors/{author_id}/entries/{entry_id}/likes"

    def _post_like(self, author_id, entry_id):
        return self.client.post(
            self._entry_likes_url(author_id, entry_id),
            data={},
            content_type="application/json",
        )

    def test_author_can_like_public_entry(self):
        self._login_comment_author()
        response = self._post_like(self.author.id, self.entry.id)

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["type"], "like")
        self.assertTrue(Like.objects.filter(id=data["id"]).exists())

    def test_author_cannot_like_entry_twice(self):
        self._login_comment_author()
        first = self._post_like(self.author.id, self.entry.id)
        second = self._post_like(self.author.id, self.entry.id)

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        second_data = second.json()
        self.assertEqual(second_data["type"], "like")
        self.assertEqual(Like.objects.count(), 1)

    def test_author_can_unlike_entry(self):
        self._login_comment_author()
        create_response = self._post_like(self.author.id, self.entry.id)
        self.assertEqual(create_response.status_code, 201)

        delete_response = self.client.delete(self._entry_likes_url(self.author.id, self.entry.id))
        self.assertEqual(delete_response.status_code, 204)
        self.assertEqual(Like.objects.count(), 0)

    def test_get_likes_on_entry_correct_json_format(self):
        self._login_comment_author()
        self._post_like(self.author.id, self.entry.id)

        response = self.client.get(self._entry_likes_url(self.author.id, self.entry.id))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self._assert_collection_shape(data)
        self.assertEqual(data["type"], "likes")
        self.assertIsInstance(data["src"], list)

    def test_get_liked_by_author(self):
        self._login_comment_author()
        second_entry = Entry.objects.create(
            author=self.entry_author,
            title="Second public entry",
            content="Entry body 2",
            content_type="text/plain",
            visibility="PUBLIC",
        )
        self._post_like(self.author.id, self.entry.id)
        self._post_like(self.author.id, second_entry.id)

        response = self.client.get(f"/api/authors/{self.author.id}/liked")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "likes")
        self.assertEqual(data["count"], 2)
        self.assertEqual(len(data["src"]), 2)

    def test_get_single_like(self):
        self._login_comment_author()
        create_response = self._post_like(self.author.id, self.entry.id)
        self.assertEqual(create_response.status_code, 201)
        created = create_response.json()
        like_serial = created["id"].split("/liked/", 1)[1]

        response = self.client.get(f"/api/authors/{self.author.id}/liked/{like_serial}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "like")
        self.assertEqual(data["id"], created["id"])
        self.assertEqual(data["object"], created["object"])

    def test_inbox_receives_like(self):
        inbox_url = f"/api/authors/{self.author.id}/inbox"
        like_id = f"http://testserver/api/authors/{self.entry_author.id}/liked/inbox-like-1"
        payload = {
            "type": "Like",
            "author": {
                "type": "author",
                "id": f"http://testserver/api/authors/{self.entry_author.id}",
                "host": "http://testserver/api/",
                "displayName": self.entry_author.display_name,
                "web": f"http://testserver/authors/{self.entry_author.id}",
                "github": "",
                "profileImage": "",
            },
            "id": like_id,
            "object": self.entry_fqid,
        }

        response = self.client.post(
            inbox_url,
            data=payload,
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("commenter", "StrongPass123!"),
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(Like.objects.filter(id=like_id).exists())

    def test_like_id_is_full_url_fqid(self):
        self._login_comment_author()
        response = self._post_like(self.author.id, self.entry.id)

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertTrue(data["id"].startswith("http://"))
        self.assertIn("/liked/", data["id"])

    def test_non_authenticated_cannot_like(self):
        response = self._post_like(self.author.id, self.entry.id)

        self.assertIn(response.status_code, [401, 403])
        data = response.json()
        self.assertIn("detail", data)

    def test_author_can_like_comment(self):
        comment = self._create_comment_direct(serial="us15-like-comment-1", text="target")
        self._login_comment_author()

        response = self.client.post(
            self._entry_likes_url(self.author.id, self.entry.id),
            data={"object": comment.id},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["type"], "like")
        self.assertEqual(data["object"], comment.id)
        self.assertTrue(Like.objects.filter(object_fqid=comment.id).exists())

    def test_author_cannot_like_comment_twice(self):
        comment = self._create_comment_direct(serial="us15-like-comment-2", text="target")
        self._login_comment_author()

        first = self.client.post(
            self._entry_likes_url(self.author.id, self.entry.id),
            data={"object": comment.id},
            content_type="application/json",
        )
        second = self.client.post(
            self._entry_likes_url(self.author.id, self.entry.id),
            data={"object": comment.id},
            content_type="application/json",
        )

        self.assertEqual(first.status_code, 201)
        first_data = first.json()
        self.assertEqual(first_data["type"], "like")
        self.assertEqual(second.status_code, 200)
        second_data = second.json()
        self.assertEqual(second_data["type"], "like")
        self.assertEqual(Like.objects.filter(object_fqid=comment.id).count(), 1)

    def test_get_likes_on_comment_correct_json_format(self):
        comment = self._create_comment_direct(serial="us15-like-comment-3", text="target")
        self._login_comment_author()
        create_response = self.client.post(
            self._entry_likes_url(self.author.id, self.entry.id),
            data={"object": comment.id},
            content_type="application/json",
        )
        self.assertEqual(create_response.status_code, 201)
        create_data = create_response.json()
        self.assertEqual(create_data["type"], "like")

        comment_serial = comment.id.split("/commented/", 1)[1]
        comment_likes_url = (
            f"/api/authors/{self.entry_author.id}/entries/{self.entry.id}/comments/"
            f"{comment_serial}/likes"
        )
        response = self.client.get(comment_likes_url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        for key in ["type", "id", "web", "page_number", "size", "count", "src"]:
            self.assertIn(key, data)
        self.assertEqual(data["type"], "likes")

    def test_like_comment_object_field_is_comment_fqid(self):
        comment = self._create_comment_direct(serial="us15-like-comment-4", text="target")
        self._login_comment_author()

        response = self.client.post(
            self._entry_likes_url(self.author.id, self.entry.id),
            data={"object": comment.id},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["type"], "like")
        self.assertTrue(data["object"].startswith("http://"))
        self.assertIn("/commented/", data["object"])

    def test_inbox_receives_comment_like(self):
        comment = self._create_comment_direct(serial="us15-like-comment-5", text="target")
        inbox_url = f"/api/authors/{self.author.id}/inbox"
        like_id = f"http://testserver/api/authors/{self.entry_author.id}/liked/inbox-comment-like-1"
        payload = {
            "type": "like",
            "author": {
                "type": "author",
                "id": f"http://testserver/api/authors/{self.entry_author.id}",
                "host": "http://testserver/api/",
                "displayName": self.entry_author.display_name,
                "web": f"http://testserver/authors/{self.entry_author.id}",
                "github": "",
                "profileImage": "",
            },
            "id": like_id,
            "object": comment.id,
        }

        response = self.client.post(
            inbox_url,
            data=payload,
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("commenter", "StrongPass123!"),
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(Like.objects.filter(id=like_id).exists())
        self.assertTrue(Like.objects.filter(id=like_id, object_fqid=comment.id).exists())
