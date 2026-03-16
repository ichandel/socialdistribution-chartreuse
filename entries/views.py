import time

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.utils import OperationalError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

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
        # SQLite can transiently lock the database if another write is in-flight.
        # Retry briefly so deletes don't error out during short contention.
        for attempt in range(3):
            try:
                entry.save()
                break
            except OperationalError as exc:
                if "database is locked" not in str(exc).lower():
                    raise
                if attempt == 2:
                    messages.error(
                        request,
                        "Database is busy (SQLite is locked). Close any DB editors and try again.",
                    )
                time.sleep(0.2)
    return redirect("entry-list")


@login_required
def stream_page(request):
    author = _current_author(request.user)
    public_entries = Entry.objects.filter(
        visibility="PUBLIC",
        is_deleted=False,
    )

    own_entries = Entry.objects.none()
    following_entries = Entry.objects.none()
    friends_entries = Entry.objects.none()

    if author:
        own_entries = Entry.objects.filter(author=author, is_deleted=False)
        
        following_ids = FollowRequest.objects.filter(
            actor=author, 
            status=FollowRequest.STATUS_APPROVED
        ).values_list('object_id', flat=True)
        
        follower_ids = FollowRequest.objects.filter(
            object=author, 
            status=FollowRequest.STATUS_APPROVED
        ).values_list('actor_id', flat=True)
        
        friends_ids = set(following_ids).intersection(set(follower_ids))
        
        following_entries = Entry.objects.filter(
            author_id__in=following_ids,
            visibility="UNLISTED",
            is_deleted=False
        )
        
        friends_entries = Entry.objects.filter(
            author_id__in=friends_ids,
            visibility="FRIENDS",
            is_deleted=False
        )

    entries = (
        (public_entries | own_entries | following_entries | friends_entries)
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

    entry_url = request.build_absolute_uri(reverse("entry-detail", args=[entry.pk]))
    context = {
        "entry": entry,
        "author": author,
        "author_fqid": author.fqid if author else "",
        "entry_fqid": _entry_fqid(entry),
        "entry_url": entry_url,
    }
    return render(request, "entries/detail.html", context)
