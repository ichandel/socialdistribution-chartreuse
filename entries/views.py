from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from authors.models import Author
from follows.models import FollowRequest, are_friends

from .forms import EntryForm
from .models import Entry


def _current_author(user):
    return Author.objects.filter(user=user).first()


def _get_owned_entry(author, entry_id):
    return get_object_or_404(
        Entry,
        id=entry_id,
        author=author,
        is_deleted=False,
    )


def _can_view_entry(request, entry, author):
    if entry.is_deleted:
        return False
    if entry.visibility in {"PUBLIC", "UNLISTED"}:
        return True
    if entry.visibility == "FRIENDS":
        return bool(author and (entry.author_id == author.id or are_friends(author, entry.author)))
    return False


def _entry_fqid(entry):
    return f"{entry.author.fqid.rstrip('/')}/entries/{entry.id}"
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
        {"form": form, "missing_author": False, "edit_mode": False},
    )


@login_required
def entry_edit(request, entry_id):
    author = _current_author(request.user)
    if not author:
        return render(
            request,
            "entries/create.html",
            {"form": None, "missing_author": True, "edit_mode": True},
            status=400,
        )

    entry = _get_owned_entry(author, entry_id)
    if request.method == "POST":
        form = EntryForm(request.POST, request.FILES, instance=entry)
        if form.is_valid():
            updated = form.save(commit=False)
            is_image_type = updated.content_type in {"image/png", "image/jpeg"}
            if not is_image_type and updated.image:
                updated.image.delete(save=False)
                updated.image = None
            if request.POST.get("remove_image") == "1" and updated.image:
                updated.image.delete(save=False)
                updated.image = None
            updated.author = author
            updated.save()
            return redirect("entry-list")
    else:
        form = EntryForm(instance=entry)

    return render(
        request,
        "entries/create.html",
        {"form": form, "missing_author": False, "edit_mode": True, "entry": entry},
    )


@login_required
def entry_delete(request, entry_id):
    author = _current_author(request.user)
    if not author:
        return redirect("entry-list")

    entry = _get_owned_entry(author, entry_id)
    if request.method == "POST":
        entry.is_deleted = True
        entry.save()
    return redirect("entry-list")


@login_required
def stream_page(request):
    author = _current_author(request.user)
    public_entries = Entry.objects.filter(
        visibility="PUBLIC",
        is_deleted=False,
    )
    own_entries = Entry.objects.none()
    unlisted_entries_from_followed = Entry.objects.none()
    if author:
        own_entries = Entry.objects.filter(author=author, is_deleted=False)
        
        # include unlisted entries from authors this author follows, follow must be approved
        followed_ids = FollowRequest.objects.filter(actor=author, status=FollowRequest.STATUS_APPROVED,).values_list("object_id", flat=True)  # used "object_id" to refer to the database id that Django stores of the "object" foreign key
        unlisted_entries_from_followed = Entry.objects.filter(visibility="UNLISTED", author_id__in=followed_ids, is_deleted=False,)  # use author_id to get database id itself and then __in to check if author_id is present in followed_ids

    entries = (
        (public_entries | own_entries | unlisted_entries_from_followed)
        .select_related("author")
        .distinct()
        .order_by("-published_at", "-created_at")
    )
    return render(request, "entries/stream.html", {"entries": entries, "author": author})


def entry_detail(request, pk):
    entry = get_object_or_404(Entry.objects.select_related("author"), pk=pk)
    author = _current_author(request.user) if request.user.is_authenticated else None
    if not _can_view_entry(request, entry, author):
        raise Http404("Entry not found.")

    context = {
        "entry": entry,
        "author": author,
        "author_fqid": author.fqid if author else "",
        "entry_fqid": _entry_fqid(entry),
    }
    return render(request, "entries/detail.html", context)
