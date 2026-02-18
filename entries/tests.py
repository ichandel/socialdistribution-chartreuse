from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse

from authors.models import Author

from .models import Entry


class EntryBrowserFlowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="entryuser",
            password="entrypass123",
        )
        self.author = Author.objects.create(
            user=self.user,
            display_name="Entry User",
            host="http://127.0.0.1:8000/",
        )

    def test_entries_pages_require_login(self):
        list_response = self.client.get(reverse("entry-list"))
        create_response = self.client.get(reverse("entry-create"))

        self.assertEqual(list_response.status_code, 302)
        self.assertEqual(create_response.status_code, 302)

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

    def test_entries_page_shows_only_logged_in_authors_entries(self):
        other_user = get_user_model().objects.create_user(
            username="other",
            password="otherpass123",
        )
        other_author = Author.objects.create(
            user=other_user,
            display_name="Other User",
            host="http://127.0.0.1:8000/",
        )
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
