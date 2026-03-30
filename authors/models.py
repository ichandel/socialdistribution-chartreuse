import os
import uuid
from mimetypes import guess_type

from django.conf import settings
from django.db import models


class Author(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="author_profile",
        null=True,
        blank=True,
    )
    fqid = models.URLField(
        unique=True,
        blank=True,
        help_text="Fully qualified URL identity for this author.",
    )
    host = models.URLField(blank=True)
    display_name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    github = models.URLField(blank=True)
    
    profile_image_data = models.BinaryField(blank=True, null=True)
    profile_image_name = models.CharField(max_length=255, blank=True, default="")
    profile_image_content_type = models.CharField(max_length=100, blank=True, default="")
    page = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at"], name="author_created_desc_idx"),
            models.Index(fields=["display_name"], name="author_display_name_idx"),
        ]

    def __str__(self):
        return self.display_name

    def get_api_url(self):
        return f"{self.host.rstrip('/')}/api/authors/{self.id}"

    def get_profile_url(self):
        return f"{self.host.rstrip('/')}/authors/{self.id}"

    @property
    def has_profile_image(self):
        return bool(self.profile_image_data)

    def set_profile_image_from_upload(self, uploaded_file):
        if not uploaded_file:
            return
        uploaded_file.seek(0)
        self.profile_image_data = uploaded_file.read()
        self.profile_image_name = uploaded_file.name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        self.profile_image_content_type = (
            getattr(uploaded_file, "content_type", "")
            or guess_type(self.profile_image_name)[0]
            or "application/octet-stream"
        )
        if hasattr(self, "profile_image"):
            self.profile_image = None

    def clear_profile_image(self):
        self.profile_image_data = None
        self.profile_image_name = ""
        self.profile_image_content_type = ""
        if hasattr(self, "profile_image"):
            self.profile_image = None

    def save(self, *args, **kwargs):
        # Keep profile images out of filesystem storage for new uploads.
        legacy_profile_image = getattr(self, "profile_image", None)
        if legacy_profile_image and hasattr(legacy_profile_image, "_committed") and not legacy_profile_image._committed:
            uploaded = legacy_profile_image.file
            uploaded.seek(0)
            self.profile_image_data = uploaded.read()
            self.profile_image_name = (legacy_profile_image.name or "").rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            self.profile_image_content_type = (
                getattr(legacy_profile_image.file, "content_type", "")
                or guess_type(self.profile_image_name)[0]
                or "application/octet-stream"
            )
            self.profile_image = None
        if self.user:
            if not self.host:
                # On Heroku, generate correct fully-qualified URLs using BASE_URL.
                # Fall back to local dev default when BASE_URL is not set.
                base_url = os.getenv("BASE_URL") or os.getenv("NODE_BASE_URL") or "http://127.0.0.1:8000"
                self.host = base_url.rstrip("/") + "/"
            if not self.fqid:
                self.fqid = self.get_api_url()
            if not self.page:
                self.page = self.get_profile_url()
        super().save(*args, **kwargs)


def _derive_web_from_id(author_id):
    """Derive the canonical HTML profile URL from an author FQID.

    Spec example: id   = http://nodebbbb/api/authors/222
                  web  = http://nodebbbb/authors/222

    Strips ``/api`` from the path segment so the profile URL has no ``/api/``
    component.  Returns an empty string if the id does not match the expected
    ``/api/authors/{serial}`` pattern.
    """
    if not author_id:
        return ""
    # Replace the first occurrence of /api/authors/ with /authors/
    if "/api/authors/" in author_id:
        return author_id.replace("/api/authors/", "/authors/", 1).rstrip("/")
    return ""


def normalize_remote_author(author_data):
    """Return a normalized copy of a remote author dict for interop with non-spec nodes.

    Applies field-name aliases and type coercions so our code only ever sees the
    canonical shape regardless of what the remote node actually sent:

    - ``url`` → ``web``  (some groups use "url" where the spec says "web")
    - ``name`` → ``displayName``  (occasional alias)
    - ``profileImage: null`` → ``""``  (coerce null to empty string)
    - ``github: null``    → ``""``
    - ``host`` missing trailing slash  → add it  (spec: "https://host/api/")
    - ``web`` is a root URL or missing → derive from ``id``  (spec: "host/authors/{id}")
    """
    if not isinstance(author_data, dict):
        return author_data

    d = dict(author_data)

    # Field-name aliases (cover common deviations from the spec)
    if not d.get("web") and d.get("url"):
        d["web"] = d["url"]
    if not d.get("web") and d.get("page"):
        d["web"] = d["page"]
    if not d.get("displayName") and d.get("name"):
        d["displayName"] = d["name"]
    if not d.get("displayName") and d.get("display_name"):
        d["displayName"] = d["display_name"]

    # Null coercions (JSON null → empty string for optional string fields)
    for field in ("profileImage", "github", "web", "host"):
        if d.get(field) is None:
            d[field] = ""

    # Ensure host ends with "/"
    if d.get("host") and not d["host"].endswith("/"):
        d["host"] = d["host"] + "/"

    # Correct web if it does not contain "/authors/" — i.e. it is a root URL
    # or the author API URL (same as id).  Derive the proper HTML profile path
    # from id instead.
    web = d.get("web", "")
    if not web or "/authors/" not in web:
        derived = _derive_web_from_id(d.get("id", ""))
        if derived:
            d["web"] = derived

    # Strip /api/ from the web URL — the spec requires web to be the HTML
    # profile path (e.g. https://host/authors/uuid), not the API path.
    # Some nodes incorrectly set web = id (which includes /api/authors/).
    if "/api/authors/" in d.get("web", ""):
        d["web"] = d["web"].replace("/api/authors/", "/authors/", 1)

    return d


def get_or_create_remote_author(author_data):
    """Upsert a proxy Author row for a remote author from their API JSON.

    Remote authors have user=None and are identified by their FQID.
    Normalizes the incoming dict first so minor spec deviations from partner
    nodes (e.g. ``url`` vs ``web``) are handled transparently.
    """
    author_data = normalize_remote_author(author_data)
    fqid = (author_data.get("id") or "").strip()
    if not fqid:
        return None
    defaults = {
        "host": author_data.get("host", ""),
        "display_name": author_data.get("displayName", "Unknown"),
        "github": author_data.get("github", ""),
        "page": author_data.get("web", ""),
    }
    author, _ = Author.objects.update_or_create(fqid=fqid, defaults=defaults)
    return author
