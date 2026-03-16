import time
from mimetypes import guess_type

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.db.utils import OperationalError
from django.http import FileResponse, Http404, HttpResponse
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


def _entry_image_url(request, entry):
    return request.build_absolute_uri(reverse("entry-image", args=[entry.id]))


def _entry_image_response(entry):
    if entry.image_data:
        if entry.content_type in {"image/png", "image/jpeg"}:
            content_type = entry.content_type
        else:
            content_type = guess_type(entry.image_name or "")[0] or "application/octet-stream"
        return HttpResponse(entry.image_data, content_type=content_type)

    # Backward-compatible fallback for any records that still use file storage.
    if entry.content_type in {"image/png", "image/jpeg"}:
        content_type = entry.content_type
    else:
        content_type = guess_type(entry.image.name)[0] or "application/octet-stream"
    return FileResponse(entry.image.open("rb"), content_type=content_type)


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
            uploaded_image = form.cleaned_data.get("image")
            if uploaded_image:
                entry.set_image_from_upload(uploaded_image)
            elif entry.content_type not in {"image/png", "image/jpeg"}:
                entry.clear_image()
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
            uploaded_image = form.cleaned_data.get("image")
            remove_image = request.POST.get("remove_image") == "1"
            if not is_image_type or remove_image:
                updated.clear_image()
            elif uploaded_image:
                updated.set_image_from_upload(uploaded_image)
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
        "entry_image_url": _entry_image_url(request, entry) if entry.has_image else "",
    }
    return render(request, "entries/detail.html", context)


def entry_image(request, entry_id):
    entry = get_object_or_404(
        Entry.objects.select_related("author"),
        id=entry_id,
        is_deleted=False,
    )
    if not entry.has_image:
        raise Http404("Image not found.")

    author = _current_author(request.user) if request.user.is_authenticated else None
    if not _can_view_entry(request, entry, author):
        raise Http404("Image not found.")

    return _entry_image_response(entry)


def entry_image_by_media_path(request, file_name):
    # Backward-compatible guard for legacy markdown links that point at /media/entries/*.
    # TODO: remove later
    basename = file_name.split("/")[-1]
    entry = get_object_or_404(
        Entry.objects.select_related("author"),
        Q(image_name=basename) | Q(image=f"entries/{file_name}"),
        is_deleted=False,
    )
    author = _current_author(request.user) if request.user.is_authenticated else None
    if not _can_view_entry(request, entry, author):
        raise Http404("Image not found.")

    return _entry_image_response(entry)
