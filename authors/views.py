import json
from mimetypes import guess_type
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt

from follows.models import FollowRequest, are_friends
from entries.models import Entry

from .forms import AuthorProfileForm
from .models import Author


def healthcheck(_request):
    return JsonResponse({"status": "ok", "service": "socialdistribution"})


def _author_to_json(request, author):
    """Build the API JSON object for one author. Used by author_detail and author_list."""
    profile_image_url = ""
    if author.has_profile_image:
        profile_image_url = request.build_absolute_uri(
            reverse("author-profile-image", args=[author.id])
        )
    return {
        "type": "author",
        "id": author.fqid,
        "host": author.host,
        "displayName": author.display_name,
        "description": author.description or "",
        "github": author.github or "",
        "profileImage": profile_image_url,
        "page": author.page,
    }


@csrf_exempt
def author_detail(request, author_id):
    author = get_object_or_404(Author, id=author_id)
    if request.method == "GET":
        return JsonResponse(_author_to_json(request, author))
    if request.method == "PUT":
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Authentication required"}, status=401)
        if author.user != request.user:
            return JsonResponse({"error": "Forbidden"}, status=403)
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)

        if "displayName" in data:
            val = data["displayName"]
            if not isinstance(val, str) or len(val.strip()) == 0 or len(val) > 100:
                return JsonResponse(
                    {"error": "displayName must be a non-empty string, max 100 chars"},
                    status=400,
                )
            author.display_name = val.strip()
        if "github" in data:
            author.github = data["github"] if isinstance(data["github"], str) else ""
        if "profileImage" in data:
            if not data["profileImage"]:
                author.clear_profile_image()
        if "description" in data:
            author.description = (
                data["description"] if isinstance(data["description"], str) else ""
            )

        author.save()
        return JsonResponse(_author_to_json(request, author))

    return JsonResponse({"error": "Method not allowed"}, status=405)


# The following profile context logic from Anysphere, Cursor, "Add template context for author profile: can_follow, can_unfollow, request_pending, is_friend using FollowRequest and are_friends when viewer is logged in and not viewing own profile", 2026-02-21.
def author_profile_page(request, author_id):
    author = get_object_or_404(Author, id=author_id)
    can_edit = (
        request.user.is_authenticated
        and author.user_id is not None
        and author.user_id == request.user.id
    )
    current_author = None
    if request.user.is_authenticated:
        current_author = Author.objects.filter(user=request.user).first()
    is_own_profile = current_author and current_author.id == author.id
    
    sent_fr = None
    if current_author and not is_own_profile:
        sent_fr = FollowRequest.objects.filter(
            actor=current_author, object=author
        ).first()
        
    can_follow = (
        not is_own_profile
        and current_author
        and (sent_fr is None or sent_fr.status == FollowRequest.STATUS_DENIED)
    )
    request_pending = sent_fr is not None and sent_fr.status == FollowRequest.STATUS_PENDING
    can_unfollow = sent_fr is not None and sent_fr.status == FollowRequest.STATUS_APPROVED
    is_friend = (
        are_friends(current_author, author)
        if current_author and not is_own_profile
        else False
    )

    followers_qs = FollowRequest.objects.filter(
        object=author, status=FollowRequest.STATUS_APPROVED
    ).select_related("actor")
    all_followers = [fr.actor for fr in followers_qs]

    
    following_qs = FollowRequest.objects.filter(
        actor=author, status=FollowRequest.STATUS_APPROVED
    ).select_related("object")
    all_following = [fr.object for fr in following_qs]

    follower_ids = {f.id for f in all_followers}
    following_ids = {f.id for f in all_following}
    friend_ids = follower_ids.intersection(following_ids)

    friends_list = [f for f in all_followers if f.id in friend_ids]
    pure_followers = [f for f in all_followers if f.id not in friend_ids]
    pure_following = [f for f in all_following if f.id not in friend_ids]

    public_entries = (
        Entry.objects.filter(author=author, visibility="PUBLIC", is_deleted=False)
        .order_by("-published_at", "-created_at")[:20]
    )

    return render(
        request,
        "authors/profile.html",
        {
            "author": author,
            "can_edit": can_edit,
            "can_follow": can_follow,
            "can_unfollow": can_unfollow,
            "request_pending": request_pending,
            "is_friend": is_friend,
            "friends": friends_list,
            "followers": pure_followers,
            "following": pure_following,
            "public_entries": public_entries,
        },
    )


@login_required
def my_profile_page(request):
    author = get_object_or_404(Author, user=request.user)
    return redirect("author-profile-page", author_id=author.id)


@login_required
def edit_profile_page(request):
    author = get_object_or_404(Author, user=request.user)
    if request.method == "POST":
        form = AuthorProfileForm(request.POST, request.FILES, instance=author)
        if form.is_valid():
            updated_author = form.save(commit=False)
            uploaded_profile_image = form.cleaned_data.get("profile_image")
            if uploaded_profile_image:
                updated_author.set_profile_image_from_upload(uploaded_profile_image)
            updated_author.save()
            return redirect("author-profile-page", author_id=author.id)
    else:
        form = AuthorProfileForm(instance=author)

    return render(request, "authors/edit_profile.html", {"form": form, "author": author})


def register(request):
    if request.user.is_authenticated:
        return redirect("entry-list")

    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False
            user.save()
            request.session["register_pending"] = True
            return redirect("register")
    else:
        form = UserCreationForm()

    pending = request.session.pop("register_pending", False)
    return render(request, "registration/register.html", {"form": form, "pending": pending})


def author_list(request):
    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    try:
        page = int(request.GET.get("page", 1))
        size = int(request.GET.get("size", 10))
    except (ValueError, TypeError):
        return JsonResponse(
            {"error": "page and size must be positive integers"}, status=400
        )

    if page < 1 or size < 1:
        return JsonResponse(
            {"error": "page and size must be positive integers"}, status=400
        )

    start = (page - 1) * size
    authors = Author.objects.all()[start : start + size]
    return JsonResponse({
        "type": "authors",
        "authors": [_author_to_json(request, a) for a in authors],
    })


def author_list_page(request):
    """Public page listing all authors on this node (US-16 community UI)."""
    authors = Author.objects.all()
    return render(request, "authors/list.html", {"authors": authors})


# --- US-04: GitHub activity sync ---

@login_required
def sync_github_view(request):
    """POST: sync the current user's GitHub activity into public entries (US-04)."""
    if request.method != "POST":
        return redirect("my-profile-page")

    author = get_object_or_404(Author, user=request.user)

    if not author.github:
        messages.error(
            request,
            "No GitHub URL set on your profile. Add one in Edit Profile first.",
        )
        return redirect("author-profile-page", author_id=author.id)

    from .github_sync import sync_author_github

    count = sync_author_github(author)
    if count:
        messages.success(request, f"Synced {count} new GitHub event(s) as public entries.")
    else:
        messages.info(request, "No new GitHub events found since last sync.")

    return redirect("author-profile-page", author_id=author.id)


def api_github_sync(request, author_id):
    """POST /api/authors/<uuid>/github-sync/ — trigger GitHub sync for this author (US-04 REST parity)."""
    author = get_object_or_404(Author, id=author_id)

    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required"}, status=401)
    if author.user != request.user:
        return JsonResponse({"error": "Forbidden"}, status=403)
    if not author.github:
        return JsonResponse({"error": "No GitHub URL set on your profile."}, status=400)

    from .github_sync import sync_author_github

    count = sync_author_github(author)
    return JsonResponse({"synced": count})

# The following function was written with the help of ChatGPT 5.2, "How do I find the content-type of a file?"
# March 16, 2026 Ishaan Chandel https://chatgpt.com/ 
def author_profile_image(request, author_id):
    author = get_object_or_404(Author, id=author_id)
    if not author.has_profile_image:
        raise Http404("Profile image not found.")

    if author.profile_image_data:
        content_type = author.profile_image_content_type or guess_type(author.profile_image_name or "")[0] or "application/octet-stream"
        return HttpResponse(author.profile_image_data, content_type=content_type)

    raise Http404("Profile image not found.")
