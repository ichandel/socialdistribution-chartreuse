import base64
import logging
import os
import re

from follows.models import FollowRequest

from authors.models import Author
from entries.models import Entry
from interactions.serialization import canonical_author_dict

from .http import post_to_inbox
from .models import RemoteNode

logger = logging.getLogger(__name__)

# Accept any author serial (UUID, numeric, slug) for cross-team compatibility.
_AUTHOR_IN_PATH = re.compile(r"/api/authors/([^/?#]+)")
_ENTRY_SUFFIX = re.compile(r"/entries/([^/]+)\s*$")


def _entry_from_fqid(efqid):
    """Resolve an Entry from its FQID (stored remote fqid or local canonical /entries/<id> URL)."""
    if not efqid:
        return None
    normalized = str(efqid).rstrip("/")
    entry = Entry.objects.filter(fqid=normalized).first()
    if entry is not None:
        return entry
    m = _ENTRY_SUFFIX.search(normalized)
    if not m:
        return None
    entry_tail = m.group(1)
    author_fqid = _extract_author_fqid(normalized)
    if not author_fqid:
        return None
    author = _author_for_fqid(author_fqid)
    if not author:
        return None
    m_auth = _AUTHOR_IN_PATH.search(normalized)
    author_serial_in_url = m_auth.group(1) if m_auth else None
    try:
        entry_id = int(entry_tail)
    except (ValueError, TypeError):
        entry_id = None
    if entry_id is not None:
        local_entry = Entry.objects.filter(id=entry_id, author=author).first()
        if local_entry is not None:
            return local_entry
    if author_serial_in_url:
        author_suffix = f"/authors/{author_serial_in_url}"
        entry_suffix = f"/entries/{entry_tail}"
        return (
            Entry.objects.filter(
                author__fqid__endswith=author_suffix,
                fqid__endswith=entry_suffix,
            )
            .select_related("author")
            .first()
        )
    return None


def _extract_author_fqid(fqid):
    """Return author FQID (no trailing slash) parsed from an entry/comment/like object URL, or None."""
    if not fqid:
        return None
    text = str(fqid).strip()
    m = _AUTHOR_IN_PATH.search(text)
    if not m:
        return None
    return text[: m.end()].rstrip("/")


def _author_for_fqid(author_fqid):
    if not author_fqid:
        return None
    normalized = author_fqid.rstrip("/")
    return Author.objects.filter(fqid=normalized).first() or Author.objects.filter(
        fqid=normalized + "/"
    ).first()


def _build_author_data(author):
    from authors.models import _derive_web_from_id

    if author.user_id:
        base_url = os.getenv("BASE_URL") or os.getenv("NODE_BASE_URL") or author.host
        base_url = base_url.rstrip("/")
        author_id = f"{base_url}/api/authors/{author.id}"
        author_host = f"{base_url}/api/"
        author_web = f"{base_url}/authors/{author.id}"
        profile_image = (
            f"{base_url}/authors/{author.id}/image/" if author.has_profile_image else ""
        )
    else:
        author_id = author.fqid
        author_host = author.host
        author_web = author.page or _derive_web_from_id(author.fqid)
        profile_image = ""
    # Reference §2 author key order.
    return {
        "type": "author",
        "id": author_id,
        "host": author_host,
        "displayName": author.display_name,
        "github": author.github or "",
        "profileImage": profile_image,
        "web": author_web,
    }


def _build_entry_payload(entry, override_visibility=None):
    from interactions.models import Comment, Like

    author = entry.author
    author_data = _build_author_data(author)
    entry_fqid = str(entry.fqid).rstrip("/") if entry.fqid else f"{author_data['id'].rstrip('/')}/entries/{entry.id}"
    # Assignment / reference: `web` is the human-facing HTML page for the entry.
    entry_web = entry_fqid.replace("/api/", "/", 1)
    content = entry.content
    content_type = entry.content_type
    comments_size = 5
    likes_size = 50
    comments_qs = Comment.objects.filter(entry_fqid=entry_fqid).order_by("-published")
    likes_qs = Like.objects.filter(object_fqid=entry_fqid).order_by("-published")

    # US-37: embed base64 image data so remote nodes can render images
    if entry.image_data and entry.content_type in ("image/png", "image/jpeg"):
        content = base64.b64encode(entry.image_data).decode("ascii")
        content_type = f"{entry.content_type};base64"

    # Reference §4.1 key order (matches entries.api_views._entry_payload).
    return {
        "type": "entry",
        "title": entry.title,
        "id": entry_fqid,
        "web": entry_web,
        "description": entry.title,
        "contentType": content_type,
        "content": content,
        "author": author_data,
        "comments": {
            "type": "comments",
            "web": entry_web,
            "id": f"{entry_fqid}/comments",
            "page_number": 1,
            "size": comments_size,
            "count": comments_qs.count(),
            "src": [_comment_payload(c) for c in comments_qs[:comments_size]],
        },
        "likes": {
            "type": "likes",
            "web": entry_web,
            "id": f"{entry_fqid}/likes",
            "page_number": 1,
            "size": likes_size,
            "count": likes_qs.count(),
            "src": [_like_payload(l, entry_fqid) for l in likes_qs[:likes_size]],
        },
        "published": entry.published_at.isoformat(),
        "visibility": override_visibility or entry.visibility,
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


def fan_out_entry_update(entry):
    """Push an updated entry to ALL remote followers regardless of visibility.

    Unlike ``fan_out_entry``, which filters recipients by the new visibility
    (and silently drops the push when a PUBLIC→FRIENDS change produces no
    mutual-friend recipients), this function always notifies every approved
    remote follower.  The receiving node stores the new ``visibility`` value
    from the payload, so users who are no longer eligible see the updated
    restriction automatically.  Nodes that are now eligible friends receive
    the full content.
    """
    author = entry.author
    remote_qs = FollowRequest.objects.filter(
        object=author,
        status=FollowRequest.STATUS_APPROVED,
        actor__user__isnull=True,
    ).select_related("actor")

    recipients = [fr.actor for fr in remote_qs]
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


def _author_json_with_type(author_data):
    """Ensure author snapshot includes type per assignment examples."""
    if not isinstance(author_data, dict):
        return author_data
    out = dict(author_data)
    out.setdefault("type", "author")
    return out


def _comment_payload(comment_obj):
    from interactions.models import Like

    entry_fqid = str(comment_obj.entry_fqid).rstrip("/")
    entry_web = entry_fqid.replace("/api/", "/", 1)
    cid = str(comment_obj.id).rstrip("/")
    clikes = Like.objects.filter(object_fqid=cid).order_by("-published")
    clikes_size = 50
    likes_id = f"{cid}/likes"
    likes_web = f"{cid.replace('/api/', '/', 1)}/likes"
    author_out = canonical_author_dict(_author_json_with_type(comment_obj.author_data))
    # Reference §4.1 nested comment: type, author, comment, contentType, published, id, entry, web, likes
    return {
        "type": "comment",
        "author": author_out,
        "comment": comment_obj.comment,
        "contentType": comment_obj.contentType,
        "published": comment_obj.published.isoformat(),
        "id": comment_obj.id,
        "entry": entry_fqid,
        "web": entry_web,
        "likes": {
            "type": "likes",
            "id": likes_id,
            "web": likes_web,
            "page_number": 1,
            "size": clikes_size,
            "count": clikes.count(),
            "src": [_like_payload(l, cid) for l in clikes[:clikes_size]],
        },
    }


def fan_out_comment(comment_obj):
    """POST a comment to the entry author's inbox, or fan out to remote followers if author is local."""
    author_fqid = _extract_author_fqid(comment_obj.entry_fqid)
    if not author_fqid:
        logger.warning(
            "fan_out_comment: could not parse author FQID from entry %r",
            comment_obj.entry_fqid,
        )
        return
    author = _author_for_fqid(author_fqid)
    if not author:
        logger.warning(
            "fan_out_comment: no Author for FQID %r",
            author_fqid,
        )
        return

    payload = _comment_payload(comment_obj)

    if author.user_id:
        entry = _entry_from_fqid(comment_obj.entry_fqid)
        if not entry:
            logger.warning(
                "fan_out_comment: could not resolve entry for local fan-out entry_fqid=%r",
                comment_obj.entry_fqid,
            )
            return
        recipients = _remote_recipients(entry)
        for recipient in recipients:
            node = _node_for_author(recipient)
            if node:
                post_to_inbox(node, recipient.fqid, payload)
        return

    node = _node_for_author(author)
    if not node:
        logger.warning(
            "fan_out_comment: no active RemoteNode for host %s",
            author.host,
        )
        return
    post_to_inbox(node, author.fqid, payload)


def _like_payload(like_obj, object_fqid):
    # Reference §6.1: type, author, published, id, object
    return {
        "type": "like",
        "author": canonical_author_dict(_author_json_with_type(like_obj.author_data)),
        "published": like_obj.published.isoformat(),
        "id": like_obj.id,
        "object": object_fqid,
    }


def _unlike_payload(like_obj, object_fqid):
    return {
        "type": "unlike",
        "author": canonical_author_dict(_author_json_with_type(like_obj.author_data)),
        "published": like_obj.published.isoformat(),
        "id": like_obj.id,
        "object": object_fqid,
    }


def _fan_out_like_or_unlike(like_obj, is_unlike):
    """Shared routing for like/unlike fan-out (entry or comment object)."""
    from interactions.models import Comment

    object_fqid = str(like_obj.object_fqid or "").strip().rstrip("/")
    entry_fqid_for_owner = object_fqid

    if "/commented/" in object_fqid:
        comment = Comment.objects.filter(id=object_fqid).first()
        if comment:
            entry_fqid_for_owner = str(comment.entry_fqid).rstrip("/")

    author_fqid = _extract_author_fqid(entry_fqid_for_owner)
    if not author_fqid:
        op = "fan_out_unlike" if is_unlike else "fan_out_like"
        logger.warning(
            "%s: could not parse author FQID from object %r",
            op,
            like_obj.object_fqid,
        )
        return

    author = _author_for_fqid(author_fqid)
    if not author:
        op = "fan_out_unlike" if is_unlike else "fan_out_like"
        logger.warning("%s: no Author for FQID %r", op, author_fqid)
        return

    payload = (
        _unlike_payload(like_obj, object_fqid)
        if is_unlike
        else _like_payload(like_obj, object_fqid)
    )

    if author.user_id:
        entry = _entry_from_fqid(entry_fqid_for_owner)
        if not entry:
            op = "fan_out_unlike" if is_unlike else "fan_out_like"
            logger.warning(
                "%s: could not resolve entry for local fan-out entry_fqid=%r",
                op,
                entry_fqid_for_owner,
            )
            return
        recipients = _remote_recipients(entry)
        for recipient in recipients:
            node = _node_for_author(recipient)
            if node:
                post_to_inbox(node, recipient.fqid, payload)
        return

    node = _node_for_author(author)
    if not node:
        op = "fan_out_unlike" if is_unlike else "fan_out_like"
        logger.warning(
            "%s: no active RemoteNode for host %s",
            op,
            author.host,
        )
        return
    post_to_inbox(node, author.fqid, payload)


def fan_out_like(like_obj):
    """POST a like to the remote entry owner's inbox (entry likes and comment likes)."""
    _fan_out_like_or_unlike(like_obj, is_unlike=False)


def fan_out_unlike(like_obj):
    """POST an unlike to the remote entry owner's inbox so followers can remove the like row."""
    _fan_out_like_or_unlike(like_obj, is_unlike=True)
