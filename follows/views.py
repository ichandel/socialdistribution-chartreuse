import json

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from authors.models import Author
from authors.views import _author_to_json

from .models import FollowRequest


def _current_author(request):
    """Logged-in user's author, or None."""
    if not request.user.is_authenticated:
        return None
    return Author.objects.filter(user=request.user).first()


def _parse_pagination(request):
    """Parse page/size from GET; return error response if invalid."""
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
    """Paginated list of authors who follow this author."""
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
    """Paginated list of authors this author follows."""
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


# The following view from Anysphere, Cursor, "Django view for follow endpoint: POST creates follow request or returns 200 if already PENDING/APPROVED, allow re-request if DENIED; DELETE removes approved follow and return 204", 2026-02-21.
def follow_action(request, author_id):
    """POST to send follow request, DELETE to unfollow."""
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
    """Incoming PENDING follow requests for current author."""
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
    """Approve or deny one follow request (PUT with status APPROVED/DENIED)."""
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
    """Profile form: send follow request, redirect back to profile."""
    if request.method != "POST":
        return redirect("author-profile-page", author_id=author_id)
    author = get_object_or_404(Author, id=author_id)
    current = _current_author(request)
    if current is None or current.id == author.id:
        return redirect("author-profile-page", author_id=author_id)
    fr, created = FollowRequest.objects.get_or_create(
        actor=current,
        object=author,
        defaults={"status": FollowRequest.STATUS_PENDING},
    )
    if not created and fr.status == FollowRequest.STATUS_DENIED:
        fr.status = FollowRequest.STATUS_PENDING
        fr.save(update_fields=["status", "updated_at"])
    return redirect("author-profile-page", author_id=author_id)


@login_required
def follow_web_delete(request, author_id):
    """Profile form: unfollow, redirect back to profile."""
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
    """Page to see and approve/deny incoming follow requests."""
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
    """Approve one request, redirect to follow-requests page."""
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
    """Deny one request, redirect to follow-requests page."""
    if request.method != "POST":
        return redirect("follow-requests-page")
    fr = get_object_or_404(FollowRequest, id=request_id)
    current = _current_author(request)
    if current is not None and fr.object_id == current.id:
        fr.status = FollowRequest.STATUS_DENIED
        fr.save(update_fields=["status", "updated_at"])
    return redirect("follow-requests-page")

def friends_list(request, author_id):
    """Paginated list of mutual friends (approved in both directions)."""
    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    
    author = get_object_or_404(Author, id=author_id)
    page, size, err = _parse_pagination(request)
    if err is not None:
        return err
    start = (page - 1) * size

    followers_ids = FollowRequest.objects.filter(
        object=author, status=FollowRequest.STATUS_APPROVED
    ).values_list('actor_id', flat=True)

    following_ids = FollowRequest.objects.filter(
        actor=author, status=FollowRequest.STATUS_APPROVED
    ).values_list('object_id', flat=True)

    friends_ids = set(followers_ids).intersection(set(following_ids))

    friends = Author.objects.filter(id__in=friends_ids)[start : start + size]

    return JsonResponse({
        "type": "authors",
        "authors": [_author_to_json(request, f) for f in friends],
    })


def check_follower(request, author_id, foreign_author_id):
    """Check if foreign_author_id is a follower of author_id."""
    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    is_follower = FollowRequest.objects.filter(
        object_id=author_id,
        actor_id=foreign_author_id,
        status=FollowRequest.STATUS_APPROVED
    ).exists()

    if is_follower:
        foreign_author = get_object_or_404(Author, id=foreign_author_id)
        return JsonResponse(_author_to_json(request, foreign_author), status=200)
    else:
        return JsonResponse({"error": "Not a follower"}, status=404)
