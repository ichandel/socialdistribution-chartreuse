# Architecture & User Story Implementation Guide

This document describes the overall architecture of the Social Distribution project and explains exactly how each of the 67 user stories is implemented in the codebase. It is intended to give any reader a full understanding of the project's design decisions, data models, URL routing, view logic, and cross-node federation mechanisms.

---

## Table of Contents

1. [High-Level Architecture](#1-high-level-architecture)
2. [Tech Stack](#2-tech-stack)
3. [Project Structure](#3-project-structure)
4. [Data Models](#4-data-models)
5. [URL Routing](#5-url-routing)
6. [Authentication & Authorization](#6-authentication--authorization)
7. [Cross-Node Federation](#7-cross-node-federation)
8. [User Story Implementations](#8-user-story-implementations)
   - [Identity & Profiles (US-01 to US-07)](#identity--profiles-us-01-to-us-07)
   - [Entries / Posts (US-08 to US-19)](#entries--posts-us-08-to-us-19)
   - [Stream (US-20 to US-25)](#stream-us-20-to-us-25)
   - [Visibility (US-26 to US-35)](#visibility-us-26-to-us-35)
   - [Sharing & Links (US-36 to US-38)](#sharing--links-us-36-to-us-38)
   - [Follow System (US-39 to US-46)](#follow-system-us-39-to-us-46)
   - [Comments & Likes (US-47 to US-51)](#comments--likes-us-47-to-us-51)
   - [Node Administration (US-52 to US-67)](#node-administration-us-52-to-us-67)

---

## 1. High-Level Architecture

The application is a **Django monolith** that serves both the HTML UI and a JSON REST API from a single process. There is no separate frontend build step or SPA framework — the entire UI is rendered server-side via Django templates. The API layer uses plain Django function-based views returning `JsonResponse` objects (no Django REST Framework).

```
┌───────────────────────────────────────────────────────┐
│                    Django Server                       │
│                                                       │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │  authors  │  │  entries  │  │  follows  │            │
│  │   app     │  │   app    │  │   app    │            │
│  └──────────┘  └──────────┘  └──────────┘            │
│  ┌──────────────┐  ┌──────────┐                      │
│  │ interactions  │  │  nodes   │                      │
│  │     app       │  │   app   │                      │
│  └──────────────┘  └──────────┘                      │
│                                                       │
│  ┌─────────────────────────────────────────────┐     │
│  │           socialdistribution/               │     │
│  │     settings · urls · middleware · views     │     │
│  └─────────────────────────────────────────────┘     │
│                                                       │
│  ┌─────────────────────────────────────────────┐     │
│  │         templates/ (base.html, etc.)         │     │
│  └─────────────────────────────────────────────┘     │
└───────────────────────────────────────────────────────┘
         │                              │
         ▼                              ▼
   ┌───────────┐                 ┌────────────────┐
   │ SQLite /  │                 │  Remote Nodes  │
   │ PostgreSQL│                 │  (HTTP Basic   │
   │   (DB)    │                 │   Auth inbox)  │
   └───────────┘                 └────────────────┘
```

Key architectural decisions:
- **Single server** (US-64): no separate frontend server; Django serves both HTML pages and JSON API.
- **Same-origin only** (US-66): CSP headers restrict the browser to only communicate with its own origin; cross-node communication happens server-to-server, never browser-to-remote-node.
- **Relational database** (US-62): all data stored in well-indexed relational tables (SQLite for dev, PostgreSQL for prod).
- **No arrays in DB fields** (US-63): JSON fields use validated flat objects only; `_validate_author_snapshot()` rejects any nested arrays.

---

## 2. Tech Stack

| Layer | Technology | Details |
|-------|-----------|---------|
| Backend framework | Django 6.x | Function-based views, Django templates |
| Database (dev) | SQLite | `db.sqlite3` with 20s busy timeout |
| Database (prod) | PostgreSQL | Activated when `DATABASE_URL` env var is set |
| HTTP server (prod) | Gunicorn | via `Procfile`: `web: gunicorn socialdistribution.wsgi:application` |
| Static files | WhiteNoise | `CompressedManifestStaticFilesStorage` |
| Auth | Django `contrib.auth` | Default `User` model, session-based auth |
| Markdown rendering | `markdown` + `bleach` | CommonMark → safe HTML with allowed-tag whitelist |
| Image handling | Pillow | Profile images and entry images stored as `BinaryField` |
| HTTP client | `requests` | For node-to-node outbound communication |
| Deployment | Heroku | SSL redirect, proxy header, `DYNO` env detection |

Python dependencies (from `requirements.txt`): Django, Pillow, Markdown, bleach, psycopg[binary], gunicorn, whitenoise, requests.

---

## 3. Project Structure

```
w26-socialdistribution-project-chartreuse/
├── manage.py                          # Django management entry point
├── Procfile                           # Heroku deployment configuration
├── requirements.txt                   # Python dependencies
├── db.sqlite3                         # Local development database
│
├── socialdistribution/                # Django project package
│   ├── settings.py                    # All configuration (DB, middleware, CSP, auth)
│   ├── urls.py                        # Root URL routing
│   ├── middleware.py                   # Custom SecurityHeadersMiddleware
│   ├── views.py                       # CSRF failure view
│   ├── wsgi.py / asgi.py              # WSGI/ASGI entry points
│
├── authors/                           # Author identity & profile management
│   ├── models.py                      # Author model
│   ├── views.py                       # API + web views for authors
│   ├── urls.py                        # API URL routes (/api/authors/...)
│   ├── web_urls.py                    # Web URL routes (/profile/, /authors/...)
│   ├── forms.py                       # AuthorProfileForm (edit profile)
│   ├── signals.py                     # Auto-create Author on User creation
│   ├── admin.py                       # AuthorAdmin with approve_authors action
│   ├── github_sync.py                 # GitHub Events API → Entry creation
│   ├── apps.py                        # AuthorsConfig with background sync thread
│   ├── templates/authors/             # profile.html, edit_profile.html, list.html
│   └── migrations/
│
├── entries/                           # Entries (posts) CRUD
│   ├── models.py                      # Entry model
│   ├── views.py                       # Web views (list, create, edit, delete, stream, detail)
│   ├── api_views.py                   # REST API views (JSON CRUD)
│   ├── urls.py                        # Web URL routes (/entries/...)
│   ├── api_urls.py                    # API URL routes (/api/authors/<id>/entries)
│   ├── forms.py                       # EntryForm (create/edit entry)
│   ├── admin.py                       # EntryAdmin
│   ├── templatetags/entry_extras.py   # |render_entry_content filter (Markdown → safe HTML)
│   ├── templates/entries/             # list.html, create.html, detail.html, stream.html
│   └── migrations/
│
├── follows/                           # Follow/friend system
│   ├── models.py                      # FollowRequest model + are_friends()
│   ├── views.py                       # API + web views for follow operations
│   ├── api_urls.py                    # API URL routes (/api/authors/<id>/followers/...)
│   ├── web_urls.py                    # Web URL routes (/follow/, /unfollow/, /follow-requests/)
│   ├── admin.py                       # FollowRequestAdmin
│   ├── templates/follows/             # follow_requests.html, follow_remote.html
│   └── migrations/
│
├── interactions/                      # Comments, likes, inbox
│   ├── models.py                      # Comment + Like models
│   ├── views.py                       # API views for comments, likes, liked/commented, inbox
│   ├── urls.py                        # API URL routes
│   ├── admin.py                       # Comment + Like admin registration
│   └── migrations/
│
├── nodes/                             # Cross-node federation
│   ├── models.py                      # RemoteNode model
│   ├── outbound.py                    # fan_out_entry, fan_out_delete, fan_out_unfollow
│   ├── http.py                        # post_to_inbox, get_remote_resource helpers
│   ├── services.py                    # authenticate_remote_node (Basic Auth validation)
│   ├── admin.py                       # RemoteNodeAdmin
│   └── migrations/
│
├── templates/                         # Project-level templates
│   ├── base.html                      # Base layout (nav, styles)
│   ├── registration/                  # login.html, register.html
│   └── errors/                        # csrf_failure.html
│
└── docs/                              # Documentation
    ├── api.md
    ├── testing.md
    ├── user-stories.md
    └── architecture.md                # ← This file
```

---

## 4. Data Models

### 4.1 Author (`authors/models.py`)

| Field | Type | Purpose |
|-------|------|---------|
| `id` | `UUIDField` (PK) | Stable unique identifier per author (US-01) |
| `user` | `OneToOneField(User)`, nullable | Links to Django User for local authors; `None` for remote proxy authors |
| `fqid` | `URLField`, unique | Fully-qualified URL identity (e.g. `https://node.com/api/authors/<uuid>`) (US-67) |
| `host` | `URLField` | The node's base URL |
| `display_name` | `CharField(100)` | Author's display name |
| `description` | `TextField` | Profile bio/description |
| `github` | `URLField` | GitHub profile URL for activity sync (US-04) |
| `profile_image_data` | `BinaryField` | Raw image bytes stored in DB (not filesystem) |
| `profile_image_name` | `CharField` | Original filename |
| `profile_image_content_type` | `CharField` | MIME type (e.g. `image/png`) |
| `page` | `URLField` | Public profile page URL |
| `created_at` / `updated_at` | `DateTimeField` | Timestamps |

**Key behaviors:**
- `save()` auto-populates `host`, `fqid`, and `page` from the `BASE_URL`/`NODE_BASE_URL` environment variable for local authors.
- `get_or_create_remote_author(author_data)` function upserts a proxy `Author` row for remote authors (identified by FQID, `user=None`).
- Profile images are stored as binary data in the database rather than on the filesystem, served via the `author_profile_image` view.
- DB indexes on `created_at` (descending) and `display_name` for efficient queries.

### 4.2 Entry (`entries/models.py`)

| Field | Type | Purpose |
|-------|------|---------|
| `id` | `BigAutoField` (PK) | Auto-incrementing integer ID |
| `author` | `ForeignKey(Author)` | The author who created this entry |
| `title` | `CharField(200)` | Entry title |
| `content` | `TextField` | Text/markdown content (empty for image entries) |
| `image_data` | `BinaryField` | Raw image bytes for image entries |
| `image_name` | `CharField` | Original image filename |
| `content_type` | `CharField` | One of: `text/plain`, `text/markdown`, `image/png`, `image/jpeg` |
| `visibility` | `CharField` | One of: `PUBLIC`, `UNLISTED`, `FRIENDS` |
| `published_at` | `DateTimeField` | Publication timestamp (used for ordering) |
| `is_deleted` | `BooleanField` | Soft-delete flag (US-65: stays in DB, removed from UI/API) |
| `fqid` | `URLField`, nullable, unique | Full URL ID for remote entries; `null` for local entries |
| `source_id` | `CharField`, nullable, unique | Deduplication key for GitHub-sourced entries (e.g. `github_12345`) |
| `created_at` / `updated_at` | `DateTimeField` | Timestamps |

**Key behaviors:**
- Default ordering: `-published_at`, `-created_at` (most recent first).
- Composite indexes for efficient stream queries: `(visibility, is_deleted, -published_at)` and `(author, is_deleted, -published_at)`.
- Images stored as `BinaryField` in DB, served via `entry_image` view with correct MIME type.

### 4.3 FollowRequest (`follows/models.py`)

| Field | Type | Purpose |
|-------|------|---------|
| `id` | `UUIDField` (PK) | Unique follow request ID |
| `actor` | `ForeignKey(Author)` | The author who is requesting to follow |
| `object` | `ForeignKey(Author)` | The author being followed |
| `status` | `CharField` | `PENDING`, `APPROVED`, or `DENIED` |
| `created_at` / `updated_at` | `DateTimeField` | Timestamps |

**Key behaviors:**
- `UniqueConstraint` on `(actor, object)` prevents duplicate follow requests.
- `are_friends(a, b)` helper: returns `True` only when both `a→b` and `b→a` follow requests are `APPROVED` (mutual follow = friendship).
- DB indexes on `(object, status)` and `(actor, status)` for efficient follow/friend lookups.

### 4.4 Comment (`interactions/models.py`)

| Field | Type | Purpose |
|-------|------|---------|
| `id` | `CharField(500)` (PK) | Full URL ID (FQID) of the comment |
| `author_data` | `JSONField` | Snapshot of the commenting author's profile data |
| `local_author` | `ForeignKey(Author)`, nullable | Links to local Author if commenter is local; `None` for remote |
| `comment` | `TextField` | Comment text |
| `contentType` | `CharField` | Content type (default `text/plain`) |
| `published` | `DateTimeField` | When the comment was created |
| `entry_fqid` | `CharField(500)` | FQID of the entry this comment belongs to |

**Key behaviors:**
- `author_data` is validated by `_validate_author_snapshot()` to be a flat JSON object with no nested arrays (US-63).
- `clean()` + `save()` enforce this validation on every save.
- Indexed on `(entry_fqid, -published)` for efficient per-entry comment listing.

### 4.5 Like (`interactions/models.py`)

| Field | Type | Purpose |
|-------|------|---------|
| `id` | `CharField(500)` (PK) | Full URL ID (FQID) of the like |
| `author_data` | `JSONField` | Snapshot of the liking author's profile data |
| `local_author` | `ForeignKey(Author)`, nullable | Links to local Author if liker is local |
| `published` | `DateTimeField` | When the like was created |
| `object_fqid` | `CharField(500)` | FQID of the liked object (entry or comment) |

**Key behaviors:**
- `UniqueConstraint` on `(local_author, object_fqid)` prevents double-liking by the same local user.
- Same JSON validation as Comment for `author_data`.

### 4.6 RemoteNode (`nodes/models.py`)

| Field | Type | Purpose |
|-------|------|---------|
| `display_name` | `CharField` | Human-friendly name for the remote node |
| `api_base_url` | `URLField`, unique | Base API URL (e.g. `https://node2.herokuapp.com/api/`) |
| `username` | `CharField` | HTTP Basic Auth username for this bilateral connection (must match the partner node's row for your node) |
| `password` | `CharField` | HTTP Basic Auth password (must match the partner node's row) |
| `is_active` | `BooleanField` | Toggle to enable/disable sharing with this node |
| `created_at` / `updated_at` | `DateTimeField` | Timestamps |

**Key behaviors:**
- `save()` normalizes `api_base_url` to always end with `/`.
- Used by `nodes/outbound.py` to resolve the remote node and by `nodes/http.py` to send Basic Auth `(username, password)` on outbound calls.

---

## 5. URL Routing

### 5.1 Root URL Configuration (`socialdistribution/urls.py`)

```
/admin/                         → Django Admin
/accounts/register/             → authors.views.register
/accounts/                      → django.contrib.auth.urls (login, logout, etc.)
/api/                           → includes all API routes (see below)
/                               → includes authors.web_urls, follows.web_urls
/entries/                       → includes entries.urls (web CRUD)
/stream/                        → entries.views.stream_page
```

### 5.2 API Routes (all prefixed with `/api/`)

**Authors** (`authors/urls.py`):
| Method | Path | View | Purpose |
|--------|------|------|---------|
| GET | `/api/health/` | `healthcheck` | Health check endpoint |
| GET | `/api/authors/` | `author_list` | Paginated author list |
| GET/PUT | `/api/authors/<uuid>/` | `author_detail` | Get or update author profile |
| POST | `/api/authors/<uuid>/github-sync/` | `api_github_sync` | Trigger GitHub sync |

**Entries** (`entries/api_urls.py`):
| Method | Path | View | Purpose |
|--------|------|------|---------|
| GET/POST | `/api/authors/<uuid>/entries` | `author_entries` | List or create entries |
| GET/PUT/DELETE | `/api/authors/<uuid>/entries/<int>` | `author_entry_detail` | Get, update, or delete entry |

**Interactions** (`interactions/urls.py`):
| Method | Path | View | Purpose |
|--------|------|------|---------|
| GET | `/api/authors/<uuid>/entries/<str>/comments` | `entry_comments` | List comments on entry |
| GET | `/api/authors/<uuid>/entries/<str>/comments/<str>/likes` | `comment_likes` | List likes on comment |
| GET/POST/DELETE | `/api/authors/<uuid>/entries/<str>/likes` | `entry_likes` | List/create/delete likes on entry |
| GET/POST | `/api/authors/<uuid>/commented` | `commented_collection` | List/create comments by author |
| GET | `/api/authors/<uuid>/commented/<str>` | `commented_detail` | Get specific comment |
| GET | `/api/authors/<uuid>/liked` | `liked_collection` | List items liked by author |
| GET | `/api/authors/<uuid>/liked/<str>` | `liked_detail` | Get specific like |
| POST | `/api/authors/<uuid>/inbox` | `inbox` | Remote node inbox (accepts entries, comments, likes, follows, unfollows) |

**Follows** (`follows/api_urls.py`):
| Method | Path | View | Purpose |
|--------|------|------|---------|
| GET | `/api/authors/<uuid>/followers/` | `followers_list` | List author's followers |
| GET | `/api/authors/<uuid>/followers/<uuid>/` | `check_follower` | Check if specific author is a follower |
| GET | `/api/authors/<uuid>/following/` | `following_list` | List authors this author follows |
| GET | `/api/authors/<uuid>/friends/` | `friends_list` | List mutual friends |
| POST/DELETE | `/api/authors/<uuid>/follow/` | `follow_action` | Send follow request / unfollow |
| GET | `/api/follow-requests/` | `follow_requests_list` | List pending incoming follow requests |
| PUT | `/api/follow-requests/<uuid>/` | `follow_request_detail` | Approve or deny a follow request |

### 5.3 Web Routes (HTML pages)

**Authors** (`authors/web_urls.py`):
| Path | View | Purpose |
|------|------|---------|
| `/profile/` | `my_profile_page` | Redirect to current user's profile |
| `/profile/edit/` | `edit_profile_page` | Edit profile form |
| `/profile/sync-github/` | `sync_github_view` | Trigger GitHub sync (POST) |
| `/authors/` | `author_list_page` | Browse all authors |
| `/authors/<uuid>/image/` | `author_profile_image` | Serve profile image binary |
| `/authors/<uuid>/` | `author_profile_page` | View author profile |

**Entries** (`entries/urls.py`):
| Path | View | Purpose |
|------|------|---------|
| `/entries/` | `entry_list` | List current user's entries |
| `/entries/new/` | `entry_create` | Create new entry form |
| `/entries/<int>/` | `entry_detail` | View single entry |
| `/entries/<int>/image/` | `entry_image` | Serve entry image binary |
| `/entries/<int>/edit/` | `entry_edit` | Edit entry form |
| `/entries/<int>/delete/` | `entry_delete` | Delete entry (POST) |

**Follows** (`follows/web_urls.py`):
| Path | View | Purpose |
|------|------|---------|
| `/follow/<uuid>/` | `follow_web_create` | Send follow request (POST) |
| `/unfollow/<uuid>/` | `follow_web_delete` | Unfollow (POST) |
| `/follow-requests/` | `follow_requests_page` | View/manage incoming follow requests |
| `/follow-requests/<uuid>/approve/` | `follow_request_approve` | Approve request (POST) |
| `/follow-requests/<uuid>/deny/` | `follow_request_deny` | Deny request (POST) |
| `/follow-remote/` | `follow_remote` | Follow a remote author by URL |

---

## 6. Authentication & Authorization

### 6.1 End-User Authentication

- Standard Django `User` model with `SessionMiddleware` and `AuthenticationMiddleware`.
- Views that require login are decorated with `@login_required`, which redirects unauthenticated users to `/accounts/login/` (`LOGIN_URL`).
- After login, users are redirected to `/entries/` (`LOGIN_REDIRECT_URL`).

### 6.2 Registration & Approval Flow

1. User visits `/accounts/register/` and submits a `UserCreationForm`.
2. The view creates the `User` with `is_active=False` — the account exists but cannot log in.
3. A `post_save` signal on the `User` model automatically creates a corresponding `Author` row (`authors/signals.py`).
4. A node admin uses Django Admin → Authors → selects the pending author → runs the **"Approve selected authors"** admin action, which sets `is_active=True` on the linked User.

### 6.3 API Authentication

- **Session auth**: Most API views check `request.user.is_authenticated` for local operations.
- **Ownership checks**: Mutation endpoints (PUT on author, POST/PUT/DELETE on entries) verify that `request.user` owns the target resource.
- **CSRF exemption**: API views that may receive cross-origin requests (e.g., from remote nodes) are decorated with `@csrf_exempt`.

### 6.4 Node-to-Node (Inbox) Authentication

- The `inbox` view (`interactions/views.py`) uses HTTP Basic Auth via the `_basic_auth_user()` helper.
- The helper extracts and decodes the `Authorization: Basic <base64>` header.
- It calls `authenticate_remote_node()` (`nodes/services.py`), which matches **both** Basic Auth `username` and `password` against `RemoteNode.username` / `RemoteNode.password` where `is_active=True`. Outbound `post_to_inbox` / `get_remote_resource` use the same pair from the matching `RemoteNode` row for that partner host.

---

## 7. Cross-Node Federation

### 7.1 Outbound Communication (`nodes/outbound.py`)

Payload shapes align with the project API examples (`type`, full-URL `id`s, nested `author` objects with `type: "author"`, ISO 8601 `published` where applicable, and `web` on entries). Entry fan-out includes `web` (HTML page URL) alongside `id`, `title`, `description`, `contentType`, `content`, `visibility`, `published`, and `author`.

When a local author creates, edits, or deletes an entry, the system "fans out" the change to all eligible remote followers:

1. **`fan_out_entry(entry)`**: Called after entry create/edit.
   - `_remote_recipients(entry)` finds all remote authors (those with `user=None`) who have an approved follow on the entry's author.
   - For `FRIENDS` visibility, further filters to only mutual follows.
   - `_build_entry_payload(entry)` constructs the JSON payload including base64-encoded image data for image entries (US-37).
   - For each recipient, `_node_for_author(recipient)` looks up the `RemoteNode` row for that host.
   - `post_to_inbox(node, recipient.fqid, payload)` POSTs the JSON to `{recipient_fqid}/inbox` with HTTP Basic Auth `node.username` / `node.password`.

2. **`fan_out_delete(entry)`**: Same as above but sets `visibility: "DELETED"` in the payload.

3. **`fan_out_unfollow(actor, remote_object)`**: Sends an `unfollow` type payload to the remote author's inbox.

4. **`fan_out_comment(comment)`** / **`fan_out_like(like)`** / **`fan_out_unlike(like)`**:
   - When the **entry owner is remote** (`Author.user` is null): POST the comment, like, or unlike payload to that author's inbox (same routing as before; likes on comments still resolve the entry owner via the comment's `entry_fqid`).
   - When the **entry owner is local**: resolve the `Entry` from the canonical entry FQID and fan out to the same **`_remote_recipients(entry)`** as `fan_out_entry`, so remote followers who received the entry also receive comments/likes/unlikes on it.
   - **`fan_out_unlike`** runs before the local `Like` row is deleted (DELETE on the likes API). Payload type is `unlike` with the like `id`, `author`, and `object` FQIDs.

Entry detail and API JSON use **`Entry.fqid` when set** (replicated remote entries) so the UI and clients use the canonical entry URL from the origin node, not `{author.fqid}/entries/{local_db_id}`.

Interactions views also resolve **remote** inbox-copied entries by FQID suffix (`_resolve_entry`, `_entry_fqid_for_path`, `_comment_fqid_for_path`) so comments, likes, and comment-like counts use the canonical entry/comment FQIDs.

### 7.2 Inbound Communication (`interactions/views.py: inbox`)

The `POST /api/authors/<uuid>/inbox` endpoint accepts payloads of different types:

| Type | Action |
|------|--------|
| `comment` / `Comment` | Upserts a `Comment` row with `local_author=None`. Uses `published` from the payload when present |
| `like` / `Like` | Upserts a `Like` row with `local_author=None`. Uses `published` from the payload when present. Before insert, deletes any existing inbox-received likes with the same `author.id` and `object` (dedupes re-likes after unlike / new like id) |
| `unlike` / `Unlike` | Deletes the `Like` row with the given `id` (node-to-node removal) |
| `entry` / `Entry` | Upserts an `Entry` row linked to a remote proxy author; handles `visibility=DELETED` as soft-delete; decodes base64 images |
| `follow` / `Follow` | Creates/resets a `FollowRequest` with `status=PENDING` from the remote actor to the local author |
| `unfollow` / `Unfollow` | Deletes the `FollowRequest` from the remote actor to the local author |

### 7.3 HTTP Helpers (`nodes/http.py`)

- **`post_to_inbox(remote_node, author_fqid, payload)`**: POSTs JSON to `{author_fqid}/inbox` using Basic Auth `remote_node.username` and `remote_node.password`. Retries once on connection error (handles Heroku cold-starts). 10-second timeout.
- **`get_remote_resource(remote_node, url)`**: GETs a JSON resource from a remote node with the node's credentials. Used by `follow_remote` to fetch a remote author's profile.

---

## 8. User Story Implementations

### Identity & Profiles (US-01 to US-07)

#### US-01: Consistent identity per node with predictable URLs

**Requirement**: As an author, I want a consistent identity per node, so that URLs to me/my entries are predictable and don't stop working.

**Implementation**:
- The `Author` model uses a `UUIDField` as its primary key (`id = models.UUIDField(primary_key=True, default=uuid.uuid4)`). This UUID is generated once at creation and never changes.
- The `fqid` field stores the fully-qualified URL identity (e.g. `https://node.com/api/authors/550e8400-...`). It is auto-populated in `Author.save()` using the `BASE_URL` or `NODE_BASE_URL` environment variable.
- All API URLs incorporate this UUID: `/api/authors/<uuid>/`, `/api/authors/<uuid>/entries`, etc.
- The `page` field stores the public profile URL, also auto-populated from the base URL.
- Entry URLs are deterministic: `/api/authors/<uuid>/entries/<int>` where the entry ID is a `BigAutoField`.

**Key files**: `authors/models.py` (lines 9-10, 45-49, 76-100), `authors/urls.py`.

---

#### US-02: Host multiple authors on one node

**Requirement**: As a node admin, I want to host multiple authors on my node.

**Implementation**:
- The `Author` model has a `OneToOneField` to Django's `User` model. Each registered user gets exactly one Author profile.
- The `post_save` signal in `authors/signals.py` automatically creates an `Author` row whenever a new `User` is created:

```python
@receiver(post_save, sender=get_user_model())
def create_author_for_new_user(sender, instance, created, **kwargs):
    if not created:
        return
    Author.objects.get_or_create(user=instance, defaults={"display_name": instance.username})
```

- The `author_list` API view returns all authors, and `author_list_page` renders them in HTML — both handle any number of authors.
- Registration at `/accounts/register/` allows new users to sign up, subject to admin approval (US-54).

**Key files**: `authors/models.py` (line 11-17), `authors/signals.py`, `authors/views.py` (lines 198-226).

---

#### US-03: Public profile page

**Requirement**: As an author, I want a public page with my profile information.

**Implementation**:
- `author_profile_page` view (`authors/views.py`) renders the `authors/profile.html` template at `/authors/<uuid>/`.
- The view fetches the `Author` object and passes context including:
  - `can_edit`: whether the viewer is the profile owner
  - `can_follow` / `can_unfollow` / `request_pending` / `is_friend`: relationship status
  - `friends`, `followers`, `following`: relationship lists (friends = intersection of followers and following)
  - `public_entries`: the author's public, non-deleted entries ordered by most recent (US-05)
- The profile page is public — no `@login_required` decorator, so anyone can view it.
- Profile image is served via `/authors/<uuid>/image/` (`author_profile_image` view) which reads `profile_image_data` from the `Author` model and returns it with the correct `Content-Type` header.

**Key files**: `authors/views.py` (lines 82-152), `authors/web_urls.py`, `authors/templates/authors/profile.html`.

---

#### US-04: Automatic GitHub activity entries

**Requirement**: As an author, I want my new public GitHub activity to be automatically turned into public entries.

**Implementation**: Two mechanisms work together:

1. **Manual sync** (web + API):
   - Web: `POST /profile/sync-github/` (`sync_github_view`) — button on profile page.
   - API: `POST /api/authors/<uuid>/github-sync/` (`api_github_sync`) — REST endpoint.
   - Both call `sync_author_github(author)` from `authors/github_sync.py`.

2. **Automatic background sync** (`authors/apps.py`):
   - `AuthorsConfig.ready()` starts a daemon thread (`_run_sync_loop`) when `runserver` is running.
   - The thread calls `_sync_all_authors()` on startup and then every `GITHUB_SYNC_INTERVAL_SECONDS` (default 15 minutes).
   - `_sync_all_authors()` iterates over all authors with a GitHub URL set and calls `sync_author_github()` for each.

3. **Sync logic** (`authors/github_sync.py`):
   - `extract_github_username()` parses the GitHub URL from the author's profile to extract the username.
   - `fetch_public_events(username)` calls `GET https://api.github.com/users/{username}/events/public?per_page=30`.
   - For each event, `_describe_event(event)` maps the GitHub event type to a `(title, content)` tuple. Supported event types: `PushEvent`, `CreateEvent`, `IssuesEvent`, `IssueCommentEvent`, `PullRequestEvent`, `WatchEvent`, `ForkEvent`.
   - Each event creates an `Entry` with `content_type="text/markdown"`, `visibility="PUBLIC"`, and a `source_id` of `"github_{event_id}"`.
   - The `source_id` field has a unique constraint — if an entry with that `source_id` already exists, it is skipped (deduplication).

**Key files**: `authors/github_sync.py`, `authors/apps.py` (lines 18-68), `authors/views.py` (lines 230-273), `entries/models.py` (line 43).

---

#### US-05: Profile page shows public entries

**Requirement**: As an author, I want my profile page to show my public entries (most recent first).

**Implementation**:
- In `author_profile_page` (`authors/views.py`), the view queries:

```python
public_entries = Entry.objects.filter(
    author=author, visibility="PUBLIC", is_deleted=False
).order_by("-published_at", "-created_at")[:20]
```

- This filters to only PUBLIC, non-deleted entries, orders by most recent first, and limits to 20.
- The entries are passed to the `authors/profile.html` template for rendering.

**Key files**: `authors/views.py` (lines 132-135).

---

#### US-06: Edit profile (name, description, picture, GitHub)

**Requirement**: As an author, I want to be able to edit my profile: name, description, picture, and GitHub.

**Implementation**:

1. **Web form** (`/profile/edit/`):
   - `edit_profile_page` view renders `AuthorProfileForm` which has fields: `display_name`, `description`, `github`, and `profile_image` (file upload).
   - On POST, the form validates and saves. If a new profile image is uploaded, `set_profile_image_from_upload()` reads the file bytes into `profile_image_data`, stores the filename and content type.

2. **API** (`PUT /api/authors/<uuid>/`):
   - `author_detail` view accepts a JSON body with any combination of `displayName`, `github`, `profileImage`, `description`.
   - Validates that `displayName` is non-empty and max 100 chars.
   - Setting `profileImage` to falsy clears the image via `clear_profile_image()`.

**Key files**: `authors/views.py` (lines 42-78, 161-176), `authors/forms.py`, `authors/models.py` (lines 55-74).

---

#### US-07: Web-browser profile management

**Requirement**: As an author, I want to use my web browser to manage my profile.

**Implementation**:
- The entire profile management flow is accessible through HTML pages:
  - `/profile/` → redirects to `/authors/<uuid>/` (the logged-in user's profile)
  - `/profile/edit/` → renders `edit_profile.html` with the `AuthorProfileForm`
  - `/profile/sync-github/` → triggers GitHub sync and redirects back to profile
- All views use `@login_required` to ensure only authenticated users can manage their own profile.
- Django's `messages` framework provides feedback (e.g. "Synced 3 new GitHub events").

**Key files**: `authors/views.py` (lines 155-176), `authors/web_urls.py`, `authors/templates/authors/edit_profile.html`.

---

### Entries / Posts (US-08 to US-19)

#### US-08: Make entries to share thoughts and pictures

**Requirement**: As an author, I want to make entries, so I can share my thoughts and pictures with other local authors.

**Implementation**:

1. **Web** (`/entries/new/`):
   - `entry_create` view renders `EntryForm` (fields: `title`, `content`, `content_type`, `visibility`, `image` file upload).
   - On POST: validates form, sets `entry.author` to current user's Author, handles image upload via `set_image_from_upload()`, saves entry, then calls `fan_out_entry(entry)` to notify remote followers.

2. **API** (`POST /api/authors/<uuid>/entries`):
   - `author_entries` view accepts JSON or multipart/form-data.
   - Validates title, content type, visibility; creates the `Entry` row.
   - For image entries, reads file bytes into `image_data`/`image_name`.
   - Calls `fan_out_entry()` after creation.

**Key files**: `entries/views.py` (lines 67-98), `entries/api_views.py` (lines 117-178), `entries/forms.py`.

---

#### US-09: Send entries to remote followers

**Requirement**: As an author, I want my node to send my entries to my remote followers and friends.

**Implementation**:
- After every entry create, edit, or delete, the view calls `fan_out_entry(entry)` or `fan_out_delete(entry)` from `nodes/outbound.py`.
- `_remote_recipients(entry)` queries `FollowRequest` rows where:
  - `object=entry.author` (followers of this author)
  - `status=APPROVED`
  - `actor__user__isnull=True` (remote authors only — local authors don't need inbox delivery)
- For each remote recipient, the system looks up the corresponding `RemoteNode` (`username` / `password`), then POSTs the entry payload to `{recipient.fqid}/inbox`.
- The payload includes author data, entry metadata, content, and base64-encoded images.

**Key files**: `nodes/outbound.py` (lines 61-108), `nodes/http.py` (lines 8-42).

---

#### US-10: Edit entries locally

**Requirement**: As an author, I want to edit my entries locally.

**Implementation**:

1. **Web** (`/entries/<int>/edit/`):
   - `entry_edit` view loads the entry (verifying ownership via `_get_owned_entry(author, entry_id)` which checks `author=author` and `is_deleted=False`).
   - Renders `EntryForm` pre-filled with existing data.
   - On POST: validates, handles image upload/removal, saves, then fans out the updated entry.

2. **API** (`PUT /api/authors/<uuid>/entries/<int>`):
   - `author_entry_detail` view accepts JSON body.
   - Checks auth + ownership, validates data, updates fields, saves, fans out.

**Key files**: `entries/views.py` (lines 101-136), `entries/api_views.py` (lines 181-217).

---

#### US-11: Re-send edited entries to original recipients

**Requirement**: As an author, I want my node to re-send entries I've edited.

**Implementation**:
- Both `entry_edit` (web) and `author_entry_detail` (API PUT) call `fan_out_entry(updated)` after saving edits.
- `fan_out_entry` finds the same set of remote recipients and POSTs the updated payload.
- On the receiving end, the remote node's inbox handler uses `Entry.objects.update_or_create(fqid=...)` which updates the existing row if a matching `fqid` already exists, ensuring the remote copy reflects the latest version.

**Key files**: `entries/views.py` (lines 126-128), `entries/api_views.py` (lines 214-217), `interactions/views.py` (lines 541-554).

---

#### US-12: CommonMark entries

**Requirement**: As an author, entries I make can be in CommonMark.

**Implementation**:
- The `Entry.content_type` field includes `text/markdown` as a choice.
- The `render_entry_content` template filter (`entries/templatetags/entry_extras.py`) converts Markdown to safe HTML:

```python
if entry.content_type == "text/markdown":
    html = markdown.markdown(content, extensions=["extra", "sane_lists"])
    safe_html = bleach.clean(html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES, strip=True)
    return mark_safe(safe_html)
```

- The `markdown` library with `extra` and `sane_lists` extensions processes CommonMark syntax.
- `bleach.clean()` sanitizes the output against XSS by allowing only specific tags (p, br, strong, em, ul, ol, li, blockquote, code, pre, a, h1-h3, img) and attributes (href, title, target, rel for links; src, alt, title for images).

**Key files**: `entries/templatetags/entry_extras.py`, `entries/models.py` (line 10).

---

#### US-13: Plain text entries

**Requirement**: As an author, entries I make can be in simple plain text.

**Implementation**:
- `text/plain` is the default `content_type` for entries.
- In the `render_entry_content` filter, plain text entries are processed as:

```python
escaped_text = bleach.clean(content, tags=[], strip=True)
return mark_safe(escaped_text.replace("\n", "<br>"))
```

- All HTML tags are stripped (empty allowed-tag list), and newlines are converted to `<br>` for proper rendering.

**Key files**: `entries/templatetags/entry_extras.py` (lines 48-49), `entries/models.py` (line 9).

---

#### US-14: Image entries

**Requirement**: As an author, entries I create can be images.

**Implementation**:
- The `content_type` field supports `image/png` and `image/jpeg`.
- Image data is stored in the `image_data` `BinaryField` (not the filesystem).
- The `EntryForm` includes an `image` FileField. Validation ensures:
  - Image entries must have an image file uploaded and no text content.
  - Text/markdown entries cannot have image files attached.
- The `entry_image` view (`/entries/<int>/image/`) serves the binary data with the correct MIME type.
- Image entries from remote nodes arrive as base64-encoded data in the entry payload and are decoded by the inbox handler.

**Key files**: `entries/models.py` (lines 24-25, 62-74), `entries/views.py` (lines 234-247), `entries/forms.py`, `entries/api_views.py` (lines 91-113).

---

#### US-15: CommonMark entries can link to images

**Requirement**: As an author, entries I create that are in CommonMark can link to images.

**Implementation**:
- The `ALLOWED_TAGS` list in `entry_extras.py` includes `"img"`, and `ALLOWED_ATTRIBUTES` permits `src`, `alt`, `title` on `<img>` tags.
- This means CommonMark image syntax `![alt text](url)` is rendered as `<img>` tags and not stripped by bleach.
- Node-hosted images (served under `/entries/<int>/image/` or `/authors/<uuid>/image/`) work as image URLs in markdown content.

**Key files**: `entries/templatetags/entry_extras.py` (lines 23-29).

---

#### US-16: Delete own entries locally

**Requirement**: As an author, I want to delete my own entries locally.

**Implementation**:

1. **Web** (`POST /entries/<int>/delete/`):
   - `entry_delete` view verifies ownership (`_get_owned_entry`), sets `entry.is_deleted = True`, saves.
   - Includes retry logic (up to 3 attempts with 200ms delays) to handle transient SQLite locking.
   - After soft-delete, calls `fan_out_delete(entry)` to notify remote nodes.

2. **API** (`DELETE /api/authors/<uuid>/entries/<int>`):
   - `author_entry_detail` sets `is_deleted=True`, saves with `update_fields=["is_deleted"]`, calls `fan_out_delete()`.

- Deletion is a **soft delete**: the `is_deleted` flag is set to `True`, but the row remains in the database (US-65).

**Key files**: `entries/views.py` (lines 139-165), `entries/api_views.py` (lines 219-230).

---

#### US-17: Re-send deleted entries to original recipients

**Requirement**: As an author, I want my node to re-send entries I've deleted to everyone they were already sent.

**Implementation**:
- Both delete paths call `fan_out_delete(entry)` from `nodes/outbound.py`.
- `fan_out_delete` builds the entry payload with `override_visibility="DELETED"` and POSTs it to each remote follower's inbox.
- The receiving inbox handler checks for `visibility == "DELETED"` and runs `Entry.objects.filter(fqid=...).update(is_deleted=True)` to soft-delete the remote copy.

**Key files**: `nodes/outbound.py` (lines 110-119), `interactions/views.py` (lines 515-517).

---

#### US-18: Web-browser entry management

**Requirement**: As an author, I want to use my web browser to manage/author my entries.

**Implementation**:
- Full web UI for entry CRUD:
  - `/entries/` — list all your entries
  - `/entries/new/` — create form with title, content, content type selector, visibility selector, image upload
  - `/entries/<int>/edit/` — edit form pre-filled with existing data
  - `/entries/<int>/delete/` — POST to soft-delete
  - `/entries/<int>/` — detail page with sharing link
- All views use `@login_required` and verify ownership for mutations.
- Templates extend `base.html` for consistent layout and navigation.

**Key files**: `entries/views.py`, `entries/urls.py`, `entries/templates/entries/`.

---

#### US-19: Other authors cannot modify my entries

**Requirement**: As an author, other authors cannot modify my entries.

**Implementation**:
- **Web views**: `_get_owned_entry(author, entry_id)` is used by `entry_edit` and `entry_delete`. It filters by `author=author` — if the requesting user doesn't own the entry, a 404 is raised.
- **API views**: `author_entry_detail` checks `requester_author.id != author.id` for PUT and DELETE methods, returning 403 Forbidden if the requester is not the owner.
- **API create**: `author_entries` (POST) checks `requester_author.id != author.id` and returns 403 if someone tries to create entries under another author's ID.

**Key files**: `entries/views.py` (lines 22-28), `entries/api_views.py` (lines 140-141, 194-196, 222-223).

---

### Stream (US-20 to US-25)

#### US-20: Stream page showing all relevant entries

**Requirement**: As an author, I want a "stream" which shows all the entries I should know about.

**Implementation**:
- The `stream_page` view (`entries/views.py`) at `/stream/` composes four querysets and unions them:

```python
entries = (
    public_entries | own_entries | following_entries | friends_entries
).select_related("author").distinct().order_by("-published_at", "-created_at")
```

1. `public_entries`: All PUBLIC, non-deleted entries from anyone.
2. `own_entries`: All non-deleted entries by the current author (any visibility).
3. `following_entries`: UNLISTED entries from authors the current user follows.
4. `friends_entries`: FRIENDS entries from mutual friends.

- This single query covers US-20 through US-25 and US-29 through US-31.

**Key files**: `entries/views.py` (lines 168-213).

---

#### US-21: Stream shows all public entries on the node

**Requirement**: As an author, I want my stream page to show me all the public entries my node knows about.

**Implementation**:
- The stream query includes `public_entries = Entry.objects.filter(visibility="PUBLIC", is_deleted=False)` which returns ALL public entries from ALL authors (both local and remote proxy authors whose entries arrived via inbox).

**Key files**: `entries/views.py` (lines 171-174).

---

#### US-22: Stream shows unlisted and friends-only entries from followed authors

**Requirement**: As an author, I want my stream page to show me all the unlisted and friends-only entries of all the authors I follow.

**Implementation**:
- The stream view computes:
  - `following_ids`: all author IDs the current user follows (approved follow requests where current user is actor).
  - `follower_ids`: all author IDs that follow the current user.
  - `friends_ids`: intersection of `following_ids` and `follower_ids`.
- `following_entries`: UNLISTED entries from `following_ids`.
- `friends_entries`: FRIENDS entries from `friends_ids` (mutual follows only).
- These are unioned with public and own entries.

**Key files**: `entries/views.py` (lines 183-205).

---

#### US-23: Stream shows most recent version of edited entries

**Requirement**: As an author, I want my stream page to show me the most recent version of an entry if it has been edited.

**Implementation**:
- When an entry is edited, its content is updated in-place on the same `Entry` row (same primary key). The `updated_at` auto-timestamp records when it was last modified.
- For remote entries, edits arrive via inbox and use `update_or_create(fqid=...)` which updates the existing row.
- Since the stream queries the `Entry` table directly, it always retrieves the current (most recent) state of each entry.

**Key files**: `entries/models.py` (line 41), `interactions/views.py` (lines 541-554).

---

#### US-24: Stream does not show deleted entries

**Requirement**: As an author, I want my stream page to not show me entries that have been deleted.

**Implementation**:
- Every queryset in `stream_page` includes `is_deleted=False` as a filter condition.
- `public_entries`: `Entry.objects.filter(visibility="PUBLIC", is_deleted=False)`
- `own_entries`: `Entry.objects.filter(author=author, is_deleted=False)`
- `following_entries`: `Entry.objects.filter(..., is_deleted=False)`
- `friends_entries`: `Entry.objects.filter(..., is_deleted=False)`

**Key files**: `entries/views.py` (lines 171-205).

---

#### US-25: Stream sorted most recent first

**Requirement**: As an author, I want my "stream" page to be sorted with the most recent entries first.

**Implementation**:
- The final union queryset is ordered by `.order_by("-published_at", "-created_at")` — descending by publication date, then creation date as tiebreaker.
- This matches the `Entry.Meta.ordering` default.

**Key files**: `entries/views.py` (line 211).

---

### Visibility (US-26 to US-35)

#### US-26: Public entries

**Requirement**: As an author, I want to be able to make my entries "public."

**Implementation**:
- The `Entry.visibility` field supports `"PUBLIC"` as a choice.
- The `EntryForm` and API both accept `visibility` as a field.
- Public entries appear in everyone's stream and are accessible to anyone via their URL.

**Key files**: `entries/models.py` (lines 14-18, 31-35).

---

#### US-27: Unlisted entries

**Requirement**: As an author, I want to be able to make my entries "unlisted."

**Implementation**:
- `"UNLISTED"` is a visibility choice on the `Entry` model.
- Unlisted entries appear in the stream of followers (those with approved follow requests) and are accessible to anyone with a direct link (the `_can_view_entry` function returns `True` for both PUBLIC and UNLISTED visibility regardless of who is viewing).

**Key files**: `entries/models.py` (line 17), `entries/views.py` (lines 31-38), `entries/api_views.py` (lines 60-69).

---

#### US-28: Friends-only entries

**Requirement**: As an author, I want to be able to make my entries "friends-only."

**Implementation**:
- `"FRIENDS"` is a visibility choice on the `Entry` model.
- The `_can_view_entry` function checks: for `FRIENDS` visibility, the viewer must be the entry's author OR must be a friend (mutual follow) of the entry's author.
- In the stream, friends-only entries are only included in the `friends_entries` queryset, which is filtered to `author_id__in=friends_ids`.

**Key files**: `entries/models.py` (line 18), `entries/views.py` (lines 31-38, 200-205), `entries/api_views.py` (lines 60-69).

---

#### US-29: Friends see friends-only, unlisted, and public entries

**Requirement**: As an author, I want my friends to see my friends-only, unlisted, and public entries in their stream.

**Implementation**:
- Friends are mutual follows (both directions approved). The stream view computes `friends_ids` as the intersection of `following_ids` and `follower_ids`.
- `friends_entries` includes FRIENDS-visibility entries from friends.
- `following_entries` includes UNLISTED entries from all followed authors (friends are a subset of followed authors).
- `public_entries` includes all PUBLIC entries from everyone.
- The union `public_entries | own_entries | following_entries | friends_entries` ensures friends see all three visibility levels.

**Key files**: `entries/views.py` (lines 183-212).

---

#### US-30: Followers see unlisted and public entries

**Requirement**: As an author, I want anyone following me to see my unlisted and public entries in their stream.

**Implementation**:
- `following_entries` in the stream query filters for `visibility="UNLISTED"` from authors the current user follows.
- `public_entries` covers all PUBLIC entries regardless of follow status.
- The union ensures followers see both unlisted and public entries.

**Key files**: `entries/views.py` (lines 195-199).

---

#### US-31: Everyone sees public entries

**Requirement**: As an author, I want everyone to see my public entries in their stream.

**Implementation**:
- `public_entries = Entry.objects.filter(visibility="PUBLIC", is_deleted=False)` — no author filter, no relationship filter. Every logged-in user sees every public entry in their stream.

**Key files**: `entries/views.py` (lines 171-174).

---

#### US-32: Public and unlisted entries accessible via link

**Requirement**: As an author, I want everyone to be able to see my public and unlisted entries if they have a link.

**Implementation**:
- The `entry_detail` view at `/entries/<int>/` and the API `author_entry_detail` at `/api/authors/<uuid>/entries/<int>` both use `_can_view_entry`, which returns `True` for PUBLIC and UNLISTED entries regardless of who the viewer is (even unauthenticated users for the web view).
- No `@login_required` on `entry_detail`, so anyone with the URL can view public/unlisted entries.

**Key files**: `entries/views.py` (lines 31-38, 216-231), `entries/api_views.py` (lines 60-69, 187-190).

---

#### US-33: Non-friends cannot see friends-only entries

**Requirement**: As an author, I don't want anyone who isn't a friend to be able to see my friends-only entries and images.

**Implementation**:
- `_can_view_entry` for `FRIENDS` visibility:

```python
if entry.visibility == "FRIENDS":
    return bool(author and (entry.author_id == author.id or are_friends(author, entry.author)))
```

- Only the author themselves or mutual friends can view. Everyone else gets a 404.
- `entry_image` also calls `_can_view_entry` before serving image data, so images on friends-only entries are equally protected.

**Key files**: `entries/views.py` (lines 31-38, 240-246), `entries/api_views.py` (lines 60-69).

---

#### US-34: Only node admin can see deleted entries

**Requirement**: As an author, I don't want anyone except the node admin to see my deleted entries.

**Implementation**:
- `_can_view_entry` returns `False` immediately if `entry.is_deleted` is `True`.
- All stream queries filter `is_deleted=False`.
- All API queries for entries exclude deleted entries.
- The only place deleted entries are visible is Django Admin (`EntryAdmin` lists `is_deleted` in `list_display` and `list_filter`).

**Key files**: `entries/views.py` (lines 32-33), `entries/api_views.py` (lines 61-62), `entries/admin.py`.

---

#### US-35: Own entries always visible to author

**Requirement**: As an author, entries I create should always be visible to me until they are deleted.

**Implementation**:
- The `entry_list` view (`/entries/`) shows all non-deleted entries by the current author, regardless of visibility:

```python
entries = Entry.objects.filter(author=author, is_deleted=False)
```

- The stream includes `own_entries = Entry.objects.filter(author=author, is_deleted=False)` (all visibility levels).
- The `_can_view_entry` functions check `entry.author_id == requester_author.id` and return `True` for the owner, regardless of visibility setting.

**Key files**: `entries/views.py` (lines 58-63, 181), `entries/api_views.py` (lines 65-66).

---

### Sharing & Links (US-36 to US-38)

#### US-36: Get a shareable link to a public/unlisted entry

**Requirement**: As a reader, I can get a link to a public or unlisted entry.

**Implementation**:
- The `entry_detail` view constructs a full URL:

```python
entry_url = request.build_absolute_uri(reverse("entry-detail", args=[entry.pk]))
```

- This URL is passed to the `entries/detail.html` template and displayed as a shareable link.
- Since `entry_detail` has no `@login_required` and `_can_view_entry` allows PUBLIC/UNLISTED for any viewer, the link works for anyone.

**Key files**: `entries/views.py` (lines 222-231).

---

#### US-37: Push images to remote nodes

**Requirement**: As a node admin, I want to push images to users on other nodes.

**Implementation**:
- In `nodes/outbound.py`, `_build_entry_payload` handles image entries specially:

```python
if entry.image_data and entry.content_type in ("image/png", "image/jpeg"):
    content = base64.b64encode(entry.image_data).decode("ascii")
    content_type = f"{entry.content_type};base64"
```

- The image bytes are base64-encoded and included inline in the JSON payload's `content` field.
- The `contentType` is suffixed with `;base64` to signal encoding.
- On the receiving end, the inbox handler detects `;base64` in the content type, decodes the base64 content back to binary, and stores it in `image_data`:

```python
if ";base64" in content_type:
    base_type = content_type.replace(";base64", "")
    image_data = b64decode(content)
```

**Key files**: `nodes/outbound.py` (lines 43-47), `interactions/views.py` (lines 524-534).

---

#### US-38: Browse public entries of everyone

**Requirement**: As an author, I should be able to browse the public entries of everyone.

**Implementation**:
- The stream page (`/stream/`) includes `public_entries = Entry.objects.filter(visibility="PUBLIC", is_deleted=False)` which covers all public entries from all authors.
- Additionally, each author's profile page at `/authors/<uuid>/` shows their public entries.
- The `author_list_page` at `/authors/` lists all authors, allowing browsing to any profile.

**Key files**: `entries/views.py` (lines 168-213), `authors/views.py` (lines 82-152, 223-226).

---

### Follow System (US-39 to US-46)

#### US-39: Follow local authors

**Requirement**: As an author, I want to follow local authors.

**Implementation**:

1. **Web** (`POST /follow/<uuid>/`):
   - `follow_web_create` creates a `FollowRequest` with `status=PENDING`. If previously DENIED, resets to PENDING.
   - Redirects back to the author's profile page.

2. **API** (`POST /api/authors/<uuid>/follow/`):
   - `follow_action` creates/retrieves a `FollowRequest`:
     - If new: creates with PENDING status, returns 201.
     - If already APPROVED: returns 200 with "following".
     - If PENDING: returns 200 with "pending".
     - If DENIED: resets to PENDING, returns 201.
   - Prevents self-following.

- The profile page shows follow/unfollow buttons based on relationship state (`can_follow`, `can_unfollow`, `request_pending` context variables).

**Key files**: `follows/views.py` (lines 86-139, 197-214), `authors/views.py` (lines 94-111).

---

#### US-40: Follow remote authors

**Requirement**: As an author, I want to follow remote authors.

**Implementation**:
- The `follow_remote` view at `/follow-remote/` provides a form where users enter a remote author's API URL (e.g. `https://othernode.com/api/authors/<uuid>`).
- On POST:
  1. Parses the URL to derive the API base (splits on `/authors/`).
  2. Looks up a matching `RemoteNode` by `api_base_url`.
  3. Fetches the remote author's profile via `get_remote_resource(node, remote_url)`.
  4. Creates/updates a local proxy `Author` via `get_or_create_remote_author(author_data)`.
  5. Creates a `FollowRequest` with `status=APPROVED` immediately (per spec: "Just show them as followed!").
  6. Sends a `follow` payload to the remote node's inbox via `post_to_inbox()` to notify them.
- Error handling provides user-friendly messages if the node is not configured, unreachable, or returns an error.

**Key files**: `follows/views.py` (lines 329-406).

---

#### US-41: Approve or deny follow requests

**Requirement**: As an author, I want to be able to approve or deny other authors following me.

**Implementation**:

1. **Web** (`/follow-requests/`):
   - `follow_requests_page` lists all PENDING follow requests where the current user is the `object`.
   - Each request has "Approve" and "Deny" buttons.
   - `follow_request_approve` (POST) sets `status=APPROVED`.
   - `follow_request_deny` (POST) sets `status=DENIED`.

2. **API** (`PUT /api/follow-requests/<uuid>/`):
   - `follow_request_detail` accepts a JSON body with `{"status": "APPROVED"}` or `{"status": "DENIED"}`.
   - Verifies the current user is the follow request's target (`fr.object_id == current.id`).

**Key files**: `follows/views.py` (lines 142-194, 237-280).

---

#### US-42: Know about follow requests

**Requirement**: As an author, I want to know if I have "follow requests."

**Implementation**:
- **Web**: `/follow-requests/` page displays all pending incoming requests with the actor's profile info.
- **API**: `GET /api/follow-requests/` returns a JSON list of pending follow requests for the current user, including actor details and timestamps.
- The navigation bar in `base.html` can link to the follow requests page.

**Key files**: `follows/views.py` (lines 142-162, 237-254).

---

#### US-43: Unfollow authors

**Requirement**: As an author, I want to unfollow authors I am following.

**Implementation**:

1. **Web** (`POST /unfollow/<uuid>/`):
   - `follow_web_delete` deletes the `FollowRequest` where `actor=current_user`, `object=target`, `status=APPROVED`.
   - If the target is a remote author (`user_id is None`), calls `fan_out_unfollow(current, author)` to notify the remote node.

2. **API** (`DELETE /api/authors/<uuid>/follow/`):
   - `follow_action` (DELETE) finds and deletes the approved follow request.
   - Also fans out unfollow to remote nodes when applicable.

**Key files**: `follows/views.py` (lines 122-139, 217-233).

---

#### US-44: Mutual following = friends

**Requirement**: As an author, if I am following another author and they are following me, I want us to be considered friends.

**Implementation**:
- The `are_friends(author_a, author_b)` function in `follows/models.py` checks for mutual approved follows:

```python
def are_friends(author_a, author_b):
    return (
        FollowRequest.objects.filter(actor=author_a, object=author_b, status="APPROVED").exists()
        and FollowRequest.objects.filter(actor=author_b, object=author_a, status="APPROVED").exists()
    )
```

- This is used throughout the codebase:
  - Stream view: computes `friends_ids` as intersection of followers and following.
  - Entry visibility: `_can_view_entry` uses `are_friends()` for FRIENDS-visibility entries.
  - Profile page: `is_friend` context variable.
  - Comment filtering (US-51).

- The API provides `GET /api/authors/<uuid>/friends/` (`friends_list` view) which returns the intersection of followers and following.

**Key files**: `follows/models.py` (lines 56-67), `follows/views.py` (lines 282-308).

---

#### US-45: Unfriend by unfollowing

**Requirement**: As an author, I want to unfriend other authors by unfollowing them.

**Implementation**:
- Friendship is defined purely by mutual follows. When either side unfollows:
  - The `FollowRequest` is deleted (not just marked denied).
  - `are_friends()` immediately returns `False` since one direction no longer has an approved follow.
  - The unfollowed author can no longer see the unfollower's FRIENDS-only entries.
- No separate "unfriend" action is needed — unfollowing automatically breaks the friendship.

**Key files**: `follows/views.py` (lines 122-139, 217-233), `follows/models.py` (lines 56-67).

---

#### US-46: Node tracks followers, following, and friends

**Requirement**: As an author, my node will know about my followers, who I am following, and my friends.

**Implementation**:
- All relationship data is stored in the `FollowRequest` model.
- API endpoints expose this data:
  - `GET /api/authors/<uuid>/followers/` — paginated list of authors who follow this author.
  - `GET /api/authors/<uuid>/following/` — paginated list of authors this author follows.
  - `GET /api/authors/<uuid>/friends/` — paginated list of mutual friends.
  - `GET /api/authors/<uuid>/followers/<uuid>/` — check if a specific author is a follower.
- Profile page displays friends, followers, and following lists.

**Key files**: `follows/views.py` (lines 45-82, 282-327), `authors/views.py` (lines 113-130).

---

### Comments & Likes (US-47 to US-51)

#### US-47: Comment on entries

**Requirement**: As an author, I want to comment on entries that I can access.

**Implementation**:
- **API** (`POST /api/authors/<uuid>/commented`):
  - `commented_collection` view accepts JSON with `comment` text, `entry` (FQID of the entry), and optional `contentType`.
  - Generates a FQID for the comment: `{api_base}authors/{uuid}/commented/{uuid4}`.
  - Creates a `Comment` row with `author_data` (snapshot of the commenting author), `local_author` link, and `entry_fqid`.
  - Returns the serialized comment (201).

- **Reading comments** (`GET /api/authors/<uuid>/entries/<str>/comments`):
  - `entry_comments` view returns paginated comments for a specific entry, ordered by most recent first.
  - Checks that the requester can view the entry (via `_can_view_entry`).

**Key files**: `interactions/views.py` (lines 187-231, 234-286).

---

#### US-48: Like entries

**Requirement**: As an author, I want to like entries that I can access.

**Implementation**:
- **API** (`POST /api/authors/<uuid>/entries/<str>/likes`):
  - `entry_likes` view creates a `Like` row with `author_data`, `local_author`, and `object_fqid` set to the entry's FQID.
  - Generates FQID: `{api_base}authors/{uuid}/liked/{uuid4}`.
  - Idempotent: if the user has already liked this object, returns the existing like (200) instead of creating a duplicate.
  - Also supports DELETE to unlike.

- **Reading likes** (`GET /api/authors/<uuid>/entries/<str>/likes`):
  - Returns paginated likes on the entry, checking entry visibility first.

**Key files**: `interactions/views.py` (lines 339-411).

---

#### US-49: Like comments

**Requirement**: As an author, I want to like comments that I can access.

**Implementation**:
- Comment likes use the same `Like` model but with the `object_fqid` set to the comment's FQID instead of an entry's.
- **Reading** (`GET /api/authors/<uuid>/entries/<str>/comments/<str>/likes`):
  - `comment_likes` view returns likes where `object_fqid` matches the comment's FQID.
- Liking a comment works via `POST /api/authors/<uuid>/entries/<str>/likes` with the `object` field in the body set to the comment's FQID.

**Key files**: `interactions/views.py` (lines 302-336, 367-394).

---

#### US-50: See likes on public entries

**Requirement**: As an author, when someone sends me a public entry I want to see the likes.

**Implementation**:
- The `entry_likes` GET handler first resolves the entry and checks `_can_view_entry` — if the requester is allowed to view the entry, they can also see its likes.
- For public entries, `_can_view_entry` returns `True` for everyone, so likes are universally visible.
- The response includes a paginated list of Like objects with author data and timestamps.

**Key files**: `interactions/views.py` (lines 340-365).

---

#### US-51: Comments on friends-only entries visible only to friends

**Requirement**: As an author, comments on my friends-only entries are visible only to my friends and the comment's author.

**Implementation**:
- In `entry_comments`, when the entry has `visibility == "FRIENDS"`:

```python
if entry_obj.visibility == "FRIENDS":
    follower_ids = set(FollowRequest.objects.filter(
        object=entry_obj.author, status="APPROVED"
    ).values_list("actor_id", flat=True))
    following_ids = set(FollowRequest.objects.filter(
        actor=entry_obj.author, status="APPROVED"
    ).values_list("object_id", flat=True))
    allowed_ids = {entry_obj.author_id} | (follower_ids & following_ids)
    queryset = queryset.filter(local_author_id__in=allowed_ids)
```

- This computes the entry author's friends (mutual follows), adds the entry author themselves, and filters comments to only those from this allowed set.
- The entry-level access check (`_can_view_entry`) already prevents non-friends from seeing the entry at all.

**Key files**: `interactions/views.py` (lines 204-218).

---

### Node Administration (US-52 to US-67)

#### US-52: Host images on the node

**Requirement**: As a node admin, images can be hosted on my node.

**Implementation**:
- Images are stored as `BinaryField` data directly in the database (both `Author.profile_image_data` and `Entry.image_data`).
- Served via dedicated views:
  - `/authors/<uuid>/image/` → `author_profile_image` (returns binary with correct Content-Type)
  - `/entries/<int>/image/` → `entry_image` (returns binary with correct Content-Type)
- These URLs can be used in CommonMark image links (US-15).
- No filesystem storage or external CDN is needed.

**Key files**: `authors/views.py` (lines 277-286), `entries/views.py` (lines 234-247), `authors/models.py` (lines 28-30), `entries/models.py` (lines 24-25).

---

#### US-53: Admin can add, modify, delete authors

**Requirement**: As a node admin, I want to be able to add, modify, and delete authors.

**Implementation**:
- `AuthorAdmin` in `authors/admin.py` registers the `Author` model with Django Admin.
- `list_display`: display name, user, host, active status, creation date.
- `list_filter`: filter by active status.
- `search_fields`: search by display name, username, FQID.
- **Custom delete**: `delete_model` and `delete_queryset` override the default behavior to also delete the linked `User` object when an `Author` is removed, ensuring clean cascading.

**Key files**: `authors/admin.py`.

---

#### US-54: Sign-up requires admin approval

**Requirement**: As a node admin, I want to allow users to sign up but require my approval.

**Implementation**:
1. The `register` view creates the user with `user.is_active = False`:

```python
user = form.save(commit=False)
user.is_active = False
user.save()
```

2. Users with `is_active=False` cannot log in (Django's default `AuthenticationBackend` rejects inactive users).
3. The admin sees a "pending" message on the registration page.
4. In Django Admin, the `approve_authors` action sets `is_active=True` on selected authors:

```python
@admin.action(description="Approve selected authors (activate their accounts)")
def approve_authors(modeladmin, request, queryset):
    user_ids = list(queryset.values_list("user_id", flat=True))
    get_user_model().objects.filter(id__in=user_ids).update(is_active=True)
```

**Key files**: `authors/views.py` (lines 179-195), `authors/admin.py` (lines 8-11).

---

#### US-55: Connect to remote nodes by URL/username/password

**Requirement**: As a node admin, I want to connect to remote nodes by entering only the URL, username, and password.

**Implementation** (partial):
- The `RemoteNode` model stores `api_base_url`, bilateral `username` and `password`, and `is_active`. Admins on both nodes agree on the same username/password pair; each enters the other's API URL and those credentials on their row for that partner.
- `RemoteNodeAdmin` in Django Admin allows adding/editing these fields.
- No custom connection-test UI exists beyond the admin interface.

**Key files**: `nodes/models.py`, `nodes/admin.py`.

---

#### US-56: RESTful interface

**Requirement**: As a node admin, I want a RESTful interface for most operations.

**Implementation**:
- The entire `/api/` URL tree provides RESTful JSON endpoints:
  - Authors: GET (list/detail), PUT (update)
  - Entries: GET (list/detail), POST (create), PUT (update), DELETE (delete)
  - Comments: GET (list/detail), POST (create)
  - Likes: GET (list/detail), POST (create), DELETE (delete)
  - Follows: GET (list followers/following/friends), POST (follow), DELETE (unfollow), PUT (approve/deny)
  - Inbox: POST (receive remote payloads)
- All API responses are `JsonResponse` objects with appropriate HTTP status codes.
- Pagination is supported via `page` and `size` query parameters.

**Key files**: All `urls.py`, `api_views.py`, and view files under `/api/`.

---

#### US-57: Add nodes to share with

**Requirement**: As a node admin, I want to be able to add nodes to share with.

**Implementation**:
- `RemoteNode` entries are created via Django Admin.
- Admin fields: display name, API base URL, username, password, active toggle.
- Once a `RemoteNode` is added and `is_active=True`, the outbound fan-out system (`nodes/outbound.py`) will use it to push entries (and comments/likes on remote entries) to the appropriate remote inboxes.

**Key files**: `nodes/models.py`, `nodes/admin.py`.

---

#### US-58: Remove nodes and stop sharing

**Requirement**: As a node admin, I want to be able to remove nodes and stop sharing with them.

**Implementation** (partial):
- Admins can delete `RemoteNode` entries via Django Admin, or set `is_active=False` to disable without deleting.
- `_node_for_author()` in `outbound.py` filters by `is_active=True`, so disabled nodes are excluded from fan-out.

**Key files**: `nodes/models.py` (line 21), `nodes/outbound.py` (lines 84-95).

---

#### US-59: Prevent unauthenticated node connections

**Requirement**: As a node admin, I can prevent nodes from connecting if they don't have valid credentials.

**Implementation** (partial):
- The inbox endpoint requires HTTP Basic Auth. `_basic_auth_user()` validates `username` + `password` against active `RemoteNode` rows.
- If no valid credentials are provided, the inbox returns 401.

**Key files**: `interactions/views.py` (lines 127-153, 448-454).

---

#### US-60: HTTP Basic Auth for node-to-node connections

**Requirement**: As a node admin, node to node connections can be authenticated with HTTP Basic Auth.

**Implementation**:
- **Outbound**: `post_to_inbox()` / `get_remote_resource()` in `nodes/http.py` send `auth=(remote_node.username, remote_node.password)`.

```python
resp = requests.post(inbox_url, json=payload, auth=(username, password), timeout=10)
```

- **Inbound**: `_basic_auth_user()` decodes `Authorization: Basic` and `authenticate_remote_node()` matches **username and password** to an active `RemoteNode`.

**Key files**: `nodes/http.py` (lines 8-42), `interactions/views.py` (lines 127-153), `nodes/services.py`.

---

#### US-61: Disable node-to-node interfaces

**Requirement**: As a node admin, I can disable node-to-node interfaces for connections I no longer want.

**Implementation** (partial):
- The `RemoteNode.is_active` boolean field controls this.
- Setting `is_active=False` via Django Admin:
  - Prevents outbound fan-out to that node (`_node_for_author` filters `is_active=True`).
  - Prevents inbound authentication from that node's credentials (`authenticate_remote_node` filters `is_active=True`).

**Key files**: `nodes/models.py` (lines 19-21), `nodes/outbound.py` (line 92), `nodes/services.py` (line 10).

---

#### US-62: Well-indexed relational database

**Requirement**: As a node admin, I want everything stored in a well-indexed relational database.

**Implementation**:
- All data is stored in relational tables via Django's ORM.
- Explicit database indexes are defined on frequently queried fields:
  - `Author`: `(-created_at)`, `(display_name)`
  - `Entry`: `(visibility, is_deleted, -published_at)`, `(author, is_deleted, -published_at)`
  - `FollowRequest`: `(object, status)`, `(actor, status)`
  - `Comment`: `(entry_fqid, -published)`, `(local_author, -published)`
  - `Like`: `(object_fqid, -published)`, `(local_author, -published)`
- Development uses SQLite with a 20-second busy timeout; production uses PostgreSQL (when `DATABASE_URL` is set).

**Key files**: `authors/models.py` (lines 36-40), `entries/models.py` (lines 45-56), `follows/models.py` (lines 47-50), `interactions/models.py` (lines 35-41, 72-75), `socialdistribution/settings.py` (lines 121-150).

---

#### US-63: No arrays stored in database fields

**Requirement**: As a node admin, I don't want arrays to be stored in database fields.

**Implementation**:
- The `Comment` and `Like` models store `author_data` as a `JSONField`, but validation is enforced:

```python
def _contains_array(value):
    if isinstance(value, (list, tuple, set)):
        return True
    if isinstance(value, dict):
        return any(_contains_array(item) for item in value.values())
    return False

def _validate_author_snapshot(value):
    if not isinstance(value, dict):
        raise ValidationError("author_data must be a JSON object, not an array/value.")
    if _contains_array(value):
        raise ValidationError("author_data must not contain arrays at any depth.")
```

- `clean()` and `save()` on both models call `full_clean()` which triggers this validation, rejecting any data containing arrays at any nesting depth.

**Key files**: `interactions/models.py` (lines 1-18, 43-49, 77-83).

---

#### US-64: Single server (no separate frontend/backend)

**Requirement**: As a node admin, I don't want separate frontend and backend web servers.

**Implementation**:
- The project is a Django monolith. HTML templates are rendered server-side by the same Django process that serves the JSON API.
- No `package.json`, no Node.js build step, no SPA framework.
- Static files are served via WhiteNoise middleware directly from the Django process.
- A single `Procfile` entry: `web: gunicorn socialdistribution.wsgi:application`.

**Key files**: `Procfile`, `socialdistribution/settings.py` (lines 83-93, 177-188).

---

#### US-65: Deleted entries stay in database

**Requirement**: As a node admin, I want deleted entries to stay in the database and only be removed from the UI and API.

**Implementation**:
- Deletion is a soft delete: `entry.is_deleted = True` is set, but the row is never removed from the database.
- All UI queries filter `is_deleted=False`.
- All API queries check `is_deleted` and return 404 for deleted entries.
- Django Admin (`EntryAdmin`) shows `is_deleted` in `list_display` and `list_filter`, so admins can still see and filter deleted entries.

**Key files**: `entries/models.py` (line 37), `entries/views.py` (lines 32-33, 62, 146-147), `entries/api_views.py` (lines 61-62, 122, 197-198, 225-226), `entries/admin.py`.

---

#### US-66: UI only communicates with own web server

**Requirement**: As a node admin, I want my node's UI to only communicate with my node's web server.

**Implementation**:
- **Content Security Policy** is set in `settings.py` and enforced via `SecurityHeadersMiddleware`:

```
default-src 'self';
script-src 'self' 'unsafe-inline';
style-src 'self' 'unsafe-inline';
img-src 'self' data: https:;
connect-src 'self';
frame-ancestors 'none';
form-action 'self';
base-uri 'self'
```

- `connect-src 'self'` prevents JavaScript from making requests to any origin other than the node's own server.
- `frame-ancestors 'none'` prevents the site from being embedded in iframes.
- `form-action 'self'` ensures forms only submit to the same origin.
- The `SecurityHeadersMiddleware` attaches the `Content-Security-Policy` header to every response.
- All cross-node communication happens server-to-server (via `nodes/http.py`), never from the browser.

**Key files**: `socialdistribution/settings.py` (lines 55-64), `socialdistribution/middleware.py`.

---

#### US-67: API objects identified by full URL

**Requirement**: As a node admin, I want API objects to be identified by their full URL.

**Implementation**:
- `Author.fqid`: Stores the full API URL (e.g. `https://node.com/api/authors/550e8400-...`). Auto-populated in `save()`.
- `Entry.fqid`: For remote entries, stores the full URL from the remote node. For local entries, the FQID is computed dynamically: `f"{entry.author.fqid.rstrip('/')}/entries/{entry.id}"`.
- `Comment.id` and `Like.id`: Both use `CharField` primary keys storing the full URL (e.g. `https://node.com/api/authors/<uuid>/commented/<uuid>`).
- All API JSON responses use these full URLs as the `id` field in the response objects.
- This prevents collisions between nodes since each object's ID includes the originating node's hostname.

**Key files**: `authors/models.py` (lines 18-22, 96-97), `entries/models.py` (line 39), `interactions/models.py` (lines 21, 53), `entries/api_views.py` (lines 32-33), `interactions/views.py` (lines 83-88, 257, 387).

---

## Appendix: Environment Variables

| Variable | Purpose | Default |
|----------|---------|---------|
| `DJANGO_SECRET_KEY` | Secret key for Django | Insecure dev default |
| `DJANGO_DEBUG` | Enable/disable debug mode | `"1"` (True) |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hosts | `"127.0.0.1,localhost"` |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated trusted CSRF origins | (none) |
| `DATABASE_URL` | PostgreSQL connection URL for production | (none — uses SQLite) |
| `BASE_URL` / `NODE_BASE_URL` | Base URL for building FQIDs | `"http://127.0.0.1:8000"` |
| `DYNO` | Set by Heroku — enables SSL settings | (not set in dev) |
| `GITHUB_SYNC_INTERVAL_SECONDS` | Background GitHub sync interval | `900` (15 minutes) |
