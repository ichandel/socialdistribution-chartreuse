import json
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import render

from .models import Author


def healthcheck(_request):
    return JsonResponse({"status": "ok", "service": "socialdistribution"})


def author_profile_page(request, author_id):
    author = get_object_or_404(Author, id=author_id)
    return render(request, "authors/profile.html", {"author": author})


def _author_to_json(author):
    """Build the API JSON object for one author. Used by author_detail and author_list."""
    return {
        "type": "author",
        "id": author.fqid,
        "host": author.host,
        "displayName": author.display_name,
        "github": author.github or "",
        "profileImage": author.profile_image or "",
        "page": author.page,
    }


def author_detail(request, author_id):
    author = get_object_or_404(Author, id=author_id)
    if request.method == "GET":
        return JsonResponse(_author_to_json(author))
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
            author.profile_image = (
                data["profileImage"] if isinstance(data["profileImage"], str) else ""
            )

        author.save()
        return JsonResponse(_author_to_json(author))

    return JsonResponse({"error": "Method not allowed"}, status=405)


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
        "authors": [_author_to_json(a) for a in authors],
    })