from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404

from authors.models import Author
from authors.views import _author_to_json

from .models import FollowRequest


def _current_author(request):
    """Return the Author for the authenticated user, or None."""
    if not request.user.is_authenticated:
        return None
    return Author.objects.filter(user=request.user).first()


def _parse_pagination(request):
    """Return (page, size) or (None, None) and optional error JsonResponse."""
    try:
        page = int(request.GET.get("page", 1))
        size = int(request.GET.get("size", 10))
    except (ValueError, TypeError):
        return None, None, JsonResponse(
            {"error": "page and size must be positive integers"}, status=400
        )
    if page < 1 or size < 1:
        return None, None, JsonResponse(
            {"error": "page and size must be positive integers"}, status=400
        )
    return page, size, None


def followers_list(request, author_id):
    """GET /api/authors/{id}/followers/ — paginated list of authors who follow this author."""
    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    author = get_object_or_404(Author, id=author_id)
    page, size, err = _parse_pagination(request)
    if err is not None:
        return err
    start = (page - 1) * size
    qs = (
        FollowRequest.objects.filter(object=author, status=FollowRequest.STATUS_APPROVED)
        .select_related("actor")[start : start + size]
    )
    authors = [fr.actor for fr in qs]
    return JsonResponse({
        "type": "authors",
        "authors": [_author_to_json(request, a) for a in authors],
    })


def following_list(request, author_id):
    """GET /api/authors/{id}/following/ — paginated list of authors this author follows."""
    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    author = get_object_or_404(Author, id=author_id)
    page, size, err = _parse_pagination(request)
    if err is not None:
        return err
    start = (page - 1) * size
    qs = (
        FollowRequest.objects.filter(actor=author, status=FollowRequest.STATUS_APPROVED)
        .select_related("object")[start : start + size]
    )
    authors = [fr.object for fr in qs]
    return JsonResponse({
        "type": "authors",
        "authors": [_author_to_json(request, a) for a in authors],
    })


def follow_action(request, author_id):
    """POST = send follow request; DELETE = unfollow. GET not used for this endpoint."""
    author = get_object_or_404(Author, id=author_id)

    if request.method == "POST":
        current = _current_author(request)
        if current is None:
            return JsonResponse({"error": "Authentication required"}, status=401)
        if current.id == author.id:
            return JsonResponse(
                {"error": "Cannot follow yourself"}, status=400
            )
        fr, created = FollowRequest.objects.get_or_create(
            actor=current,
            object=author,
            defaults={"status": FollowRequest.STATUS_PENDING},
        )
        if not created:
            if fr.status == FollowRequest.STATUS_APPROVED:
                return JsonResponse(
                    {"type": "follow", "status": "following"},
                    status=200,
                )
            if fr.status == FollowRequest.STATUS_PENDING:
                return JsonResponse(
                    {"type": "follow", "status": "pending"},
                    status=200,
                )
            # DENIED: allow re-request
            fr.status = FollowRequest.STATUS_PENDING
            fr.save(update_fields=["status", "updated_at"])
        return JsonResponse(
            {"type": "follow", "status": "pending"},
            status=201,
        )

    if request.method == "DELETE":
        current = _current_author(request)
        if current is None:
            return JsonResponse({"error": "Authentication required"}, status=401)
        fr = FollowRequest.objects.filter(
            actor=current,
            object=author,
            status=FollowRequest.STATUS_APPROVED,
        ).first()
        if fr is None:
            return JsonResponse({"error": "Not following this author"}, status=404)
        fr.delete()
        return HttpResponse(status=204)

    return JsonResponse({"error": "Method not allowed"}, status=405)
