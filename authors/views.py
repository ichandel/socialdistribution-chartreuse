from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect, render

from .forms import AuthorProfileForm
from .models import Author


def healthcheck(_request):
    return JsonResponse({"status": "ok", "service": "socialdistribution"})


def author_detail(request, author_id):
    author = get_object_or_404(Author, id=author_id)
    profile_image_url = ""
    if author.profile_image:
        profile_image_url = request.build_absolute_uri(author.profile_image.url)
    return JsonResponse(
        {
            "type": "author",
            "id": author.fqid,
            "host": author.host,
            "displayName": author.display_name,
            "description": author.description,
            "github": author.github,
            "profileImage": profile_image_url,
            "page": author.page,
        }
    )


def author_profile_page(request, author_id):
    author = get_object_or_404(Author, id=author_id)
    can_edit = request.user.is_authenticated and author.user_id == request.user.id
    return render(
        request,
        "authors/profile.html",
        {"author": author, "can_edit": can_edit},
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
            form.save()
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
            user = form.save()
            login(request, user)
            return redirect("entry-list")
    else:
        form = UserCreationForm()

    return render(request, "registration/register.html", {"form": form})
