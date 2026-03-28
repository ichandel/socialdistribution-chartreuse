from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from authors.models import Author
from entries.models import Entry
from follows.models import FollowRequest

from .models import RemoteNode
from .http import get_remote_resource, post_to_inbox
from .outbound import (
    _extract_author_fqid,
    fan_out_comment,
    fan_out_entry,
    fan_out_like,
    fan_out_unlike,
)


class UserStory58RemoveNodeTests(TestCase):
    """US-58: removing nodes stops sharing to that node."""

    def setUp(self):
        user_model = get_user_model()
        self.local_user = user_model.objects.create_user(
            username="us58_local",
            password="StrongPass123!",
        )
        self.local_author = Author.objects.get(user=self.local_user)
        self.local_author.host = "http://127.0.0.1:8000/"
        self.local_author.save()

        # Remote authors are stored as proxy authors (user=None).
        self.remote_author = Author.objects.create(
            user=None,
            fqid="https://node-b.example.com/api/authors/222",
            host="https://node-b.example.com/",
            display_name="Remote Author",
            page="https://node-b.example.com/authors/222",
        )

        FollowRequest.objects.create(
            actor=self.remote_author,
            object=self.local_author,
            status=FollowRequest.STATUS_APPROVED,
        )

        self.entry = Entry.objects.create(
            author=self.local_author,
            title="US58 entry",
            content="hello",
            content_type="text/plain",
            visibility="PUBLIC",
        )

    def test_entry_is_shared_when_remote_node_exists(self):
        node = RemoteNode.objects.create(
            display_name="Node B",
            api_base_url="https://node-b.example.com/api/",
            username="nodeb",
            password="node-b-pass",
            is_active=True,
        )

        with patch("nodes.outbound.post_to_inbox") as mocked_post:
            fan_out_entry(self.entry)

        mocked_post.assert_called_once()
        called_node, called_fqid, called_payload = mocked_post.call_args[0]
        self.assertEqual(called_node.id, node.id)
        self.assertEqual(called_fqid, self.remote_author.fqid)
        self.assertEqual(called_payload["type"], "entry")

    def test_entry_is_not_shared_after_node_removed(self):
        RemoteNode.objects.create(
            display_name="Node B",
            api_base_url="https://node-b.example.com/api/",
            username="nodeb",
            password="node-b-pass",
            is_active=True,
        ).delete()

        with patch("nodes.outbound.post_to_inbox") as mocked_post:
            fan_out_entry(self.entry)

        mocked_post.assert_not_called()


class UserStory61DisableNodeTests(TestCase):
    """US-61: disabling a node stops node-to-node sharing for that connection."""

    def setUp(self):
        user_model = get_user_model()
        self.local_user = user_model.objects.create_user(
            username="us61_local",
            password="StrongPass123!",
        )
        self.local_author = Author.objects.get(user=self.local_user)
        self.local_author.host = "http://127.0.0.1:8000/"
        self.local_author.save()

        self.remote_author = Author.objects.create(
            user=None,
            fqid="https://node-c.example.com/api/authors/333",
            host="https://node-c.example.com/",
            display_name="Remote Author 61",
            page="https://node-c.example.com/authors/333",
        )
        FollowRequest.objects.create(
            actor=self.remote_author,
            object=self.local_author,
            status=FollowRequest.STATUS_APPROVED,
        )
        self.entry = Entry.objects.create(
            author=self.local_author,
            title="US61 entry",
            content="hello",
            content_type="text/plain",
            visibility="PUBLIC",
        )
        self.node = RemoteNode.objects.create(
            display_name="Node C",
            api_base_url="https://node-c.example.com/api/",
            username="nodec",
            password="node-c-pass",
            is_active=True,
        )

    def test_disabled_node_is_not_used_for_fan_out(self):
        self.node.is_active = False
        self.node.save(update_fields=["is_active"])

        with patch("nodes.outbound.post_to_inbox") as mocked_post:
            fan_out_entry(self.entry)

        mocked_post.assert_not_called()

    def test_reenabled_node_is_used_again_for_fan_out(self):
        self.node.is_active = False
        self.node.save(update_fields=["is_active"])
        self.node.is_active = True
        self.node.save(update_fields=["is_active"])

        with patch("nodes.outbound.post_to_inbox") as mocked_post:
            fan_out_entry(self.entry)

        mocked_post.assert_called_once()


class UserStory55AdminNodeTests(TestCase):
    """US-55: Admin can connect to remote nodes by entering URL, username, and password."""

    def test_remote_node_creation_without_code_edit(self):
        """
        Simulates the Admin UI saving a new remote node connection to the database
        using only the URL and credentials.
        """
        node = RemoteNode.objects.create(
            display_name="Team Chartreuse Target",
            api_base_url="https://target-node.herokuapp.com/api",
            username="federation",
            password="shared_secret_123",
        )

        saved_node = RemoteNode.objects.get(id=node.id)

        self.assertEqual(saved_node.api_base_url, "https://target-node.herokuapp.com/api/")
        self.assertEqual(saved_node.username, "federation")
        self.assertEqual(saved_node.password, "shared_secret_123")
        self.assertTrue(saved_node.is_active)

    def test_remote_node_string_representation(self):
        """Test the __str__ method displays the correct info for the Admin panel"""
        node = RemoteNode.objects.create(
            display_name="Node X",
            api_base_url="https://nodex.example.com/api/",
            username="nodex",
            password="password",
        )
        self.assertEqual(str(node), "Node X (https://nodex.example.com/api/)")


class UserStory60BasicAuthTests(TestCase):
    """US-60: node-to-node connections use HTTP Basic Auth instead of tokens."""
    # I, Ishaan Chandel, used ChatGPT 5.4 to help with test coverage and comprehensiveness.
    # "Am I missing any edge cases here? *test-code*" March 23, 2026, https://chatgpt.com/

    def setUp(self):
        self.node = RemoteNode.objects.create(
            display_name="Node Basic Auth",
            api_base_url="https://basic-auth-node.example.com/api/",
            username="feduser",
            password="basic-pass",
            is_active=True,
        )

    @patch("nodes.http.requests.post")
    def test_post_to_inbox_uses_http_basic_auth_credentials(self, mocked_post):
        mocked_post.return_value.status_code = 200
        mocked_post.return_value.text = ""

        payload = {"type": "follow", "summary": "Hello"}
        author_fqid = "https://basic-auth-node.example.com/api/authors/123"

        response = post_to_inbox(self.node, author_fqid, payload)

        self.assertEqual(response.status_code, 200)
        mocked_post.assert_called_once_with(
            "https://basic-auth-node.example.com/api/authors/123/inbox",
            json=payload,
            auth=("feduser", "basic-pass"),
            timeout=10,
        )

    @patch("nodes.http.requests.get")
    def test_get_remote_resource_uses_http_basic_auth_credentials(self, mocked_get):
        mocked_get.return_value.status_code = 200
        mocked_get.return_value.json.return_value = {
            "type": "author",
            "id": "https://basic-auth-node.example.com/api/authors/123",
        }

        payload = get_remote_resource(
            self.node,
            "https://basic-auth-node.example.com/api/authors/123",
        )

        self.assertEqual(
            payload["id"],
            "https://basic-auth-node.example.com/api/authors/123",
        )
        mocked_get.assert_called_once_with(
            "https://basic-auth-node.example.com/api/authors/123",
            auth=("feduser", "basic-pass"),
            timeout=10,
        )


class ExtractAuthorFqidTests(TestCase):
    def test_entry_fqid(self):
        fqid = "https://remote.example/api/authors/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee/entries/42"
        self.assertEqual(
            _extract_author_fqid(fqid),
            "https://remote.example/api/authors/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        )

    def test_commented_fqid(self):
        fqid = (
            "https://remote.example/api/authors/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee/"
            "commented/cccccccc-dddd-eeee-ffff-000000000000"
        )
        self.assertEqual(
            _extract_author_fqid(fqid),
            "https://remote.example/api/authors/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        )

    def test_invalid_returns_none(self):
        self.assertIsNone(_extract_author_fqid(""))
        self.assertIsNone(_extract_author_fqid("not-a-url"))

    def test_non_uuid_author_serial_supported(self):
        fqid = "https://remote.example/api/authors/alice-team-b/commented/c1"
        self.assertEqual(
            _extract_author_fqid(fqid),
            "https://remote.example/api/authors/alice-team-b",
        )


class FanOutCommentLikeTests(TestCase):
    """ fan_out_comment / fan_out_like POST to remote entry owner's inbox."""

    def setUp(self):
        user_model = get_user_model()
        self.local_user = user_model.objects.create_user(
            username="local_fanout",
            password="StrongPass123!",
        )
        self.local_author = Author.objects.get(user=self.local_user)
        self.local_author.host = "http://127.0.0.1:8000/"
        self.local_author.save()

        self.remote_author = Author.objects.create(
            user=None,
            fqid="https://remote-node.example.com/api/authors/bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
            host="https://remote-node.example.com/",
            display_name="Remote Owner",
            page="https://remote-node.example.com/authors/bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
        )
        self.remote_entry_fqid = (
            f"{self.remote_author.fqid.rstrip('/')}/entries/99"
        )
        self.node = RemoteNode.objects.create(
            display_name="Remote federation",
            api_base_url="https://remote-node.example.com/api/",
            username="pair_user",
            password="pair_pass",
            is_active=True,
        )

    def test_fan_out_comment_no_recipients_for_local_entry(self):
        """Local entry author with no remote followers does not POST anywhere."""
        from interactions.models import Comment

        entry = Entry.objects.create(
            author=self.local_author,
            title="x",
            content="y",
            content_type="text/plain",
            visibility="PUBLIC",
        )
        local_entry_fqid = f"{self.local_author.fqid.rstrip('/')}/entries/{entry.id}"
        c = Comment.objects.create(
            id="http://testserver/api/authors/x/commented/c1",
            author_data={"type": "author", "id": str(self.local_author.fqid)},
            local_author=self.local_author,
            comment="hi",
            contentType="text/plain",
            entry_fqid=local_entry_fqid,
        )
        with patch("nodes.outbound.post_to_inbox") as mocked:
            fan_out_comment(c)
        mocked.assert_not_called()

    def test_fan_out_comment_fans_out_to_remote_followers_for_local_entry(self):
        from interactions.models import Comment

        FollowRequest.objects.create(
            actor=self.remote_author,
            object=self.local_author,
            status=FollowRequest.STATUS_APPROVED,
        )
        entry = Entry.objects.create(
            author=self.local_author,
            title="local entry",
            content="y",
            content_type="text/plain",
            visibility="PUBLIC",
        )
        local_entry_fqid = f"{self.local_author.fqid.rstrip('/')}/entries/{entry.id}"
        c = Comment.objects.create(
            id="http://testserver/api/authors/x/commented/c1b",
            author_data={"type": "author", "id": str(self.local_author.fqid)},
            local_author=self.local_author,
            comment="hi followers",
            contentType="text/plain",
            entry_fqid=local_entry_fqid,
        )
        with patch("nodes.outbound.post_to_inbox") as mocked:
            fan_out_comment(c)
        mocked.assert_called_once()
        node_arg, fqid_arg, payload = mocked.call_args[0]
        self.assertEqual(node_arg.id, self.node.id)
        self.assertEqual(fqid_arg, self.remote_author.fqid)
        self.assertEqual(payload["type"], "comment")
        self.assertEqual(payload["entry"], local_entry_fqid)

    def test_fan_out_comment_calls_inbox_for_remote_entry(self):
        from interactions.models import Comment

        c = Comment.objects.create(
            id="http://testserver/api/authors/x/commented/c2",
            author_data={"type": "author", "id": str(self.local_author.fqid)},
            local_author=self.local_author,
            comment="hi remote",
            contentType="text/plain",
            entry_fqid=self.remote_entry_fqid,
        )
        with patch("nodes.outbound.post_to_inbox") as mocked:
            fan_out_comment(c)
        mocked.assert_called_once()
        node_arg, fqid_arg, payload = mocked.call_args[0]
        self.assertEqual(node_arg.id, self.node.id)
        self.assertEqual(fqid_arg, self.remote_author.fqid)
        self.assertEqual(payload["type"], "comment")
        self.assertEqual(payload["entry"], self.remote_entry_fqid)

    def test_fan_out_like_entry_for_remote_entry(self):
        from interactions.models import Like

        like = Like.objects.create(
            id="http://testserver/api/authors/x/liked/l1",
            author_data={"type": "author", "id": str(self.local_author.fqid)},
            local_author=self.local_author,
            object_fqid=self.remote_entry_fqid,
        )
        with patch("nodes.outbound.post_to_inbox") as mocked:
            fan_out_like(like)
        mocked.assert_called_once()
        _, fqid_arg, payload = mocked.call_args[0]
        self.assertEqual(fqid_arg, self.remote_author.fqid)
        self.assertEqual(payload["type"], "like")
        self.assertEqual(payload["object"], self.remote_entry_fqid)

    def test_fan_out_like_comment_uses_entry_owner_inbox(self):
        from interactions.models import Comment, Like

        comment = Comment.objects.create(
            id=f"{self.local_author.fqid.rstrip('/')}/commented/cmt-remote-entry",
            author_data={"type": "author", "id": str(self.local_author.fqid)},
            local_author=self.local_author,
            comment="c",
            contentType="text/plain",
            entry_fqid=self.remote_entry_fqid,
        )
        like = Like.objects.create(
            id="http://testserver/api/authors/x/liked/l2",
            author_data={"type": "author", "id": str(self.local_author.fqid)},
            local_author=self.local_author,
            object_fqid=comment.id,
        )
        with patch("nodes.outbound.post_to_inbox") as mocked:
            fan_out_like(like)
        mocked.assert_called_once()
        _, fqid_arg, _payload = mocked.call_args[0]
        self.assertEqual(fqid_arg, self.remote_author.fqid)

    def test_fan_out_like_fans_out_to_remote_followers_for_local_entry(self):
        from interactions.models import Like

        FollowRequest.objects.create(
            actor=self.remote_author,
            object=self.local_author,
            status=FollowRequest.STATUS_APPROVED,
        )
        entry = Entry.objects.create(
            author=self.local_author,
            title="liked",
            content="z",
            content_type="text/plain",
            visibility="PUBLIC",
        )
        local_entry_fqid = f"{self.local_author.fqid.rstrip('/')}/entries/{entry.id}"
        like = Like.objects.create(
            id="http://testserver/api/authors/x/liked/l-local",
            author_data={"type": "author", "id": str(self.local_author.fqid)},
            local_author=self.local_author,
            object_fqid=local_entry_fqid,
        )
        with patch("nodes.outbound.post_to_inbox") as mocked:
            fan_out_like(like)
        mocked.assert_called_once()
        _, fqid_arg, payload = mocked.call_args[0]
        self.assertEqual(fqid_arg, self.remote_author.fqid)
        self.assertEqual(payload["type"], "like")
        self.assertEqual(payload["object"], local_entry_fqid)

    def test_fan_out_unlike_remote_entry_owner(self):
        from interactions.models import Like

        like = Like.objects.create(
            id="http://testserver/api/authors/x/liked/unl1",
            author_data={"type": "author", "id": str(self.local_author.fqid)},
            local_author=self.local_author,
            object_fqid=self.remote_entry_fqid,
        )
        with patch("nodes.outbound.post_to_inbox") as mocked:
            fan_out_unlike(like)
        mocked.assert_called_once()
        _, fqid_arg, payload = mocked.call_args[0]
        self.assertEqual(fqid_arg, self.remote_author.fqid)
        self.assertEqual(payload["type"], "unlike")
        self.assertEqual(payload["id"], like.id)

    def test_fan_out_unlike_fans_out_to_remote_followers_for_local_entry(self):
        from interactions.models import Like

        FollowRequest.objects.create(
            actor=self.remote_author,
            object=self.local_author,
            status=FollowRequest.STATUS_APPROVED,
        )
        entry = Entry.objects.create(
            author=self.local_author,
            title="unlike fan",
            content="z",
            content_type="text/plain",
            visibility="PUBLIC",
        )
        local_entry_fqid = f"{self.local_author.fqid.rstrip('/')}/entries/{entry.id}"
        like = Like.objects.create(
            id="http://testserver/api/authors/x/liked/unl2",
            author_data={"type": "author", "id": str(self.local_author.fqid)},
            local_author=self.local_author,
            object_fqid=local_entry_fqid,
        )
        with patch("nodes.outbound.post_to_inbox") as mocked:
            fan_out_unlike(like)
        mocked.assert_called_once()
        _, fqid_arg, payload = mocked.call_args[0]
        self.assertEqual(fqid_arg, self.remote_author.fqid)
        self.assertEqual(payload["type"], "unlike")
