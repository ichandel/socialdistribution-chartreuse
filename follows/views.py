import json

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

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


def follow_requests_list(request):
    """GET /api/follow-requests/ — incoming PENDING requests for the current author (US-10)."""
    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    current = _current_author(request)
    if current is None:
        return JsonResponse({"error": "Authentication required"}, status=401)
    qs = FollowRequest.objects.filter(
        object=current,
        status=FollowRequest.STATUS_PENDING,
    ).select_related("actor").order_by("-created_at")
    items = [
        {
            "id": str(fr.id),
            "actor": _author_to_json(request, fr.actor),
            "status": fr.status,
            "created_at": fr.created_at.isoformat(),
        }
        for fr in qs
    ]
    return JsonResponse({"type": "follow-requests", "follow_requests": items})


def follow_request_detail(request, request_id):
    """PUT /api/follow-requests/{id}/ — approve or deny an incoming request (US-11)."""
    if request.method != "PUT":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    current = _current_author(request)
    if current is None:
        return JsonResponse({"error": "Authentication required"}, status=401)
    fr = get_object_or_404(FollowRequest, id=request_id)
    if fr.object_id != current.id:
        return JsonResponse({"error": "Forbidden"}, status=403)
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    status_val = data.get("status")
    if status_val not in (FollowRequest.STATUS_APPROVED, FollowRequest.STATUS_DENIED):
        return JsonResponse(
            {"error": "status must be APPROVED or DENIED"},
            status=400,
        )
    fr.status = status_val
    fr.save(update_fields=["status", "updated_at"])
    return JsonResponse({
        "id": str(fr.id),
        "actor": _author_to_json(request, fr.actor),
        "object": _author_to_json(request, fr.object),
        "status": fr.status,
        "created_at": fr.created_at.isoformat(),
        "updated_at": fr.updated_at.isoformat(),
    })


@login_required
def follow_web_create(request, author_id):
    """POST from profile: send follow request, then redirect back to profile."""
    if request.method != "POST":
        return redirect("author-profile-page", author_id=author_id)
    author = get_object_or_404(Author, id=author_id)
    current = _current_author(request)
    if current is None or current.id == author.id:
        return redirect("author-profile-page", author_id=author_id)
    FollowRequest.objects.get_or_create(
        actor=current,
        object=author,
        defaults={"status": FollowRequest.STATUS_PENDING},
    )
    fr = FollowRequest.objects.get(actor=current, object=author)
    if fr.status == FollowRequest.STATUS_DENIED:
        fr.status = FollowRequest.STATUS_PENDING
        fr.save(update_fields=["status", "updated_at"])
    return redirect("author-profile-page", author_id=author_id)


@login_required
def follow_web_delete(request, author_id):
    """POST from profile: unfollow, then redirect back to profile."""
    if request.method != "POST":
        return redirect("author-profile-page", author_id=author_id)
    author = get_object_or_404(Author, id=author_id)
    current = _current_author(request)
    if current is not None:
        FollowRequest.objects.filter(
            actor=current,
            object=author,
            status=FollowRequest.STATUS_APPROVED,
        ).delete()
    return redirect("author-profile-page", author_id=author_id)


@login_required
def follow_requests_page(request):
    """Browser page listing incoming follow requests (US-10); approve/deny from here (US-11)."""
    current = _current_author(request)
    if current is None:
        return redirect("login")
    requests_list = (
        FollowRequest.objects.filter(
            object=current,
            status=FollowRequest.STATUS_PENDING,
        )
        .select_related("actor")
        .order_by("-created_at")
    )
    return render(
        request,
        "follows/follow_requests.html",
        {"follow_requests": requests_list},
    )


@login_required
def follow_request_approve(request, request_id):
    """POST: approve one follow request, redirect to follow-requests page."""
    if request.method != "POST":
        return redirect("follow-requests-page")
    fr = get_object_or_404(FollowRequest, id=request_id)
    current = _current_author(request)
    if current is not None and fr.object_id == current.id:
        fr.status = FollowRequest.STATUS_APPROVED
        fr.save(update_fields=["status", "updated_at"])
    return redirect("follow-requests-page")


@login_required
def follow_request_deny(request, request_id):
    """POST: deny one follow request, redirect to follow-requests page."""
    if request.method != "POST":
        return redirect("follow-requests-page")
    fr = get_object_or_404(FollowRequest, id=request_id)
    current = _current_author(request)
    if current is not None and fr.object_id == current.id:
        fr.status = FollowRequest.STATUS_DENIED
        fr.save(update_fields=["status", "updated_at"])
    return redirect("follow-requests-page")
