from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect, render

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


def register(request):
    if request.user.is_authenticated:
        return redirect("entry-list")

    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("entry-list")
    else:
        form = UserCreationForm()

    return render(request, "registration/register.html", {"form": form})
