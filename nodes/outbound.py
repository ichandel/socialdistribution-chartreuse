import base64
import logging
import os

from follows.models import FollowRequest

from .http import post_to_inbox
from .models import RemoteNode

logger = logging.getLogger(__name__)


def _build_author_data(author):
    if author.user_id:
        # Local author: build canonical URLs from deployment base URL when set.
        base_url = os.getenv("BASE_URL") or os.getenv("NODE_BASE_URL") or author.host
        base_url = base_url.rstrip("/")
        author_id = f"{base_url}/api/authors/{author.id}"
        author_host = f"{base_url}/api/"
        author_web = f"{base_url}/authors/{author.id}"
    else:
        author_id = author.fqid
        author_host = author.host
        author_web = author.page
    return {
        "type": "author",
        "id": author_id,
        "host": author_host,
        "displayName": author.display_name,
        "github": author.github or "",
        "profileImage": "",
        "web": author_web,
    }


def _build_entry_payload(entry, override_visibility=None):
    author = entry.author
    author_data = _build_author_data(author)
    entry_fqid = f"{author_data['id'].rstrip('/')}/entries/{entry.id}"
    content = entry.content
    content_type = entry.content_type

    # US-37: embed base64 image data so remote nodes can render images
    if entry.image_data and entry.content_type in ("image/png", "image/jpeg"):
        content = base64.b64encode(entry.image_data).decode("ascii")
        content_type = f"{entry.content_type};base64"

    return {
        "type": "entry",
        "id": entry_fqid,
        "title": entry.title,
        "description": entry.title,
        "contentType": content_type,
        "content": content,
        "visibility": override_visibility or entry.visibility,
        "published": entry.published_at.isoformat(),
        "author": author_data,
    }


def _remote_recipients(entry):
    """Determine which remote followers/friends should receive this entry."""
    author = entry.author
    remote_qs = FollowRequest.objects.filter(
        object=author,
        status=FollowRequest.STATUS_APPROVED,
        actor__user__isnull=True,
    ).select_related("actor")

    if entry.visibility in ("PUBLIC", "UNLISTED"):
        return [fr.actor for fr in remote_qs]

    if entry.visibility == "FRIENDS":
        following_ids = set(
            FollowRequest.objects.filter(
                actor=author, status=FollowRequest.STATUS_APPROVED
            ).values_list("object_id", flat=True)
        )
        return [fr.actor for fr in remote_qs if fr.actor_id in following_ids]

    return []


def _node_for_author(author):
    # Remote author payloads often use host root (http://host/) while admin
    # stores API roots (http://host/api/). Accept either form.
    host_root = author.host.rstrip("/") + "/"
    candidates = [host_root]
    if not host_root.endswith("/api/"):
        candidates.append(host_root + "api/")
    return (
        RemoteNode.objects.filter(api_base_url__in=candidates, is_active=True)
        .order_by("id")
        .first()
    )


def fan_out_entry(entry):
    """Push an entry to the inboxes of all eligible remote followers."""
    recipients = _remote_recipients(entry)
    if not recipients:
        return
    payload = _build_entry_payload(entry)
    for recipient in recipients:
        node = _node_for_author(recipient)
        if node:
            post_to_inbox(node, recipient.fqid, payload)


def fan_out_delete(entry):
    """Notify remote followers that an entry has been deleted."""
    recipients = _remote_recipients(entry)
    if not recipients:
        return
    payload = _build_entry_payload(entry, override_visibility="DELETED")
    for recipient in recipients:
        node = _node_for_author(recipient)
        if node:
            post_to_inbox(node, recipient.fqid, payload)


def fan_out_unfollow(actor, remote_object):
    """Notify a remote author's node that a local author has unfollowed them.

    Sends an 'unfollow' type payload to the remote author's inbox so their node
    can remove or mark the corresponding FollowRequest row.
    actor        -- the local Author who is unfollowing
    remote_object -- the remote Author proxy being unfollowed
    """
    node = _node_for_author(remote_object)
    if not node:
        logger.warning(
            "fan_out_unfollow: no active RemoteNode found for host %s",
            remote_object.host,
        )
        return
    payload = {
        "type": "unfollow",
        "summary": f"{actor.display_name} unfollowed {remote_object.display_name}",
        "actor": _build_author_data(actor),
        "object": _build_author_data(remote_object),
    }
    post_to_inbox(node, remote_object.fqid, payload)
