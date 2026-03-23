import json
import uuid

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from authors.models import Author

from .models import FollowRequest, are_friends


def _make_author(username, password="testpass123"):
    user = get_user_model().objects.create_user(
        username=username,
        password=password,
    )
    author = Author.objects.get(user=user)
    author.display_name = username.capitalize()
    author.host = "http://127.0.0.1:8000/"
    author.save()
    return author


class FollowRequestModelTests(TestCase):
    def test_create_follow_request(self):
        actor = _make_author("alice")
        obj = _make_author("bob")
        fr = FollowRequest.objects.create(
            actor=actor,
            object=obj,
            status=FollowRequest.STATUS_PENDING,
        )
        self.assertEqual(fr.actor, actor)
        self.assertEqual(fr.object, obj)
        self.assertEqual(fr.status, FollowRequest.STATUS_PENDING)
        self.assertIn("PENDING", str(fr))

    def test_unique_actor_object(self):
        actor = _make_author("a1")
        obj = _make_author("b1")
        FollowRequest.objects.create(
            actor=actor,
            object=obj,
            status=FollowRequest.STATUS_PENDING,
        )
        with self.assertRaises(IntegrityError):
            FollowRequest.objects.create(
                actor=actor,
                object=obj,
                status=FollowRequest.STATUS_APPROVED,
            )

    def test_are_friends_true_when_both_approved(self):
        a = _make_author("friend_a")
        b = _make_author("friend_b")
        FollowRequest.objects.create(
            actor=a, object=b, status=FollowRequest.STATUS_APPROVED
        )
        FollowRequest.objects.create(
            actor=b, object=a, status=FollowRequest.STATUS_APPROVED
        )
        self.assertTrue(are_friends(a, b))
        self.assertTrue(are_friends(b, a))

    def test_are_friends_false_when_one_direction_missing(self):
        a = _make_author("one")
        b = _make_author("two")
        FollowRequest.objects.create(
            actor=a, object=b, status=FollowRequest.STATUS_APPROVED
        )
        self.assertFalse(are_friends(a, b))

    def test_are_friends_false_after_unfollow(self):
        a = _make_author("unfollow_a")
        b = _make_author("unfollow_b")
        FollowRequest.objects.create(
            actor=a, object=b, status=FollowRequest.STATUS_APPROVED
        )
        FollowRequest.objects.create(
            actor=b, object=a, status=FollowRequest.STATUS_APPROVED
        )
        self.assertTrue(are_friends(a, b))
        FollowRequest.objects.filter(
            actor=a, object=b, status=FollowRequest.STATUS_APPROVED
        ).delete()
        self.assertFalse(are_friends(a, b))

    def test_are_friends_false_for_none(self):
        a = _make_author("only")
        self.assertFalse(are_friends(a, None))
        self.assertFalse(are_friends(None, a))


class FollowersFollowingApiTests(TestCase):
    def setUp(self):
        self.actor = _make_author("follow_actor", "p")
        self.obj = _make_author("follow_obj", "p")
        FollowRequest.objects.create(
            actor=self.actor,
            object=self.obj,
            status=FollowRequest.STATUS_APPROVED,
        )

    def test_get_followers_returns_200_and_list(self):
        response = self.client.get(
            reverse("api-followers", args=[self.obj.id]) + "?page=1&size=10"
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "authors")
        self.assertEqual(len(data["authors"]), 1)
        self.assertEqual(data["authors"][0]["displayName"], "Follow_actor")

    def test_get_following_returns_200_and_list(self):
        response = self.client.get(
            reverse("api-following", args=[self.actor.id]) + "?page=1&size=10"
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "authors")
        self.assertEqual(len(data["authors"]), 1)
        self.assertEqual(data["authors"][0]["displayName"], "Follow_obj")

    def test_followers_pagination(self):
        other = _make_author("other_follower", "p")
        FollowRequest.objects.create(
            actor=other, object=self.obj, status=FollowRequest.STATUS_APPROVED
        )
        response = self.client.get(
            reverse("api-followers", args=[self.obj.id]) + "?page=1&size=1"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["authors"]), 1)

    def test_followers_404_unknown_author(self):
        response = self.client.get(
            reverse("api-followers", args=[uuid.uuid4()]) + "?page=1&size=10"
        )
        self.assertEqual(response.status_code, 404)

    def test_followers_method_not_allowed(self):
        response = self.client.post(
            reverse("api-followers", args=[self.obj.id]),
            {},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 405)


class FollowActionApiTests(TestCase):
    def setUp(self):
        self.actor = _make_author("post_actor", "p")
        self.obj = _make_author("post_obj", "p")

    def test_post_follow_201_when_new(self):
        self.client.login(username="post_actor", password="p")
        response = self.client.post(
            reverse("api-follow-action", args=[self.obj.id]),
            {},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            FollowRequest.objects.filter(
                actor=self.actor,
                object=self.obj,
                status=FollowRequest.STATUS_PENDING,
            ).exists()
        )

    def test_post_follow_200_when_already_pending(self):
        FollowRequest.objects.create(
            actor=self.actor,
            object=self.obj,
            status=FollowRequest.STATUS_PENDING,
        )
        self.client.login(username="post_actor", password="p")
        response = self.client.post(
            reverse("api-follow-action", args=[self.obj.id]),
            {},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

    def test_post_follow_200_when_already_approved(self):
        FollowRequest.objects.create(
            actor=self.actor,
            object=self.obj,
            status=FollowRequest.STATUS_APPROVED,
        )
        self.client.login(username="post_actor", password="p")
        response = self.client.post(
            reverse("api-follow-action", args=[self.obj.id]),
            {},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

    def test_post_follow_400_self_follow(self):
        self.client.login(username="post_actor", password="p")
        response = self.client.post(
            reverse("api-follow-action", args=[self.actor.id]),
            {},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_post_follow_401_unauthenticated(self):
        response = self.client.post(
            reverse("api-follow-action", args=[self.obj.id]),
            {},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_delete_follow_204_when_following(self):
        FollowRequest.objects.create(
            actor=self.actor,
            object=self.obj,
            status=FollowRequest.STATUS_APPROVED,
        )
        self.client.login(username="post_actor", password="p")
        response = self.client.delete(
            reverse("api-follow-action", args=[self.obj.id])
        )
        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            FollowRequest.objects.filter(
                actor=self.actor,
                object=self.obj,
                status=FollowRequest.STATUS_APPROVED,
            ).exists()
        )

    def test_delete_follow_404_when_not_following(self):
        self.client.login(username="post_actor", password="p")
        response = self.client.delete(
            reverse("api-follow-action", args=[self.obj.id])
        )
        self.assertEqual(response.status_code, 404)

    def test_delete_follow_404_when_only_pending(self):
        FollowRequest.objects.create(
            actor=self.actor,
            object=self.obj,
            status=FollowRequest.STATUS_PENDING,
        )
        self.client.login(username="post_actor", password="p")
        response = self.client.delete(
            reverse("api-follow-action", args=[self.obj.id])
        )
        self.assertEqual(response.status_code, 404)


class FollowRequestsApiTests(TestCase):
    def setUp(self):
        self.me = _make_author("request_owner", "p")
        self.other = _make_author("request_actor", "p")
        self.fr = FollowRequest.objects.create(
            actor=self.other,
            object=self.me,
            status=FollowRequest.STATUS_PENDING,
        )

    def test_get_follow_requests_401_when_not_logged_in(self):
        response = self.client.get(reverse("api-follow-requests-list"))
        self.assertEqual(response.status_code, 401)

    def test_get_follow_requests_200_with_list(self):
        self.client.login(username="request_owner", password="p")
        response = self.client.get(reverse("api-follow-requests-list"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "follow-requests")
        self.assertEqual(len(data["follow_requests"]), 1)
        self.assertEqual(
            data["follow_requests"][0]["actor"]["displayName"],
            "Request_actor",
        )
        self.assertEqual(
            data["follow_requests"][0]["id"],
            f"http://testserver{reverse('api-follow-request-detail', args=[self.fr.id])}",
        )
        self.assertEqual(
            data["follow_requests"][0]["actor"]["id"],
            self.other.fqid,
        )
        self.assertEqual(data["follow_requests"][0]["status"], "PENDING")

    def test_put_follow_request_approve_200(self):
        self.client.login(username="request_owner", password="p")
        response = self.client.put(
            reverse("api-follow-request-detail", args=[self.fr.id]),
            data=json.dumps({"status": "APPROVED"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(
            data["id"],
            f"http://testserver{reverse('api-follow-request-detail', args=[self.fr.id])}",
        )
        self.assertEqual(data["actor"]["id"], self.other.fqid)
        self.assertEqual(data["object"]["id"], self.me.fqid)
        self.fr.refresh_from_db()
        self.assertEqual(self.fr.status, FollowRequest.STATUS_APPROVED)

    def test_put_follow_request_deny_200(self):
        self.client.login(username="request_owner", password="p")
        response = self.client.put(
            reverse("api-follow-request-detail", args=[self.fr.id]),
            data=json.dumps({"status": "DENIED"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.fr.refresh_from_db()
        self.assertEqual(self.fr.status, FollowRequest.STATUS_DENIED)

    def test_put_follow_request_403_when_not_object(self):
        self.client.login(username="request_actor", password="p")
        response = self.client.put(
            reverse("api-follow-request-detail", args=[self.fr.id]),
            data=json.dumps({"status": "APPROVED"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_put_follow_request_400_invalid_status(self):
        self.client.login(username="request_owner", password="p")
        response = self.client.put(
            reverse("api-follow-request-detail", args=[self.fr.id]),
            data=json.dumps({"status": "PENDING"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)


class FollowRequestsPageTests(TestCase):
    def setUp(self):
        self.me = _make_author("page_owner", "p")
        self.other = _make_author("page_actor", "p")
        self.fr = FollowRequest.objects.create(
            actor=self.other,
            object=self.me,
            status=FollowRequest.STATUS_PENDING,
        )

    def test_follow_requests_page_requires_login(self):
        response = self.client.get(reverse("follow-requests-page"))
        self.assertEqual(response.status_code, 302)

    def test_follow_requests_page_200_with_requests(self):
        self.client.login(username="page_owner", password="p")
        response = self.client.get(reverse("follow-requests-page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Follow requests")
        self.assertContains(response, "Page_actor")

    def test_approve_redirects_and_updates(self):
        self.client.login(username="page_owner", password="p")
        response = self.client.post(
            reverse("follow-request-approve", args=[self.fr.id]),
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("follow-requests-page"))
        self.fr.refresh_from_db()
        self.assertEqual(self.fr.status, FollowRequest.STATUS_APPROVED)

    def test_deny_redirects_and_updates(self):
        self.client.login(username="page_owner", password="p")
        response = self.client.post(
            reverse("follow-request-deny", args=[self.fr.id]),
        )
        self.assertEqual(response.status_code, 302)
        self.fr.refresh_from_db()
        self.assertEqual(self.fr.status, FollowRequest.STATUS_DENIED)


class ProfileFollowUnfollowTests(TestCase):
    def setUp(self):
        self.actor = _make_author("profile_actor", "p")
        self.obj = _make_author("profile_obj", "p")

    def test_profile_shows_follow_button_when_can_follow(self):
        self.client.login(username="profile_actor", password="p")
        response = self.client.get(
            reverse("author-profile-page", args=[self.obj.id])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Follow")

    def test_profile_shows_unfollow_when_following(self):
        FollowRequest.objects.create(
            actor=self.actor,
            object=self.obj,
            status=FollowRequest.STATUS_APPROVED,
        )
        self.client.login(username="profile_actor", password="p")
        response = self.client.get(
            reverse("author-profile-page", args=[self.obj.id])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unfollow")

    def test_profile_shows_requested_when_pending(self):
        FollowRequest.objects.create(
            actor=self.actor,
            object=self.obj,
            status=FollowRequest.STATUS_PENDING,
        )
        self.client.login(username="profile_actor", password="p")
        response = self.client.get(
            reverse("author-profile-page", args=[self.obj.id])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Follow request sent")

    def test_post_follow_from_profile_redirects(self):
        self.client.login(username="profile_actor", password="p")
        response = self.client.post(
            reverse("follow-create", args=[self.obj.id]),
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse("author-profile-page", args=[self.obj.id]),
        )
        self.assertTrue(
            FollowRequest.objects.filter(
                actor=self.actor, object=self.obj
            ).exists()
        )

    def test_post_unfollow_from_profile_removes_follow(self):
        FollowRequest.objects.create(
            actor=self.actor,
            object=self.obj,
            status=FollowRequest.STATUS_APPROVED,
        )
        self.client.login(username="profile_actor", password="p")
        response = self.client.post(
            reverse("follow-delete", args=[self.obj.id]),
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            FollowRequest.objects.filter(
                actor=self.actor,
                object=self.obj,
                status=FollowRequest.STATUS_APPROVED,
            ).exists()
        )

class FriendsAndCheckFollowerApiTests(TestCase):
    def setUp(self):
        self.user_a = _make_author("user_a", "p")
        self.user_b = _make_author("user_b", "p")
        self.user_c = _make_author("user_c", "p")
        
        FollowRequest.objects.create(actor=self.user_a, object=self.user_b, status=FollowRequest.STATUS_APPROVED)
        FollowRequest.objects.create(actor=self.user_b, object=self.user_a, status=FollowRequest.STATUS_APPROVED)
        
        FollowRequest.objects.create(actor=self.user_c, object=self.user_a, status=FollowRequest.STATUS_APPROVED)

    def test_get_friends_list_returns_only_mutuals(self):
        response = self.client.get(
            reverse("api-friends", args=[self.user_a.id]) + "?page=1&size=10"
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "authors")
        self.assertEqual(len(data["authors"]), 1)
        self.assertEqual(data["authors"][0]["displayName"], "User_b")

    def test_check_follower_returns_200_when_following(self):
        response = self.client.get(
            reverse("api-check-follower", args=[self.user_a.id, self.user_c.id])
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["displayName"], "User_c")

    def test_check_follower_returns_404_when_not_following(self):
        response = self.client.get(
            reverse("api-check-follower", args=[self.user_c.id, self.user_a.id])
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"], "Not a follower")
