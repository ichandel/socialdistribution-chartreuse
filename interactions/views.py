import json
import re
import uuid
from base64 import b64decode
from binascii import Error as BinasciiError

from django.db.models import Q
from django.http import HttpResponseNotAllowed, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt

from authors.models import Author, get_or_create_remote_author
from entries.models import Entry
from follows.models import FollowRequest, are_friends
from nodes.services import authenticate_remote_node

from .models import Comment, Like
from .serialization import canonical_author_dict


def _normalize_posts_url(url):
    """Rewrite a FQID that uses /posts/ to use /entries/ instead.

    Some nodes (non-spec-compliant) use the path segment ``posts`` where the
    spec calls for ``entries``.  Converting at the boundary keeps everything
    stored and resolved under a single canonical form.

    Examples:
      http://node/api/authors/x/posts/y  →  http://node/api/authors/x/entries/y
      http://node/api/authors/x/posts/y/comments  →  unchanged (only rewrites
        the post segment itself, not sub-resources that happen to follow)

    Only rewrites when the URL actually matches the pattern; returns the
    original value untouched for anything else.
    """
    if not url:
        return url
    return re.sub(
        r"(/api/authors/[^/]+)/posts/([^/?#]+)",
        r"\1/entries/\2",
        str(url),
    )


def _soft_delete_entries_matching_remote_fqid(entry_id_raw):
    """Apply soft-delete to inbox-stored copies when the origin sends visibility=DELETED.

    The spec requires re-sending deletes to prior recipients; matching must tolerate
    minor FQID differences (trailing slash, http vs https) between the original push
    and the delete notification.
    """
    primary = str(entry_id_raw).strip().rstrip("/")
    candidates = {primary, primary + "/"}

    def _flip_scheme(url):
        if url.startswith("https://"):
            return "http://" + url[8:]
        if url.startswith("http://"):
            return "https://" + url[7:]
        return None

    alt = _flip_scheme(primary)
    if alt:
        candidates.add(alt.rstrip("/"))
        candidates.add(alt.rstrip("/") + "/")

    updated = 0
    for fq in candidates:
        updated += Entry.objects.filter(fqid=fq).update(is_deleted=True)
    if updated:
        return updated

    m = re.search(r"/api/authors/([^/]+)/entries/([^/]+)/?$", primary)
    if m:
        author_s, entry_tail = m.group(1), m.group(2)
        suffix = f"/authors/{author_s}/entries/{entry_tail}"
        updated = Entry.objects.filter(
            Q(fqid__endswith=suffix) | Q(fqid__endswith=suffix + "/")
        ).update(is_deleted=True)
    return updated


def _resolve_entry(author_serial, entry_serial):
    """Return the Entry for (author_serial, entry_serial), or None if missing.

    Prefer local integer id + author match; also resolve remote/inbox entries by FQID suffix.
    """
    try:
        entry_id = int(entry_serial)
    except (ValueError, TypeError):
        entry_id = None

    if entry_id is not None:
        local_entry = Entry.objects.filter(id=entry_id, author_id=author_serial).first()
        if local_entry is not None:
            return local_entry

    author_suffix = f"/authors/{author_serial}"
    entry_suffix = f"/entries/{entry_serial}"
    posts_suffix = f"/posts/{entry_serial}"
    return (
        Entry.objects.filter(
            author__fqid__endswith=author_suffix,
        )
        .filter(
            Q(fqid__endswith=entry_suffix) | Q(fqid__endswith=posts_suffix)
        )
        .select_related("author")
        .first()
    )


def _can_view_entry(entry, requester_author):
    """Mirror of entries.api_views._can_view_entry for use inside interactions."""
    if entry.is_deleted:
        return False
    if entry.visibility in {"PUBLIC", "UNLISTED"}:
        return True
    if requester_author and entry.author_id == requester_author.id:
        return True
    if entry.visibility == "FRIENDS":
        return bool(requester_author and are_friends(requester_author, entry.author))
    return False


def _requester_author(request):
    if not request.user.is_authenticated:
        return None
    return Author.objects.filter(user=request.user).first()


def _parse_pagination(request):
    try:
        page_number = int(request.GET.get("page", 1))
    except (TypeError, ValueError):
        page_number = 1
    try:
        size = int(request.GET.get("size", 5))
    except (TypeError, ValueError):
        size = 5
    page_number = max(page_number, 1)
    size = max(size, 1)
    return page_number, size


def _slice_page(queryset, page_number, size):
    start = (page_number - 1) * size
    end = start + size
    return queryset[start:end]


def _api_base(request):
    return request.build_absolute_uri("/").rstrip("/") + "/api/"


def _web_base(request):
    return request.build_absolute_uri("/").rstrip("/")


def _entry_fqid_for_path(request, author_serial, entry_serial):
    entry_obj = _resolve_entry(author_serial, entry_serial)
    if entry_obj and entry_obj.fqid:
        return str(entry_obj.fqid).rstrip("/")
    return f"{_api_base(request)}authors/{author_serial}/entries/{entry_serial}"


def _comment_fqid_for_path(request, author_serial, entry_serial, comment_serial):
    suffix = f"/commented/{comment_serial}"
    # First: look up the comment directly by its UUID serial.
    # This is necessary when the comment's author (author_serial) differs from the
    # entry's author (e.g. a Node B comment on a Node A post). In that case the
    # entry-based lookup below would resolve the wrong entry_fqid and miss the comment.
    comment_obj = Comment.objects.filter(id__endswith=suffix).order_by("-published").first()
    if comment_obj:
        return str(comment_obj.id).rstrip("/")
    # Second: try entry-based lookup (for cases where the comment isn't yet persisted
    # locally but the entry is resolvable, e.g. a fresh local comment mid-request).
    entry_fqid = _entry_fqid_for_path(request, author_serial, entry_serial).rstrip("/")
    comment_obj = (
        Comment.objects.filter(entry_fqid=entry_fqid, id__endswith=suffix)
        .order_by("-published")
        .first()
    )
    if comment_obj:
        return str(comment_obj.id).rstrip("/")
    return f"{_api_base(request)}authors/{author_serial}/commented/{comment_serial}".rstrip("/")


def _entry_web_for_path(request, author_serial, entry_serial):
    return f"{_web_base(request)}/authors/{author_serial}/entries/{entry_serial}"


def _author_payload(request, author):
    from authors.models import _derive_web_from_id

    profile_image = ""
    if author.has_profile_image:
        profile_image = request.build_absolute_uri(
            reverse("author-profile-image", args=[author.id])
        )
    if author.user_id:
        author_id = author.fqid
        author_host = _api_base(request)
        author_web = f"{_web_base(request)}/authors/{author.id}"
    else:
        author_id = author.fqid
        author_host = author.host
        author_web = author.page or _derive_web_from_id(author.fqid)
    # Reference §2 author object key order.
    return {
        "type": "author",
        "id": author_id,
        "host": author_host,
        "displayName": author.display_name,
        "github": author.github or "",
        "profileImage": profile_image,
        "web": author_web,
    }


def _ensure_author_type(author_data):
    """Assignment examples include type: author on nested author objects."""
    if not isinstance(author_data, dict):
        return author_data
    out = dict(author_data)
    out.setdefault("type", "author")
    return out


def _parse_json_body(request):
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return None


def _basic_auth_user(request):
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Basic "):
        return None
    token = auth_header.split(" ", 1)[1].strip()
    try:
        decoded = b64decode(token).decode("utf-8")
    except (BinasciiError, UnicodeDecodeError):
        return None
    if ":" not in decoded:
        return None
    username, password = decoded.split(":", 1)
    username = username.strip()
    password = password.strip()
    if not username or not password:
        return None
    # US-59: credentials must match an active RemoteNode (username + password).
    return authenticate_remote_node(username, password)


def _serialize_comment(comment_obj):
    """Reference §4.1 (nested comment) and §5.2: field order and nested likes collection."""
    from .models import Like

    entry_fqid = comment_obj.entry_fqid.rstrip("/")
    web = entry_fqid.replace("/api/", "/", 1)
    cid = str(comment_obj.id).rstrip("/")
    clikes = Like.objects.filter(object_fqid=cid).order_by("-published")
    clikes_size = 50
    likes_id = f"{cid}/likes"
    likes_web = f"{cid.replace('/api/', '/', 1)}/likes"
    # §4.1/§5.2/§6.3 nested comment likes: type, id, web, page_number, size, count, src
    likes_collection = {
        "type": "likes",
        "id": likes_id,
        "web": likes_web,
        "page_number": 1,
        "size": clikes_size,
        "count": clikes.count(),
        "src": [_serialize_like(l) for l in clikes[:clikes_size]],
    }
    # §4.1 nested: type, author, comment, contentType, published, id, entry, web, likes
    return {
        "type": "comment",
        "author": canonical_author_dict(_ensure_author_type(comment_obj.author_data)),
        "comment": comment_obj.comment,
        "contentType": comment_obj.contentType,
        "published": comment_obj.published.isoformat(),
        "id": comment_obj.id,
        "entry": entry_fqid,
        "web": web,
        "likes": likes_collection,
    }


def _serialize_like(like_obj):
    """Reference §6.1: type, author, published, id, object."""
    return {
        "type": "like",
        "author": canonical_author_dict(_ensure_author_type(like_obj.author_data)),
        "published": like_obj.published.isoformat(),
        "id": like_obj.id,
        "object": like_obj.object_fqid.rstrip("/"),
    }


@csrf_exempt
def entry_comments(request, author_serial, entry_serial):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    # US-50/51: check that the requester is allowed to see this entry at all.
    entry_obj = _resolve_entry(author_serial, entry_serial)
    if entry_obj is None:
        return JsonResponse({"detail": "Entry not found."}, status=404)

    viewer = _requester_author(request)
    if not _can_view_entry(entry_obj, viewer):
        return JsonResponse({"detail": "Not allowed to view this entry."}, status=403)

    page_number, size = _parse_pagination(request)
    entry_fqid = _entry_fqid_for_path(request, author_serial, entry_serial)
    queryset = Comment.objects.filter(entry_fqid=entry_fqid).order_by("-published")

    # US-51: for friends-only entries, only show comments from the entry author
    # and their friends; comments from everyone else are hidden.
    if entry_obj.visibility == "FRIENDS":
        follower_ids = set(
            FollowRequest.objects.filter(
                object=entry_obj.author, status=FollowRequest.STATUS_APPROVED
            ).values_list("actor_id", flat=True)
        )
        following_ids = set(
            FollowRequest.objects.filter(
                actor=entry_obj.author, status=FollowRequest.STATUS_APPROVED
            ).values_list("object_id", flat=True)
        )
        allowed_ids = {entry_obj.author_id} | (follower_ids & following_ids)
        queryset = queryset.filter(local_author_id__in=allowed_ids)

    count = queryset.count()
    page = _slice_page(queryset, page_number, size)
    # Reference §5.2: type, web, id, page_number, size, count, src
    response = {
        "type": "comments",
        "web": _entry_web_for_path(request, author_serial, entry_serial),
        "id": f"{entry_fqid}/comments",
        "page_number": page_number,
        "size": size,
        "count": count,
        "src": [_serialize_comment(item) for item in page],
    }
    return JsonResponse(response)


@csrf_exempt
def commented_collection(request, author_serial):
    if request.method == "POST":
        if not request.user.is_authenticated:
            return JsonResponse({"detail": "Authentication required."}, status=401)
        local_author = get_object_or_404(Author, user=request.user, id=author_serial)
        payload = _parse_json_body(request)
        if payload is None:
            return JsonResponse({"detail": "Request body must be valid JSON."}, status=400)

        comment_text = (payload.get("comment") or "").strip()
        if not comment_text:
            return JsonResponse({"detail": "Field 'comment' is required."}, status=400)

        entry_fqid = (payload.get("entry") or payload.get("entry_fqid") or "").strip()
        if not entry_fqid:
            return JsonResponse(
                {"detail": "Field 'entry' (entry FQID) is required."},
                status=400,
            )
        entry_fqid = entry_fqid.rstrip("/")

        # Prevent "ghost comments" on FRIENDS-only entries by enforcing the same
        # visibility rules used when listing comments.
        entry_obj = Entry.objects.filter(fqid=entry_fqid).select_related("author").first()
        if entry_obj is None:
            entry_obj = Entry.objects.filter(fqid=entry_fqid + "/").select_related("author").first()
        if entry_obj is None:
            m = re.search(r"/api/authors/([^/]+)/entries/([^/]+)/?$", entry_fqid)
            if m:
                entry_obj = _resolve_entry(m.group(1), m.group(2))
        if entry_obj is None:
            return JsonResponse({"detail": "Entry not found."}, status=404)
        if not _can_view_entry(entry_obj, local_author):
            return JsonResponse({"detail": "Not allowed to comment on this entry."}, status=403)

        content_type = (payload.get("contentType") or "text/plain").strip() or "text/plain"
        comment_serial = str(uuid.uuid4())
        comment_fqid = f"{_api_base(request)}authors/{author_serial}/commented/{comment_serial}"
        created = Comment.objects.create(
            id=comment_fqid,
            author_data=_author_payload(request, local_author),
            local_author=local_author,
            comment=comment_text,
            contentType=content_type,
            entry_fqid=entry_fqid,
        )
        from nodes.outbound import fan_out_comment

        fan_out_comment(created)
        return JsonResponse(_serialize_comment(created), status=201)

    if request.method == "GET":
        page_number, size = _parse_pagination(request)
        queryset = Comment.objects.filter(local_author__id=author_serial).order_by(
            "-published"
        )
        count = queryset.count()
        page = _slice_page(queryset, page_number, size)
        response = {
            "type": "comments",
            "web": f"{_web_base(request)}/authors/{author_serial}",
            "id": f"{_api_base(request)}authors/{author_serial}/commented",
            "page_number": page_number,
            "size": size,
            "count": count,
            "src": [_serialize_comment(item) for item in page],
        }
        return JsonResponse(response)

    return HttpResponseNotAllowed(["GET", "POST"])


def commented_detail(request, author_serial, comment_serial):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    suffix = f"/api/authors/{author_serial}/commented/{comment_serial}"
    comment_obj = get_object_or_404(
        Comment,
        local_author__id=author_serial,
        id__endswith=suffix,
    )
    return JsonResponse(_serialize_comment(comment_obj))


@csrf_exempt
def comment_likes(request, author_serial, entry_serial, comment_serial):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    try:
        page_number = int(request.GET.get("page", 1))
    except (TypeError, ValueError):
        page_number = 1
    try:
        size = int(request.GET.get("size", 50))
    except (TypeError, ValueError):
        size = 50
    page_number = max(page_number, 1)
    size = max(size, 1)

    comment_fqid = _comment_fqid_for_path(
        request, author_serial, entry_serial, comment_serial
    )
    queryset = Like.objects.filter(object_fqid=comment_fqid).order_by("-published")
    count = queryset.count()
    page = _slice_page(queryset, page_number, size)
    # Reference §6.3 (comment likes): type, id, web, page_number, size, count, src
    likes_api_id = (
        f"{_api_base(request)}authors/{author_serial}/entries/"
        f"{entry_serial}/comments/{comment_serial}/likes"
    )
    likes_web = f"{_web_base(request)}/authors/{author_serial}/entries/{entry_serial}/comments/{comment_serial}/likes"
    response = {
        "type": "likes",
        "id": likes_api_id,
        "web": likes_web,
        "page_number": page_number,
        "size": size,
        "count": count,
        "src": [_serialize_like(item) for item in page],
    }
    return JsonResponse(response)


@csrf_exempt
def entry_likes(request, author_serial, entry_serial):
    entry_object_fqid = _entry_fqid_for_path(request, author_serial, entry_serial).rstrip("/")
    if request.method == "GET":
        # US-50: only viewers who are allowed to see the entry can see its likes.
        entry_obj = _resolve_entry(author_serial, entry_serial)
        if entry_obj is None:
            return JsonResponse({"detail": "Entry not found."}, status=404)

        viewer = _requester_author(request)
        if not _can_view_entry(entry_obj, viewer):
            return JsonResponse({"detail": "Not allowed to view this entry."}, status=403)

        page_number, size = _parse_pagination(request)
        queryset = Like.objects.filter(object_fqid=entry_object_fqid).order_by("-published")
        count = queryset.count()
        page = _slice_page(queryset, page_number, size)
        # Reference §4.1 entry likes collection: type, web, id, page_number, size, count, src
        entry_web = _entry_web_for_path(request, author_serial, entry_serial)
        response = {
            "type": "likes",
            "web": entry_web,
            "id": f"{entry_object_fqid}/likes",
            "page_number": page_number,
            "size": size,
            "count": count,
            "src": [_serialize_like(item) for item in page],
        }
        return JsonResponse(response)

    if request.method == "POST":
        if not request.user.is_authenticated:
            return JsonResponse({"detail": "Authentication required."}, status=401)
        payload = _parse_json_body(request)
        if payload is None:
            return JsonResponse({"detail": "Request body must be valid JSON."}, status=400)
        target_object_fqid = str(payload.get("object") or entry_object_fqid).strip().rstrip("/")

        try:
            local_author = Author.objects.get(user=request.user)
        except Author.DoesNotExist:
            return JsonResponse({"detail": "Local author profile not found."}, status=404)
        existing = Like.objects.filter(
            local_author=local_author,
            object_fqid=target_object_fqid,
        ).first()
        if existing:
            return JsonResponse(_serialize_like(existing), status=200)

        like_serial = str(uuid.uuid4())
        like_fqid = f"{_api_base(request)}authors/{local_author.id}/liked/{like_serial}"
        created = Like.objects.create(
            id=like_fqid,
            author_data=_author_payload(request, local_author),
            local_author=local_author,
            object_fqid=target_object_fqid,
        )
        from nodes.outbound import fan_out_like

        fan_out_like(created)
        return JsonResponse(_serialize_like(created), status=201)

    if request.method == "DELETE":
        if not request.user.is_authenticated:
            return JsonResponse({"detail": "Authentication required."}, status=401)
        payload = _parse_json_body(request)
        if payload is None:
            return JsonResponse({"detail": "Request body must be valid JSON."}, status=400)
        target_object_fqid = str(payload.get("object") or entry_object_fqid).strip().rstrip("/")

        try:
            local_author = Author.objects.get(user=request.user)
        except Author.DoesNotExist:
            return JsonResponse({"detail": "Local author profile not found."}, status=404)
        existing = Like.objects.filter(
            local_author=local_author,
            object_fqid=target_object_fqid,
        ).first()
        if existing:
            from nodes.outbound import fan_out_unlike

            fan_out_unlike(existing)
            existing.delete()
        return JsonResponse({}, status=204)

    return HttpResponseNotAllowed(["GET", "POST", "DELETE"])


def liked_collection(request, author_serial):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    page_number, size = _parse_pagination(request)
    queryset = Like.objects.filter(local_author__id=author_serial).order_by("-published")
    count = queryset.count()
    page = _slice_page(queryset, page_number, size)
    response = {
        "type": "likes",
        "id": f"{_api_base(request)}authors/{author_serial}/liked",
        "web": f"{_web_base(request)}/authors/{author_serial}",
        "page_number": page_number,
        "size": size,
        "count": count,
        "src": [_serialize_like(item) for item in page],
    }
    return JsonResponse(response)


def liked_detail(request, author_serial, like_serial):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    suffix = f"/api/authors/{author_serial}/liked/{like_serial}"
    like_obj = get_object_or_404(
        Like,
        local_author__id=author_serial,
        id__endswith=suffix,
    )
    return JsonResponse(_serialize_like(like_obj))


def _log_inbound(request, payload, response_status):
    """Write a RequestLog row for an inbound inbox call. Never raises."""
    try:
        from nodes.models import RequestLog
        from nodes.services import authenticate_remote_node

        auth_header = request.headers.get("Authorization", "")
        sender_url = ""
        if auth_header.startswith("Basic "):
            from base64 import b64decode as _b64
            try:
                decoded = _b64(auth_header.split(" ", 1)[1]).decode("utf-8")
                username = decoded.split(":", 1)[0].strip()
                node = authenticate_remote_node(username, "")
                if node is None:
                    # try matching by username only
                    from nodes.models import RemoteNode
                    node = RemoteNode.objects.filter(username=username, is_active=True).first()
                if node:
                    sender_url = node.api_base_url
            except Exception:
                pass

        receiver_url = request.build_absolute_uri()
        RequestLog.objects.create(
            direction=RequestLog.DIRECTION_INBOUND,
            method="POST",
            sender_url=sender_url,
            receiver_url=receiver_url,
            payload=payload if isinstance(payload, (dict, list)) else None,
            status=RequestLog.STATUS_SUCCESS if response_status < 400 else RequestLog.STATUS_FAILURE,
            http_status_code=response_status,
            error_detail="",
        )
    except Exception as exc:
        import logging as _logging
        _logging.getLogger(__name__).warning("Inbound RequestLog write failed: %s", exc)


def _normalize_inbox_payload(payload):
    """Normalize an inbound inbox payload for interop with non-spec nodes.

    Applies ``normalize_remote_author`` to every embedded author dict and
    normalizes common field-name aliases so type handlers receive a canonical
    shape regardless of what the remote node actually sent.

    Also maps top-level ``type: "post"`` to ``"entry"`` (some nodes use
    ``post`` for the same object).
    """
    from authors.models import normalize_remote_author

    if not isinstance(payload, dict):
        return payload

    # Some nodes send type "post" instead of "entry" for inbox pushes.
    top_type = (payload.get("type") or "").strip().lower()
    if top_type == "post":
        payload["type"] = "entry"

    # Normalize nested author dicts (actor, object, author).
    for key in ("author", "actor", "object"):
        val = payload.get(key)
        if isinstance(val, dict):
            ptype = (val.get("type") or "").strip().lower()
            if ptype == "author" or key in ("actor",):
                payload[key] = normalize_remote_author(val)

    # Accept "source" as alias for "actor" (rare deviation).
    if "actor" not in payload and "source" in payload:
        payload["actor"] = payload["source"]

    # Normalize /posts/ → /entries/ in every FQID field so downstream
    # handlers always see the canonical form regardless of sender.
    for key in ("id", "entry", "object"):
        if isinstance(payload.get(key), str):
            payload[key] = _normalize_posts_url(payload[key])

    return payload


def _inbox_handle(request, author_serial, payload):
    """Process a validated inbox payload; returns a JsonResponse."""
    payload = _normalize_inbox_payload(payload)
    payload_type = (payload.get("type") or "").strip().lower()
    if not payload_type:
        return JsonResponse({"detail": "Field 'type' is required."}, status=400)

    if payload_type == "comment":
        author_data = payload.get("author")
        comment_id = payload.get("id")
        comment_text = payload.get("comment") or payload.get("text") or payload.get("content")
        entry_fqid = payload.get("entry") or payload.get("object")
        content_type = payload.get("contentType") or payload.get("content_type") or "text/plain"
        if not isinstance(author_data, dict) or not comment_id or not comment_text or not entry_fqid:
            return JsonResponse({"detail": "Invalid comment payload."}, status=400)

        published = parse_datetime(payload.get("published", "")) or timezone.now()
        remote_author = get_or_create_remote_author(author_data)

        Comment.objects.update_or_create(
            id=str(comment_id),
            defaults={
                "author_data": author_data,
                "local_author": remote_author,
                "comment": str(comment_text),
                "contentType": str(content_type),
                "entry_fqid": str(entry_fqid).rstrip("/"),
                "published": published,
            },
        )
        return JsonResponse({"status": "ok"}, status=200)

    if payload_type == "like":
        author_data = payload.get("author")
        like_id = payload.get("id")
        object_fqid = payload.get("object")
        if not isinstance(author_data, dict) or not like_id or not object_fqid:
            return JsonResponse({"detail": "Invalid like payload."}, status=400)

        author_id_str = (author_data.get("id") or "").strip()
        clean_fqid = str(object_fqid).rstrip("/")
        if author_id_str:
            Like.objects.filter(
                author_data__id=author_id_str,
                object_fqid=clean_fqid,
            ).exclude(id=str(like_id)).delete()

        published = parse_datetime(payload.get("published", "")) or timezone.now()

        Like.objects.update_or_create(
            id=str(like_id),
            defaults={
                "author_data": author_data,
                "local_author": None,
                "object_fqid": clean_fqid,
                "published": published,
            },
        )
        return JsonResponse({"status": "ok"}, status=200)

    if payload_type == "unlike":
        like_id = payload.get("id")
        if not like_id:
            return JsonResponse({"detail": "Invalid unlike payload."}, status=400)
        Like.objects.filter(id=str(like_id)).delete()
        return JsonResponse({"status": "ok"}, status=200)

    if payload_type == "entry":
        author_data = payload.get("author")
        entry_id = payload.get("id")
        if not isinstance(author_data, dict) or not entry_id:
            return JsonResponse({"detail": "Invalid entry payload."}, status=400)

        entry_fqid = str(entry_id).rstrip("/")

        remote_author = get_or_create_remote_author(author_data)
        if not remote_author:
            return JsonResponse({"detail": "Could not resolve author."}, status=400)

        visibility = (payload.get("visibility") or "PUBLIC").upper()

        # A delete notification arrives as visibility=DELETED
        if visibility == "DELETED":
            _soft_delete_entries_matching_remote_fqid(entry_fqid)
            return JsonResponse({"status": "ok"}, status=200)

        content_type = payload.get("contentType", "text/plain")
        content = payload.get("content", "")
        image_data = None
        image_name = ""

        # Decode base64-encoded image entries (image/png;base64 etc.)
        if ";base64" in content_type:
            base_type = content_type.replace(";base64", "")
            try:
                image_data = b64decode(content)
            except (BinasciiError, ValueError):
                return JsonResponse({"detail": "Invalid base64 image."}, status=400)
            content = ""
            content_type = base_type
            ext = "png" if "png" in base_type else "jpg"
            image_name = f"remote_{uuid.uuid4().hex[:8]}.{ext}"

        published = parse_datetime(payload.get("published", "")) or timezone.now()

        if visibility not in ("PUBLIC", "UNLISTED", "FRIENDS"):
            visibility = "PUBLIC"

        Entry.objects.update_or_create(
            fqid=entry_fqid,
            defaults={
                "author": remote_author,
                "title": payload.get("title", "Untitled"),
                "content": content,
                "content_type": content_type,
                "visibility": visibility,
                "published_at": published,
                "image_data": image_data,
                "image_name": image_name,
                "is_deleted": False,
            },
        )
        return JsonResponse({"status": "ok"}, status=200)

    if payload_type == "follow":
        actor_data = payload.get("actor")
        object_data = payload.get("object")
        if not isinstance(actor_data, dict):
            return JsonResponse({"detail": "Invalid follow payload."}, status=400)
        # Some groups send "object" as a plain URL string instead of a dict.
        # We only need the actor to create the follow; the local author is
        # already identified by the inbox URL path.
        if isinstance(object_data, str):
            object_data = {"type": "author", "id": object_data}

        local_author = Author.objects.filter(id=author_serial).first()
        if not local_author:
            return JsonResponse({"detail": "Author not found."}, status=404)

        remote_actor = get_or_create_remote_author(actor_data)
        if not remote_actor:
            return JsonResponse({"detail": "Could not resolve actor."}, status=400)

        FollowRequest.objects.update_or_create(
            actor=remote_actor,
            object=local_author,
            defaults={"status": FollowRequest.STATUS_PENDING},
        )
        return JsonResponse({"status": "ok"}, status=200)

    if payload_type == "unfollow":
        actor_data = payload.get("actor")
        object_data = payload.get("object")
        if not isinstance(actor_data, dict):
            return JsonResponse({"detail": "Invalid unfollow payload."}, status=400)
        if isinstance(object_data, str):
            object_data = {"type": "author", "id": object_data}

        local_author = Author.objects.filter(id=author_serial).first()
        if not local_author:
            return JsonResponse({"detail": "Author not found."}, status=404)

        remote_actor = get_or_create_remote_author(actor_data)
        if not remote_actor:
            return JsonResponse({"detail": "Could not resolve actor."}, status=400)

        FollowRequest.objects.filter(
            actor=remote_actor,
            object=local_author,
        ).delete()
        return JsonResponse({"status": "ok"}, status=200)

    return JsonResponse({"detail": "Invalid type."}, status=400)


@csrf_exempt
def inbox(request, author_serial):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    auth_user = _basic_auth_user(request)
    if not auth_user:
        _log_inbound(request, None, 401)
        return JsonResponse({"detail": "Authentication required."}, status=401)

    payload = _parse_json_body(request)
    if payload is None:
        _log_inbound(request, None, 400)
        return JsonResponse({"detail": "Request body must be valid JSON."}, status=400)

    response = _inbox_handle(request, author_serial, payload)
    _log_inbound(request, payload, response.status_code)
    return response
