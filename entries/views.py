from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from authors.models import Author

from .forms import EntryForm
from .models import Entry


def _current_author(user):
    return Author.objects.filter(user=user).first()


@login_required
def entry_list(request):
    author = _current_author(request.user)
    entries = Entry.objects.none()
    if author:
        entries = Entry.objects.filter(author=author, is_deleted=False)
    return render(request, "entries/list.html", {"entries": entries, "author": author})


@login_required
def entry_create(request):
    author = _current_author(request.user)
    if not author:
        return render(
            request,
            "entries/create.html",
            {"form": None, "missing_author": True},
            status=400,
        )

    if request.method == "POST":
        form = EntryForm(request.POST, request.FILES)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.author = author
            entry.save()
            return redirect("entry-list")
    else:
        form = EntryForm()

    return render(
        request,
        "entries/create.html",
        {"form": form, "missing_author": False},
    )


@login_required
def stream_page(request):
    author = _current_author(request.user)
    public_entries = Entry.objects.filter(
        visibility="PUBLIC",
        is_deleted=False,
    )
    own_entries = Entry.objects.none()
    if author:
        own_entries = Entry.objects.filter(author=author, is_deleted=False)

    entries = (
        (public_entries | own_entries)
        .select_related("author")
        .distinct()
        .order_by("-published_at", "-created_at")
    )
    return render(request, "entries/stream.html", {"entries": entries, "author": author})
