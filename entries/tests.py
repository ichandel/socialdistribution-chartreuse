from datetime import timedelta
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from authors.models import Author

from .models import Entry

from follows.models import FollowRequest


class EntryBrowserFlowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="entryuser",
            password="entrypass123",
        )
        self.author = Author.objects.get(user=self.user)
        self.author.display_name = "Entry User"
        self.author.host = "http://127.0.0.1:8000/"
        self.author.save()

    def test_entries_pages_require_login(self):
        list_response = self.client.get(reverse("entry-list"))
        create_response = self.client.get(reverse("entry-create"))
        stream_response = self.client.get(reverse("stream-page"))

        self.assertEqual(list_response.status_code, 302)
        self.assertEqual(create_response.status_code, 302)
        self.assertEqual(stream_response.status_code, 302)

    def test_logged_in_author_can_create_entry_from_browser(self):
        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.post(
            reverse("entry-create"),
            {
                "title": "My first entry",
                "content": "Hello from browser form",
                "content_type": "text/plain",
                "visibility": "PUBLIC",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Entry.objects.filter(author=self.author, title="My first entry").exists()
        )

    def test_logged_in_author_can_create_image_entry_from_browser(self):
        self.client.login(username="entryuser", password="entrypass123")
        from PIL import Image

        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        image_file = SimpleUploadedFile(
            "test.png",
            image_buffer.read(),
            content_type="image/png",
        )
        response = self.client.post(
            reverse("entry-create"),
            {
                "title": "Image entry",
                "content": "",
                "content_type": "image/png",
                "visibility": "PUBLIC",
                "image": image_file,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Entry.objects.filter(author=self.author, title="Image entry").exists()
        )

    def test_plain_text_entry_rejects_image_upload(self):
        self.client.login(username="entryuser", password="entrypass123")
        from PIL import Image

        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        image_file = SimpleUploadedFile(
            "test.png",
            image_buffer.read(),
            content_type="image/png",
        )
        response = self.client.post(
            reverse("entry-create"),
            {
                "title": "Bad combo",
                "content": "This is plain text",
                "content_type": "text/plain",
                "visibility": "PUBLIC",
                "image": image_file,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Image uploads are only allowed for image content types.",
        )

    def test_logged_in_author_can_create_all_supported_visibility_types(self):
        self.client.login(username="entryuser", password="entrypass123")
        for visibility in ["PUBLIC", "UNLISTED", "FRIENDS"]:
            response = self.client.post(
                reverse("entry-create"),
                {
                    "title": f"{visibility} entry",
                    "content": f"{visibility} content",
                    "content_type": "text/plain",
                    "visibility": visibility,
                },
            )
            self.assertEqual(response.status_code, 302)

        self.assertTrue(
            Entry.objects.filter(author=self.author, title="PUBLIC entry").exists()
        )
        self.assertTrue(
            Entry.objects.filter(author=self.author, title="UNLISTED entry").exists()
        )
        self.assertTrue(
            Entry.objects.filter(author=self.author, title="FRIENDS entry").exists()
        )

    def test_entries_page_shows_only_logged_in_authors_entries(self):
        other_user = get_user_model().objects.create_user(
            username="other",
            password="otherpass123",
        )
        other_author = Author.objects.get(user=other_user)
        other_author.display_name = "Other User"
        other_author.host = "http://127.0.0.1:8000/"
        other_author.save()
        Entry.objects.create(
            author=self.author,
            title="Mine",
            content="mine",
            visibility="PUBLIC",
        )
        Entry.objects.create(
            author=other_author,
            title="Not mine",
            content="other",
            visibility="PUBLIC",
        )

        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.get(reverse("entry-list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Mine")
        self.assertNotContains(response, "Not mine")

    def test_stream_shows_public_entries_and_own_private_entries(self):
        other_user = get_user_model().objects.create_user(
            username="other2",
            password="otherpass123",
        )
        other_author = Author.objects.get(user=other_user)
        other_author.display_name = "Other User 2"
        other_author.host = "http://127.0.0.1:8000/"
        other_author.save()
        Entry.objects.create(
            author=self.author,
            title="My friends entry",
            content="my private-ish content",
            visibility="FRIENDS",
        )
        Entry.objects.create(
            author=other_author,
            title="Public by other",
            content="public content",
            visibility="PUBLIC",
        )
        Entry.objects.create(
            author=other_author,
            title="Unlisted by other",
            content="hidden content",
            visibility="UNLISTED",
        )

        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.get(reverse("stream-page"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My friends entry")
        self.assertContains(response, "Public by other")
        self.assertNotContains(response, "Unlisted by other")

    def test_stream_sorts_entries_newest_first(self):
        older = Entry.objects.create(
            author=self.author,
            title="Older",
            content="old",
            visibility="PUBLIC",
        )
        newer = Entry.objects.create(
            author=self.author,
            title="Newer",
            content="new",
            visibility="PUBLIC",
        )
        older.published_at = timezone.now() - timedelta(days=1)
        older.save(update_fields=["published_at"])
        newer.published_at = timezone.now()
        newer.save(update_fields=["published_at"])

        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.get(reverse("stream-page"))
        content = response.content.decode()

        self.assertLess(content.index("Newer"), content.index("Older"))

    def test_stream_renders_markdown_content(self):
        Entry.objects.create(
            author=self.author,
            title="Markdown post",
            content="**bold** and *italic*",
            content_type="text/markdown",
            visibility="PUBLIC",
        )

        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.get(reverse("stream-page"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<strong>bold</strong>", html=False)
        self.assertContains(response, "<em>italic</em>", html=False)

    def test_anonymous_user_can_view_public_entry_by_link(self):
        entry = Entry.objects.create(
            author=self.author,
            title="Public by link",
            content="public content visible",
            visibility="PUBLIC",
        )

        response = self.client.get(reverse("entry-detail", args=[entry.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "public content visible")

    def test_anonymous_user_can_view_unlisted_entry_by_link(self):
        entry = Entry.objects.create(
            author=self.author,
            title="Unlisted by link",
            content="unlisted content visible",
            visibility="UNLISTED",
        )

        response = self.client.get(reverse("entry-detail", args=[entry.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "unlisted content visible")

    def test_anonymous_user_cannot_view_friends_only_entry(self):
        entry = Entry.objects.create(
            author=self.author,
            title="Friends by link",
            content="friends content hidden",
            visibility="FRIENDS",
        )

        response = self.client.get(reverse("entry-detail", args=[entry.id]))

        self.assertNotEqual(response.status_code, 200)

    def test_author_can_edit_own_entry(self):
        entry = Entry.objects.create(
            author=self.author,
            title="Original",
            content="original text",
            content_type="text/plain",
            visibility="PUBLIC",
        )
        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.post(
            reverse("entry-edit", args=[entry.id]),
            {
                "title": "Updated",
                "content": "updated text",
                "content_type": "text/plain",
                "visibility": "PUBLIC",
            },
        )

        self.assertEqual(response.status_code, 302)
        entry.refresh_from_db()
        self.assertEqual(entry.title, "Updated")
        self.assertEqual(entry.content, "updated text")

    def test_author_cannot_edit_others_entry(self):
        other_user = get_user_model().objects.create_user(
            username="other3",
            password="otherpass123",
        )
        other_author = Author.objects.get(user=other_user)
        other_entry = Entry.objects.create(
            author=other_author,
            title="Other entry",
            content="nope",
            visibility="PUBLIC",
        )

        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.get(reverse("entry-edit", args=[other_entry.id]))
        self.assertEqual(response.status_code, 404)

    def test_author_can_soft_delete_own_entry(self):
        entry = Entry.objects.create(
            author=self.author,
            title="Delete me",
            content="to be deleted",
            visibility="PUBLIC",
        )
        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.post(reverse("entry-delete", args=[entry.id]))

        self.assertEqual(response.status_code, 302)
        entry.refresh_from_db()
        self.assertTrue(entry.is_deleted)

        list_response = self.client.get(reverse("entry-list"))
        self.assertNotContains(list_response, "Delete me")

    def test_author_cannot_delete_others_entry(self):
        other_user = get_user_model().objects.create_user(
            username="other4",
            password="otherpass123",
        )
        other_author = Author.objects.get(user=other_user)
        other_entry = Entry.objects.create(
            author=other_author,
            title="Other entry delete",
            content="still there",
            visibility="PUBLIC",
        )

        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.post(reverse("entry-delete", args=[other_entry.id]))
        self.assertEqual(response.status_code, 404)

    def test_author_can_remove_image_when_editing_entry(self):
        from PIL import Image

        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        image_file = SimpleUploadedFile(
            "test.png",
            image_buffer.read(),
            content_type="image/png",
        )
        entry = Entry.objects.create(
            author=self.author,
            title="Image post",
            content="",
            content_type="image/png",
            visibility="PUBLIC",
            image=image_file,
        )

        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.post(
            reverse("entry-edit", args=[entry.id]),
            {
                "title": "Converted to text",
                "content": "Now text only",
                "content_type": "text/plain",
                "visibility": "PUBLIC",
                "remove_image": "1",
            },
        )

        self.assertEqual(response.status_code, 302)
        entry.refresh_from_db()
        self.assertFalse(bool(entry.image))
        self.assertEqual(entry.content_type, "text/plain")

    def test_author_can_edit_image_entry_without_reuploading_image(self):
        from PIL import Image

        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        image_file = SimpleUploadedFile(
            "keep.png",
            image_buffer.read(),
            content_type="image/png",
        )
        entry = Entry.objects.create(
            author=self.author,
            title="Image post",
            content="",
            content_type="image/png",
            visibility="PUBLIC",
            image=image_file,
        )

        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.post(
            reverse("entry-edit", args=[entry.id]),
            {
                "title": "Retitled image post",
                "content": "",
                "content_type": "image/png",
                "visibility": "PUBLIC",
            },
        )

        self.assertEqual(response.status_code, 302)
        entry.refresh_from_db()
        self.assertTrue(bool(entry.image))
        self.assertEqual(entry.title, "Retitled image post")

    def test_switching_image_entry_to_markdown_removes_existing_image(self):
        from PIL import Image

        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        image_file = SimpleUploadedFile(
            "switch.png",
            image_buffer.read(),
            content_type="image/png",
        )
        entry = Entry.objects.create(
            author=self.author,
            title="Image to markdown",
            content="",
            content_type="image/png",
            visibility="PUBLIC",
            image=image_file,
        )

        self.client.login(username="entryuser", password="entrypass123")
        response = self.client.post(
            reverse("entry-edit", args=[entry.id]),
            {
                "title": "Now markdown",
                "content": "**hello**",
                "content_type": "text/markdown",
                "visibility": "PUBLIC",
            },
        )

        self.assertEqual(response.status_code, 302)
        entry.refresh_from_db()
        self.assertFalse(bool(entry.image))
        self.assertEqual(entry.content_type, "text/markdown")
        self.assertEqual(entry.content, "**hello**")

class UserStory31StreamVisibilityTests(TestCase):
    def setUp(self):
        self.user_a = get_user_model().objects.create_user(username="authorA", password="password123")
        self.author_a = Author.objects.get(user=self.user_a)

        self.user_b = get_user_model().objects.create_user(username="authorB", password="password123")
        self.author_b = Author.objects.get(user=self.user_b)

        self.public_entry = Entry.objects.create(author=self.author_a, title="Public Post", visibility="PUBLIC")
        self.unlisted_entry = Entry.objects.create(author=self.author_a, title="Unlisted Post", visibility="UNLISTED")
        self.friends_entry = Entry.objects.create(author=self.author_a, title="Friends Post", visibility="FRIENDS")

    def test_stream_no_relationship_sees_only_public(self):
        self.client.login(username="authorB", password="password123")
        response = self.client.get(reverse("stream-page"))
        
        self.assertContains(response, "Public Post")
        self.assertNotContains(response, "Unlisted Post")
        self.assertNotContains(response, "Friends Post")

    def test_stream_follower_sees_unlisted_and_public(self):
        FollowRequest.objects.create(actor=self.author_b, object=self.author_a, status=FollowRequest.STATUS_APPROVED)

        self.client.login(username="authorB", password="password123")
        response = self.client.get(reverse("stream-page"))
        
        self.assertContains(response, "Public Post")
        self.assertContains(response, "Unlisted Post")
        self.assertNotContains(response, "Friends Post")

    def test_stream_mutual_friends_see_all(self):
        FollowRequest.objects.create(actor=self.author_b, object=self.author_a, status=FollowRequest.STATUS_APPROVED)
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_APPROVED)

        self.client.login(username="authorB", password="password123")
        response = self.client.get(reverse("stream-page"))
    
        self.assertContains(response, "Public Post")
        self.assertContains(response, "Unlisted Post")
        self.assertContains(response, "Friends Post")
