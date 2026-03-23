import base64
import logging

from follows.models import FollowRequest

from .http import post_to_inbox
from .models import RemoteNode

logger = logging.getLogger(__name__)


def _build_author_data(author):
    return {
        "type": "author",
        "id": author.fqid,
        "host": author.host,
        "displayName": author.display_name,
        "github": author.github or "",
        "profileImage": "",
        "web": author.page,
    }


def _build_entry_payload(entry, override_visibility=None):
    author = entry.author
    entry_fqid = f"{author.fqid.rstrip('/')}/entries/{entry.id}"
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
        "author": _build_author_data(author),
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
