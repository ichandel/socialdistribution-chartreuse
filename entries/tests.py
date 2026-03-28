from datetime import timedelta
from io import BytesIO
from urllib.parse import urlparse

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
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

    def test_image_entry_shows_hosted_url_and_markdown_snippet(self):
        self.client.login(username="entryuser", password="entrypass123")
        from PIL import Image

        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        image_file = SimpleUploadedFile(
            "hosted.png",
            image_buffer.read(),
            content_type="image/png",
        )
        entry = Entry.objects.create(
            author=self.author,
            title="Hosted image",
            content="",
            content_type="image/png",
            visibility="PUBLIC",
            image_data=image_file.read(),
            image_name="hosted.png",
        )

        response = self.client.get(reverse("entry-list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Hosted image URL")
        expected_url = f"http://testserver{reverse('entry-image', args=[entry.id])}"
        self.assertContains(response, expected_url)
        self.assertContains(response, f"![Hosted image]({expected_url})")

    def test_friends_image_requires_friend_visibility_allowance(self):
        from PIL import Image

        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        image_file = SimpleUploadedFile(
            "friends.png",
            image_buffer.read(),
            content_type="image/png",
        )
        entry = Entry.objects.create(
            author=self.author,
            title="Friends image",
            content="",
            content_type="image/png",
            visibility="FRIENDS",
            image_data=image_file.read(),
            image_name="friends.png",
        )

        image_url = reverse("entry-image", args=[entry.id])

        anonymous_response = self.client.get(image_url)
        self.assertEqual(anonymous_response.status_code, 404)

        viewer_user = get_user_model().objects.create_user(
            username="friends_viewer",
            password="viewerpass123",
        )
        viewer_author = Author.objects.get(user=viewer_user)

        self.client.login(username="friends_viewer", password="viewerpass123")
        not_friend_response = self.client.get(image_url)
        self.assertEqual(not_friend_response.status_code, 404)

        FollowRequest.objects.create(
            actor=viewer_author,
            object=self.author,
            status=FollowRequest.STATUS_APPROVED,
        )
        one_way_response = self.client.get(image_url)
        self.assertEqual(one_way_response.status_code, 404)

        FollowRequest.objects.create(
            actor=self.author,
            object=viewer_author,
            status=FollowRequest.STATUS_APPROVED,
        )
        friend_response = self.client.get(image_url)
        self.assertEqual(friend_response.status_code, 200)
        self.assertEqual(friend_response["Content-Type"], "image/png")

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

    def test_markdown_entry_renders_image_link_as_img_tag(self):
        """US-15: CommonMark entries can link to images; rendered markdown includes <img>."""
        entry = Entry.objects.create(
            author=self.author,
            title="Post with image link",
            content="Here is a picture: ![a diagram](http://testserver/entries/99/image/)",
            content_type="text/markdown",
            visibility="PUBLIC",
        )
        from entries.templatetags.entry_extras import render_entry_content

        rendered = render_entry_content(entry)
        self.assertIn("<img", rendered)
        self.assertIn('src="http://testserver/entries/99/image/"', rendered)
        self.assertIn('alt="a diagram"', rendered)
        self.assertIn("Here is a picture:", rendered)

    def test_markdown_entry_page_renders_node_hosted_image_url_as_img_tag(self):
        # this test was created with help from ChatGPT 5.2, "Test that a hosted image can be used in a commonmark post using
        # the images url and md image link notation", March 16, 2026, Ishaan Chandel, https://chatgpt.com/

        from PIL import Image

        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
        image_bytes = image_buffer.getvalue()
        image_entry = Entry.objects.create(
            author=self.author,
            title="Hosted image asset",
            content="",
            content_type="image/png",
            visibility="PUBLIC",
            image_data=image_bytes,
            image_name="node-hosted.png",
        )
        hosted_url = f"http://testserver{reverse('entry-image', args=[image_entry.id])}"

        markdown_entry = Entry.objects.create(
            author=self.author,
            title="Markdown reusing hosted image",
            content=f"Here is a hosted image: ![node image]({hosted_url})",
            content_type="text/markdown",
            visibility="PUBLIC",
        )

        response = self.client.get(reverse("entry-detail", args=[markdown_entry.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<img", html=False)
        self.assertContains(response, f'src="{hosted_url}"', html=False)
        self.assertContains(response, 'alt="node image"', html=False)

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
            image_data=image_file.read(),
            image_name="test.png",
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
        self.assertFalse(entry.has_image)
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
            image_data=image_file.read(),
            image_name="keep.png",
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
        self.assertTrue(entry.has_image)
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
            image_data=image_file.read(),
            image_name="switch.png",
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
        self.assertFalse(entry.has_image)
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
        
class StreamFollowerVisibilityTests(TestCase):
    """
    User Story 30: followers can see UNLISTED entries from authors they follow.
    I, Ishaan Chandel, partially used ChatGPT to deduce how to structure these tests and any test cases I may have missed.
    ChatGPT 5.2, "What test cases do I need to test for a post that should only be visible by a user's followers?" "What are Django TestCase Models and how do I use them?", Feb 28, 2026
    """

    def setUp(self):
        self.viewer_user = get_user_model().objects.create_user(
            username="stream_viewer", password="p"
        )
        self.viewer = Author.objects.get(user=self.viewer_user)
        self.viewer.host = "http://127.0.0.1:8000/"
        self.viewer.save()

        self.poster_user = get_user_model().objects.create_user(
            username="stream_poster", password="p"
        )
        self.poster = Author.objects.get(user=self.poster_user)
        self.poster.host = "http://127.0.0.1:8000/"
        self.poster.save()

    def _approve_follow(self, actor, object):
        from follows.models import FollowRequest
        FollowRequest.objects.create(
            actor=actor, object=object, status=FollowRequest.STATUS_APPROVED
        )

    def test_follower_sees_unlisted_entry_from_followed_author(self):
        self._approve_follow(self.viewer, self.poster)
        Entry.objects.create(
            author=self.poster,
            title="Unlisted Post by Someone I Follow",
            content="you should see this",
            visibility="UNLISTED",
        )
        self.client.login(username="stream_viewer", password="p")
        response = self.client.get(reverse("stream-page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unlisted Post by Someone I Follow")

    def test_non_follower_does_not_see_unlisted_entry(self):
        Entry.objects.create(
            author=self.poster,
            title="Unlisted Post by Someone I Do Not Follow",
            content="you should not see this",
            visibility="UNLISTED",
        )
        self.client.login(username="stream_viewer", password="p")
        response = self.client.get(reverse("stream-page"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Unlisted Post by Someone I Do Not Follow")

    def test_pending_follow_does_not_unlock_unlisted_entry(self):
        from follows.models import FollowRequest
        FollowRequest.objects.create(
            actor=self.viewer, object=self.poster, status=FollowRequest.STATUS_PENDING
        )
        Entry.objects.create(
            author=self.poster,
            title="Unlisted Post Waiting on Follow Approval",
            content="you should still not see this",
            visibility="UNLISTED",
        )
        self.client.login(username="stream_viewer", password="p")
        response = self.client.get(reverse("stream-page"))
        self.assertNotContains(response, "Unlisted Post Waiting on Follow Approval")

    def test_follower_still_sees_public_entry_from_followed_author(self):
        self._approve_follow(self.viewer, self.poster)
        Entry.objects.create(
            author=self.poster,
            title="Public Post From Someone I Follow",
            content="you should see this",
            visibility="PUBLIC",
        )
        self.client.login(username="stream_viewer", password="p")
        response = self.client.get(reverse("stream-page"))
        self.assertContains(response, "Public Post From Someone I Follow")

class FriendsOnlyEntryAccessTests(TestCase):
    """US-29: only friends can view friends-only entries via direct link; this does not cover the stream page, since that is part of US-31."""

    def setUp(self):
        from follows.models import FollowRequest

        self.owner_user = get_user_model().objects.create_user(
            username="owner_user", password="p1"
        )
        self.owner = Author.objects.get(user=self.owner_user)
        self.owner.host = "http://127.0.0.1:8000/"
        self.owner.save()

        self.friend_user = get_user_model().objects.create_user(
            username="friend_user", password="p2"
        )
        self.friend = Author.objects.get(user=self.friend_user)
        self.friend.host = "http://127.0.0.1:8000/"
        self.friend.save()

        self.stranger_user = get_user_model().objects.create_user(  # non-friend user
            username="stranger_user", password="p3"
        )
        self.stranger = Author.objects.get(user=self.stranger_user)
        self.stranger.host = "http://127.0.0.1:8000/"
        self.stranger.save()

        # Make owner and friend mutual (friends)
        FollowRequest.objects.create(
            actor=self.owner, object=self.friend, status=FollowRequest.STATUS_APPROVED
        )
        FollowRequest.objects.create(
            actor=self.friend, object=self.owner, status=FollowRequest.STATUS_APPROVED
        )

        self.entry = Entry.objects.create(
            author=self.owner,
            title="Friends Only Entry",
            content="content for my friends",
            visibility="FRIENDS",
        )

    def test_owner_can_view_own_friends_only_entry(self):
        self.client.login(username="owner_user", password="p1")
        response = self.client.get(reverse("entry-detail", args=[self.entry.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "content for my friends")

    def test_friend_can_view_friends_only_entry(self):
        self.client.login(username="friend_user", password="p2")
        response = self.client.get(reverse("entry-detail", args=[self.entry.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "content for my friends")

    def test_stranger_can_not_view_friends_only_entry(self):
        self.client.login(username="stranger_user", password="p3")
        response = self.client.get(reverse("entry-detail", args=[self.entry.id]))
        self.assertEqual(response.status_code, 404)

    def test_anonymous_user_can_not_view_friends_only_entry(self):  # all users should be logged in, but just in case
        response = self.client.get(reverse("entry-detail", args=[self.entry.id]))
        self.assertEqual(response.status_code, 404)

    def test_follower_can_not_view_friends_only_entry(self):
        from follows.models import FollowRequest
        FollowRequest.objects.create(
            actor=self.stranger, object=self.owner, status=FollowRequest.STATUS_APPROVED
        )
        self.client.login(username="stranger_user", password="p3")
        response = self.client.get(reverse("entry-detail", args=[self.entry.id]))
        self.assertEqual(response.status_code, 404)

# I, Ishaan Chandel, used ChatGPT 5.2 to figure out how to test for the presence of an entry in the Django
# Admin Panel UI, as well as how to run the test when faced with whitenoise static file errors, resulting in
# the below decorator and test class. This includes code snippets. Any AI-assisted code was reviewed, manually tested
# , and edited before submission.
# https://chatgpt.com/, March 14, 2026 "How can I test the presence of an object in Django's built-in Admin Panel UI?"
@override_settings(
    STORAGES={
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class DeletedEntryAdminPanelTests(TestCase):
    """ US-34: As an author, I don't want anyone except the node admin to see my deleted entries. """
    def setUp(self):
        user_model = get_user_model()
        self.author_user = user_model.objects.create_user(
            username="deletedentryowner",
            password="aStrongPassword!23",
        )
        self.author = Author.objects.get(user=self.author_user)
        self.entry = Entry.objects.create(
            author=self.author,
            title="deleted entry",
            content="node admins should see this",
            visibility="PUBLIC",
            is_deleted=True,
        )
        self.admin_user = user_model.objects.create_superuser(
            username="nodeadmin",
            email="admin@example.com",
            password="anAdminPass!23",
        )

    def test_deleted_entry_is_visible_in_django_admin_ui(self):
        self.client.force_login(self.admin_user)

        # gets response for Django Admin Panel entries
        changelist_response = self.client.get(reverse("admin:entries_entry_changelist"))
        self.assertEqual(changelist_response.status_code, 200)
        self.assertContains(changelist_response, "deleted entry")
        self.assertContains(changelist_response, "deleted")

        # gets response for Django Admin Panel entry's specific view page
        change_response = self.client.get(
            reverse("admin:entries_entry_change", args=[self.entry.id])
        )
        self.assertEqual(change_response.status_code, 200)
        self.assertContains(change_response, "deleted entry")
        self.assertContains(change_response, 'name="is_deleted"')

class EntryApiTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner_user = user_model.objects.create_user(
            username="apiowner",
            password="StrongPass123!",
        )
        self.other_user = user_model.objects.create_user(
            username="apiother",
            password="StrongPass123!",
        )
        self.owner = Author.objects.get(user=self.owner_user)
        self.owner.host = "http://127.0.0.1:8000/"
        self.owner.save()
        self.other = Author.objects.get(user=self.other_user)
        self.other.host = "http://127.0.0.1:8000/"
        self.other.save()

        self.entries_url = f"/api/authors/{self.owner.id}/entries"

    def test_owner_can_create_entry_via_api(self):
        self.client.login(username="apiowner", password="StrongPass123!")
        response = self.client.post(
            self.entries_url,
            data={
                "title": "API post",
                "content": "made over API",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload["type"], "entry")
        self.assertTrue(payload["id"].startswith("http://127.0.0.1:8000/api/authors/"))
        self.assertEqual(payload["author"]["id"], self.owner.fqid)
        self.assertEqual(payload["title"], "API post")
        self.assertEqual(payload["contentType"], "text/plain")
        self.assertTrue(Entry.objects.filter(author=self.owner, title="API post").exists())

    def test_owner_can_create_image_entry_via_api_multipart_and_fetch_hosted_image(self):
        # this test was created with help from ChatGPT 5.2, "How do I write a test case for an api command to create an 
        # image?", March 16, 2026, Ishaan Chandel, https://chatgpt.com/
        from PIL import Image

        self.client.login(username="apiowner", password="StrongPass123!")
        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), "white").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        image_file = SimpleUploadedFile(
            "api-image.png",
            image_buffer.read(),
            content_type="image/png",
        )

        response = self.client.post(
            self.entries_url,
            data={
                "title": "API hosted image",
                "content": "",
                "contentType": "image/png",
                "visibility": "PUBLIC",
                "image": image_file,
            },
        )

        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload["contentType"], "image/png")
        image_url = payload.get("image", "")
        self.assertTrue(image_url)

        entry = Entry.objects.get(author=self.owner, title="API hosted image")
        self.assertIn(f"/entries/{entry.id}/image/", image_url)

        image_response = self.client.get(urlparse(image_url).path)
        self.assertEqual(image_response.status_code, 200)
        self.assertEqual(image_response["Content-Type"], "image/png")

    def test_unauthenticated_cannot_create_entry_via_api(self):
        response = self.client.post(
            self.entries_url,
            data={
                "title": "Blocked",
                "content": "x",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_only_owner_can_create_under_author_id(self):
        self.client.login(username="apiother", password="StrongPass123!")
        response = self.client.post(
            self.entries_url,
            data={
                "title": "Nope",
                "content": "x",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_get_entries_collection_returns_public_for_non_owner(self):
        Entry.objects.create(
            author=self.owner,
            title="Public visible",
            content="hello",
            visibility="PUBLIC",
        )
        Entry.objects.create(
            author=self.owner,
            title="Friends hidden",
            content="secret",
            visibility="FRIENDS",
        )
        response = self.client.get(self.entries_url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "entries")
        titles = [entry["title"] for entry in data["src"]]
        self.assertIn("Public visible", titles)
        self.assertNotIn("Friends hidden", titles)

    def test_owner_can_update_entry_via_api(self):
        entry = Entry.objects.create(
            author=self.owner,
            title="Original API",
            content="old",
            content_type="text/plain",
            visibility="PUBLIC",
        )
        self.client.login(username="apiowner", password="StrongPass123!")
        response = self.client.put(
            f"/api/authors/{self.owner.id}/entries/{entry.id}",
            data={
                "title": "Updated API",
                "content": "new body",
                "contentType": "text/markdown",
                "visibility": "UNLISTED",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        entry.refresh_from_db()
        self.assertEqual(entry.title, "Updated API")
        self.assertEqual(entry.content, "new body")
        self.assertEqual(entry.content_type, "text/markdown")
        self.assertEqual(entry.visibility, "UNLISTED")

    def test_owner_can_soft_delete_entry_via_api(self):
        entry = Entry.objects.create(
            author=self.owner,
            title="Delete API",
            content="x",
            visibility="PUBLIC",
        )
        self.client.login(username="apiowner", password="StrongPass123!")
        response = self.client.delete(f"/api/authors/{self.owner.id}/entries/{entry.id}")
        self.assertEqual(response.status_code, 204)
        entry.refresh_from_db()
        self.assertTrue(entry.is_deleted)

    # checks if deleted entry is hidden from api
    def test_deleted_entry_detail_returns_not_found_via_api(self):
        entry = Entry.objects.create(
            author=self.owner,
            title="deleted entry",
            content="x",
            visibility="PUBLIC",
        )
        self.client.login(username="apiowner", password="StrongPass123!")
        delete_response = self.client.delete(
            f"/api/authors/{self.owner.id}/entries/{entry.id}"
        )
        self.assertEqual(delete_response.status_code, 204)

        detail_response = self.client.get(
            f"/api/authors/{self.owner.id}/entries/{entry.id}"
        )
        self.assertEqual(detail_response.status_code, 404)

    # checks if deleted entry is hidden from author's entries list
    def test_deleted_entry_is_hidden_from_author_entries_list_api(self):
        visible_entry = Entry.objects.create(
            author=self.owner,
            title="visible",
            content="x",
            visibility="PUBLIC",
        )
        hidden_entry = Entry.objects.create(
            author=self.owner,
            title="deleted",
            content="x",
            visibility="PUBLIC",
        )
        self.client.login(username="apiowner", password="StrongPass123!")
        delete_response = self.client.delete(
            f"/api/authors/{self.owner.id}/entries/{hidden_entry.id}"
        )
        self.assertEqual(delete_response.status_code, 204)

        response = self.client.get(self.entries_url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        titles = [entry["title"] for entry in data["src"]]
        self.assertIn(visible_entry.title, titles)
        self.assertNotIn(hidden_entry.title, titles)

    def test_entry_detail_contains_share_url_for_public_entry(self):
        entry = Entry.objects.create(
            author=self.owner,
            title="Share me",
            content="shareable",
            visibility="PUBLIC",
        )
        response = self.client.get(reverse("entry-detail", args=[entry.pk]))
        self.assertEqual(response.status_code, 200)
        expected_url = f"http://testserver/entries/{entry.pk}/"
        self.assertContains(response, expected_url)
        self.assertContains(response, "copy-link-btn")

    def test_entry_detail_contains_share_url_for_unlisted_entry(self):
        entry = Entry.objects.create(
            author=self.owner,
            title="Unlisted share",
            content="unlisted shareable",
            visibility="UNLISTED",
        )
        response = self.client.get(reverse("entry-detail", args=[entry.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "copy-link-btn")

    def test_entry_detail_has_no_share_button_for_friends_only_entry(self):
        entry = Entry.objects.create(
            author=self.owner,
            title="Friends share",
            content="friends only",
            visibility="FRIENDS",
        )
        self.client.login(username="apiowner", password="StrongPass123!")
        response = self.client.get(reverse("entry-detail", args=[entry.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "copy-link-btn")

    def test_non_owner_cannot_modify_entry_via_api(self):
        entry = Entry.objects.create(
            author=self.owner,
            title="Owner entry",
            content="x",
            visibility="PUBLIC",
        )
        self.client.login(username="apiother", password="StrongPass123!")
        put_response = self.client.put(
            f"/api/authors/{self.owner.id}/entries/{entry.id}",
            data={
                "title": "Hacked",
                "content": "y",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            },
            content_type="application/json",
        )
        delete_response = self.client.delete(f"/api/authors/{self.owner.id}/entries/{entry.id}")
        self.assertEqual(put_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)


class EntryFqidCanonicalTests(TestCase):
    """Remote replicated entries must expose canonical entry.fqid, not local integer id."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="fqiduser",
            password="StrongPass123!",
        )
        self.author = Author.objects.get(user=self.user)
        self.author.host = "http://127.0.0.1:8000/"
        self.author.save()

    def test_remote_entry_uses_stored_fqid_in_api_and_views_helpers(self):
        from entries import api_views
        from entries.views import _entry_fqid as views_entry_fqid

        remote_author = Author.objects.create(
            user=None,
            fqid="https://remote.example/api/authors/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            host="https://remote.example/",
            display_name="R",
        )
        canonical = (
            "https://remote.example/api/authors/"
            "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee/entries/42"
        )
        entry = Entry.objects.create(
            author=remote_author,
            title="replicated",
            content="x",
            content_type="text/plain",
            visibility="PUBLIC",
            fqid=canonical,
        )
        self.assertEqual(api_views._entry_fqid(entry), canonical)
        self.assertEqual(views_entry_fqid(entry), canonical)

    def test_local_entry_builds_fqid_when_not_stored(self):
        from entries import api_views
        from entries.views import _entry_fqid as views_entry_fqid

        entry = Entry.objects.create(
            author=self.author,
            title="local",
            content="x",
            content_type="text/plain",
            visibility="PUBLIC",
        )
        expected = f"{self.author.fqid.rstrip('/')}/entries/{entry.id}"
        self.assertEqual(api_views._entry_fqid(entry), expected)
        self.assertEqual(views_entry_fqid(entry), expected)
