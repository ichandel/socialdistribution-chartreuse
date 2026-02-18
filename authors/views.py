from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import render

from .models import Author


def healthcheck(_request):
    return JsonResponse({"status": "ok", "service": "socialdistribution"})


def author_detail(_request, author_id):
    author = get_object_or_404(Author, id=author_id)
    return JsonResponse(
        {
            "type": "author",
            "id": author.fqid,
            "host": author.host,
            "displayName": author.display_name,
            "github": author.github,
            "profileImage": author.profile_image,
            "page": author.page,
        }
    )


def author_profile_page(request, author_id):
    author = get_object_or_404(Author, id=author_id)
    return render(request, "authors/profile.html", {"author": author})
