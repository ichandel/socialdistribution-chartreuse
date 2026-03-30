import json

from django.http import HttpResponseNotAllowed, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from authors.models import Author
from follows.models import are_friends

from .models import Entry


def _author_payload(request, author):
    from authors.models import _derive_web_from_id

    profile_image = ""
    if author.has_profile_image:
        profile_image = request.build_absolute_uri(
            reverse("author-profile-image", args=[author.id])
        )
    return {
        "type": "author",
        "id": author.fqid,
        "host": author.host,
        "displayName": author.display_name,
        "github": author.github or "",
        "profileImage": profile_image,
        "web": author.page or _derive_web_from_id(author.fqid),
    }


def _entry_fqid(entry):
    if entry.fqid:
        return str(entry.fqid).rstrip("/")
    return f"{entry.author.fqid.rstrip('/')}/entries/{entry.id}"


def _entry_payload(request, entry):
    from interactions.models import Comment, Like
    from interactions.views import _serialize_comment, _serialize_like

    entry_fqid = _entry_fqid(entry)
    entry_web = entry_fqid.replace("/api/", "/", 1)
    comments_qs = Comment.objects.filter(entry_fqid=entry_fqid).order_by("-published")
    likes_qs = Like.objects.filter(object_fqid=entry_fqid).order_by("-published")
    comments_size = 5
    likes_size = 50
    # Reference §4.1: type, title, id, web, description, contentType, content, author, comments, likes, published, visibility
    return {
        "type": "entry",
        "title": entry.title,
        "id": entry_fqid,
        "web": entry_web,
        "description": entry.title,
        "contentType": entry.content_type,
        "content": entry.content,
        "author": _author_payload(request, entry.author),
        "comments": {
            "type": "comments",
            "web": entry_web,
            "id": f"{entry_fqid}/comments",
            "page_number": 1,
            "size": comments_size,
            "count": comments_qs.count(),
            "src": [_serialize_comment(c) for c in comments_qs[:comments_size]],
        },
        "likes": {
            "type": "likes",
            "web": entry_web,
            "id": f"{entry_fqid}/likes",
            "page_number": 1,
            "size": likes_size,
            "count": likes_qs.count(),
            "src": [_serialize_like(l) for l in likes_qs[:likes_size]],
        },
        "published": entry.published_at.isoformat(),
        "visibility": entry.visibility,
    }


def _request_author(request):
    if not request.user.is_authenticated:
        return None
    return Author.objects.filter(user=request.user).first()


def _can_view_entry(entry, requester_author):
    if entry.is_deleted:
        return False
    if entry.visibility in {"PUBLIC", "UNLISTED"}:
        return True
    if requester_author and entry.author_id == requester_author.id:
        return True
    if entry.visibility == "FRIENDS":
        return bool(requester_author and are_friends(requester_author, entry.author))
    return False


def _parse_body_json(request):
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return None


def _normalize_entry_data(raw_data):
    data = {
        "title": (raw_data.get("title") or "").strip(),
        "content": raw_data.get("content") or "",
        "content_type": (raw_data.get("contentType") or raw_data.get("content_type") or "text/plain").strip(),
        "visibility": (raw_data.get("visibility") or "PUBLIC").strip().upper(),
    }
    return data


def _validate_entry_data(data, image, has_existing_image=False):
    errors = {}
    if not data["title"]:
        errors["title"] = "Title is required."
    if data["content_type"] not in {"text/plain", "text/markdown", "image/png", "image/jpeg"}:
        errors["contentType"] = "Invalid content type."
    if data["visibility"] not in {"PUBLIC", "UNLISTED", "FRIENDS"}:
        errors["visibility"] = "Invalid visibility value."

    is_image_type = data["content_type"] in {"image/png", "image/jpeg"}
    content = (data["content"] or "").strip()
    if is_image_type:
        if content:
            errors["content"] = "Content must be empty for image entries."
        if not image and not has_existing_image:
            errors["image"] = "Image file is required for image content types."
    else:
        if not content:
            errors["content"] = "Content is required for text and markdown entries."
        if image:
            errors["image"] = "Image uploads are only allowed for image content types."

    return errors


@csrf_exempt
def author_entries(request, author_id):
    author = get_object_or_404(Author, id=author_id)
    requester_author = _request_author(request)

    if request.method == "GET":
        queryset = Entry.objects.filter(author=author, is_deleted=False)
        if not (requester_author and requester_author.id == author.id):
            queryset = queryset.filter(visibility="PUBLIC")
        queryset = queryset.order_by("-published_at", "-created_at")
        return JsonResponse(
            {
                "type": "entries",
                "page_number": 1,
                "size": queryset.count(),
                "count": queryset.count(),
                "src": [_entry_payload(request, entry) for entry in queryset],
            }
        )

    if request.method == "POST":
        if not requester_author:
            return JsonResponse({"detail": "Authentication required."}, status=401)
        if requester_author.id != author.id:
            return JsonResponse({"detail": "Forbidden."}, status=403)

        if request.content_type and request.content_type.startswith("application/json"):
            payload = _parse_body_json(request)
            if payload is None:
                return JsonResponse({"detail": "Request body must be valid JSON."}, status=400)
            data = _normalize_entry_data(payload)
            image = None
        else:
            data = _normalize_entry_data(request.POST)
            image = request.FILES.get("image")

        errors = _validate_entry_data(data, image)
        if errors:
            return JsonResponse({"errors": errors}, status=400)

        image_data = None
        image_name = ""
        if image:
            image.seek(0)
            image_data = image.read()
            image_name = image.name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]

        entry = Entry.objects.create(
            author=author,
            title=data["title"],
            content=(data["content"] or "").strip(),
            content_type=data["content_type"],
            visibility=data["visibility"],
            image_data=image_data,
            image_name=image_name,
            published_at=timezone.now(),
        )
        from nodes.outbound import fan_out_entry
        fan_out_entry(entry)
        return JsonResponse(_entry_payload(request, entry), status=201)

    return HttpResponseNotAllowed(["GET", "POST"])


@csrf_exempt
def author_entry_detail(request, author_id, entry_serial):
    author = get_object_or_404(Author, id=author_id)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)
    requester_author = _request_author(request)

    if request.method == "GET":
        if not _can_view_entry(entry, requester_author):
            return JsonResponse({"detail": "Not found."}, status=404)
        return JsonResponse(_entry_payload(request, entry))

    if request.method == "PUT":
        if not requester_author:
            return JsonResponse({"detail": "Authentication required."}, status=401)
        if requester_author.id != author.id:
            return JsonResponse({"detail": "Forbidden."}, status=403)
        if entry.is_deleted:
            return JsonResponse({"detail": "Not found."}, status=404)

        payload = _parse_body_json(request)
        if payload is None:
            return JsonResponse({"detail": "Request body must be valid JSON."}, status=400)
        data = _normalize_entry_data(payload)
        errors = _validate_entry_data(data, None, has_existing_image=entry.has_image)
        if errors:
            return JsonResponse({"errors": errors}, status=400)

        entry.title = data["title"]
        entry.content = (data["content"] or "").strip()
        entry.content_type = data["content_type"]
        entry.visibility = data["visibility"]
        if data["content_type"] not in {"image/png", "image/jpeg"}:
            entry.clear_image()
        entry.save()
        from nodes.outbound import fan_out_entry_update
        fan_out_entry_update(entry)
        return JsonResponse(_entry_payload(request, entry))

    if request.method == "DELETE":
        if not requester_author:
            return JsonResponse({"detail": "Authentication required."}, status=401)
        if requester_author.id != author.id:
            return JsonResponse({"detail": "Forbidden."}, status=403)
        if entry.is_deleted:
            return JsonResponse({}, status=204)
        entry.is_deleted = True
        entry.save(update_fields=["is_deleted"])
        from nodes.outbound import fan_out_delete
        fan_out_delete(entry)
        return JsonResponse({}, status=204)

    return HttpResponseNotAllowed(["GET", "PUT", "DELETE"])
