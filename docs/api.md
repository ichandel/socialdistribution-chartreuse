# API Documentation (Work in Progress)

This file tracks API endpoints and request/response examples for Part 1.

## Base URL (local)

- `http://127.0.0.1:8000`

## Endpoints

### Health Check

- **URL**: `/api/health/`
- **Method**: `GET`
- **Purpose**: Quick sanity check that the Django server is running.
- **Authentication**: None

Example request:

`GET /api/health/`

Example response:

```json
{
  "status": "ok",
  "service": "socialdistribution"
}
```

### List Authors (US-16)

- **URL**: `/api/authors/`
- **Method**: `GET`
- **Purpose**: List all authors on this node (paginated). Used by the community UI and API clients.
- **Authentication**: None
- **Query params**: `page` (default 1), `size` (default 10). Pagination is 1-based.

Example request:

`GET /api/authors/?page=1&size=10`

Example response:

```json
{
  "type": "authors",
  "authors": [
    {
      "type": "author",
      "id": "http://127.0.0.1:8000/api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a",
      "host": "http://127.0.0.1:8000/",
      "displayName": "Bob",
      "description": "",
      "github": "https://github.com/bob",
      "profileImage": "",
      "page": "http://127.0.0.1:8000/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a"
    }
  ]
}
```

Status codes: 200 success, 400 invalid `page`/`size`, 405 method not allowed.

### Single Author

- **URL**: `/api/authors/{AUTHOR_ID}/`
- **Method**: `GET`
- **Purpose**: Return one author's identity and profile fields.
- **Authentication**: None (current baseline behavior)

Example request:

`GET /api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/`

Example response:

```json
{
  "type": "author",
  "id": "http://127.0.0.1:8000/api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a",
  "host": "http://127.0.0.1:8000/",
  "displayName": "Bob",
  "description": "Building distributed apps.",
  "github": "https://github.com/bob",
  "profileImage": "",
  "page": "http://127.0.0.1:8000/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a"
}
```

### Update Author (US-16)

- **URL**: `/api/authors/{AUTHOR_ID}/`
- **Method**: `PUT`
- **Purpose**: Update the authenticated author's own profile. Only the profile owner can update.
- **Authentication**: Required; must be the author's user.
- **Request body (JSON)**: Optional fields — `displayName`, `description`, `github`, `profileImage`.
  - `profileImage` upload/update is done through `/profile/edit/` multipart form.
  - Sending `"profileImage": ""` clears the existing profile image.
  - Only provided fields are updated.

Example request:

`PUT /api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/`  
Body: `{"displayName": "New Name"}`

Example response: 200 with the updated author object (same shape as GET single author).

Status codes: 200 success, 400 invalid JSON or validation (e.g. empty displayName), 401 unauthenticated, 403 not the owner, 404 author not found, 405 method not allowed.

### Author Profile Page

- **URL**: `/authors/{AUTHOR_ID}/`
- **Method**: `GET`
- **Purpose**: Stable browser-facing profile page URL for an author. Displays the author's details and their calculated Network.
- **Authentication**: None (current baseline behavior)

- **URL**: `/profile/`
- **Method**: `GET`
- **Purpose**: Redirect logged-in user to their own public profile page.
- **Authentication**: Session login required

- **URL**: `/profile/edit/`
- **Method**: `GET`, `POST`
- **Purpose**: Browser form for a logged-in author to edit profile fields.
- **Editable fields**: `display_name`, `description`, `github`, `profile_image` (uploaded image file)
- **Authentication**: Session login required

- **URL**: `/authors/`
- **Method**: `GET`
- **Purpose**: (US-16) Public page listing all authors on this node. Links to each author's profile page.
- **Authentication**: None

### Author Profile Image

- **URL**: `/authors/{AUTHOR_ID}/image/`
- **Method**: `GET`
- **Purpose**: Return the author's profile image bytes from database-backed storage.
- **Authentication**: None
- **Status codes**: 200 success, 404 if no profile image exists

This URL is used for `profileImage` fields returned by author-related API payloads.

### Browser Entry Management

- **URL**: `/entries/`
- **Method**: `GET`
- **Purpose**: Browser page for a logged-in author to manage and view their own entries.
- **Authentication**: Session login required

- **URL**: `/entries/new/`
- **Method**: `GET`, `POST`
- **Purpose**: Browser form to author a new entry without using the API directly.
- **Supported visibilities**: `PUBLIC`, `UNLISTED`, `FRIENDS`
- **Authentication**: Session login required

- **URL**: `/entries/{ENTRY_ID}/`
- **Method**: `GET`
- **Purpose**: View a single entry. Public and unlisted entries are accessible to anyone with the link, including logged-out users. Friends-only entries are restricted to the entry owner and mutual followers (friends).
- **Authentication**: None for public and unlisted. Login required for friends-only.
- **Status codes**: 200 success, 404 not found or access denied

- **URL**: `/entries/{ENTRY_ID}/edit/`
- **Method**: `GET`, `POST`
- **Purpose**: Browser form to edit an existing local entry owned by the logged-in author.
- **Authentication**: Session login required
- **Access rule**: only owner can edit

- **URL**: `/entries/{ENTRY_ID}/delete/`
- **Method**: `POST`
- **Purpose**: Soft-delete an existing local entry owned by the logged-in author.
- **Authentication**: Session login required
- **Access rule**: only owner can delete

### Entry Image

- **URL**: `/entries/{ENTRY_ID}/image/`
- **Method**: `GET`
- **Purpose**: Return image bytes for an entry from database-backed storage.
- **Authentication**: Depends on entry visibility rules
- **Access rule**:
  - `PUBLIC` and `UNLISTED`: accessible by direct URL
  - `FRIENDS`: accessible only to owner and mutual followers
  - deleted entries: not accessible
- **Status codes**: 200 success, 404 if missing or access denied

### Entries API (local authoring)

- **URL**: `/api/authors/{AUTHOR_ID}/entries`
- **Method**: `GET`, `POST`
- **Purpose**:
  - `GET`: list entries for the author
  - `POST`: create a new local entry for the authenticated owner
- **Authentication**:
  - `GET`: none
  - `POST`: session login required, must match `{AUTHOR_ID}`
- **Request body for POST** (`application/json`):
  - `title` (string, required)
  - `content` (string, required for text/markdown)
  - `contentType` (`text/plain`, `text/markdown`, `image/png`, `image/jpeg`)
  - `visibility` (`PUBLIC`, `UNLISTED`, `FRIENDS`)

Example create request:

`POST /api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/entries`  
Body: `{"title":"API post","content":"hello","contentType":"text/plain","visibility":"PUBLIC"}`

Example create response:

```json
{
  "type": "entry",
  "id": "http://127.0.0.1:8000/api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/entries/12",
  "title": "API post",
  "contentType": "text/plain",
  "visibility": "PUBLIC"
}
```

- **URL**: `/api/authors/{AUTHOR_ID}/entries/{ENTRY_ID}`
- **Method**: `GET`, `PUT`, `DELETE`
- **Purpose**:
  - `GET`: fetch one entry
  - `PUT`: update one local entry (owner only)
  - `DELETE`: soft-delete one local entry (owner only)
- **Authentication**:
  - `GET`: none for public/unlisted, restricted for friends-only
  - `PUT`/`DELETE`: session login required, must match owner

Image URL note:

- When an entry includes an image, the `image` field contains the corresponding `/entries/{ENTRY_ID}/image/` URL.

### Browser Stream Page

- **URL**: `/stream/`
- **Method**: `GET`
- **Purpose**: Browser stream showing entries a logged-in author currently should know about.
- **Behavior**:
  - includes local public entries
  - includes the logged-in author's own non-deleted entries
  - includes UNLISTED entries from authors the logged-in user is following
  - includes FRIENDS-only entries from the logged-in user's mutual friends
  - sorted newest first
- **Authentication**: Session login required

### Follow (US-09, US-12, US-46)

**GET** `/api/authors/{AUTHOR_ID}/followers/` — who follows this author. Paginated like author list (`page`, `size`). Response: `{"type": "authors", "authors": [...]}`. 200, 400 bad params, 404 no author, 405.

**GET** `/api/authors/{AUTHOR_ID}/followers/{FOREIGN_AUTHOR_ID}/` — check if a specific foreign author is following this author. Returns 200 with the foreign author's JSON object if they are a follower, or 404 if they are not.

Example request:
`GET /api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/followers/70931b83-3d82-4613-801e-61ee0ecd6d00/`

Example response:

```json
{
  "type": "author",
  "id": "[http://127.0.0.1:8000/api/authors/70931b83-3d82-4613-801e-61ee0ecd6d00](http://127.0.0.1:8000/api/authors/70931b83-3d82-4613-801e-61ee0ecd6d00)",
  "host": "[http://127.0.0.1:8000/](http://127.0.0.1:8000/)",
  "displayName": "testuser69",
  "github": "",
  "profileImage": "",
  "page": "[http://127.0.0.1:8000/authors/70931b83-3d82-4613-801e-61ee0ecd6d00](http://127.0.0.1:8000/authors/70931b83-3d82-4613-801e-61ee0ecd6d00)"
}
```

**GET** `/api/authors/{AUTHOR_ID}/following/` — who this author follows. Same pagination and shape.

**GET** `/api/authors/{AUTHOR_ID}/friends/` — list mutual friends (authors who follow this author, and who this author also follows back). Paginated like author list (`page`, `size`). Response: `{"type": "authors", "authors": [...]}`. 200, 400 bad params, 404 no author, 405.

Example request:
`GET /api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/friends/?page=1&size=10`

Example response:

```json
{
  "type": "authors",
  "authors": [
    {
      "type": "author",
      "id": "[http://127.0.0.1:8000/api/authors/70931b83-3d82-4613-801e-61ee0ecd6d00](http://127.0.0.1:8000/api/authors/70931b83-3d82-4613-801e-61ee0ecd6d00)",
      "host": "[http://127.0.0.1:8000/](http://127.0.0.1:8000/)",
      "displayName": "testuser69",
      "github": "",
      "profileImage": "",
      "page": "[http://127.0.0.1:8000/authors/70931b83-3d82-4613-801e-61ee0ecd6d00](http://127.0.0.1:8000/authors/70931b83-3d82-4613-801e-61ee0ecd6d00)"
    }
  ]
}
```

**POST** `/api/authors/{AUTHOR_ID}/follow/` — send follow request (auth required). Creates PENDING; if already PENDING/APPROVED returns 200. If was DENIED, re-opens as PENDING. Body empty. Response 201: `{"type": "follow", "status": "pending"}`; 200: `"status": "following"` or `"pending"`. 400 can't follow yourself, 401, 404, 405.

**DELETE** `/api/authors/{AUTHOR_ID}/follow/` — unfollow (auth required). 204, or 404 if not following, 401, 405.

### Follow requests (US-10, US-11)

**GET** `/api/follow-requests/` — list your incoming PENDING requests. Auth required. Response:

```json
{
  "type": "follow-requests",
  "follow_requests": [
    {
      "id": "http://127.0.0.1:8000/api/follow-requests/7c66f20f-78d6-4ce2-b27b-3572b9b44db3/",
      "actor": { "type": "author", "id": "...", "displayName": "...", ... },
      "status": "PENDING",
      "created_at": "2025-01-01T12:00:00Z"
    }
  ]
}
```

**PUT** `/api/follow-requests/{REQUEST_ID}/` — approve or deny. Body: `{"status": "APPROVED"}` or `"DENIED"`. Only the person being followed can update. 200 returns updated request; 400 bad status, 403 not yours, 404, 405.

### Full URL object identifiers (US-67)

- API objects are identified by their full URL.
- This applies to authors, entries, comments, likes, and follow-requests.
- Examples:
  - author `id`: `http://127.0.0.1:8000/api/authors/{AUTHOR_ID}`
  - entry `id`: `http://127.0.0.1:8000/api/authors/{AUTHOR_ID}/entries/{ENTRY_ID}`
  - comment `id`: `http://127.0.0.1:8000/api/authors/{AUTHOR_ID}/commented/{COMMENT_SERIAL}`
  - like `id`: `http://127.0.0.1:8000/api/authors/{AUTHOR_ID}/liked/{LIKE_SERIAL}`
  - follow request `id`: `http://127.0.0.1:8000/api/follow-requests/{REQUEST_ID}/`


**Browser:** `/follow-requests/` shows incoming requests with Approve/Deny. POST to `/follow/{AUTHOR_ID}/` and `/unfollow/{AUTHOR_ID}/` from a profile (redirects back to that profile). Login required.

### Comments (US-13)

**GET** `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments` — list comments for one entry. Supports `page` and `size`. No auth.

**POST** `/api/authors/{AUTHOR_SERIAL}/commented` — create a comment for the authenticated author. Body includes `comment`, `contentType`, and `entry` (entry FQID). Session auth required.

**GET** `/api/authors/{AUTHOR_SERIAL}/commented` — list comments authored by that author. Supports `page` and `size`. No auth.

**GET** `/api/authors/{AUTHOR_SERIAL}/commented/{COMMENT_SERIAL}` — return one comment object by serial. No auth.

**POST** `/api/authors/{AUTHOR_SERIAL}/inbox` (type `"comment"`) — receive comment object through inbox. HTTP Basic Auth required.

Inbound comment bodies follow the course examples: `type`, `author` (full author object, including `type: "author"`), `comment`, `contentType`, `published` (ISO 8601, optional — defaults to now), `id`, `entry` (entry FQID). Outbound fan-out sends the same shape (plus `web`, the HTML entry page URL derived from the entry FQID).

Example comment collection response:

```json
{
  "type": "comments",
  "id": "http://127.0.0.1:8000/api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/entries/1/comments",
  "web": "http://127.0.0.1:8000/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/entries/1",
  "page_number": 1,
  "size": 5,
  "count": 1,
  "src": []
}
```

### Likes (US-14, US-15)

**POST** `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/likes` — create like on the entry or a provided `object` FQID (comment like). Session auth required. Returns `201` new, `200` if already liked.

**DELETE** `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/likes` — remove like on the entry or provided `object` FQID. Session auth required. Returns `204`. The server fans out an `unlike` inbox payload to remote entry owners or followers (same routing as `fan_out_like`) before deleting the local row.

**GET** `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/likes` — list likes on one entry. Supports `page` and `size`. No auth.

**GET** `/api/authors/{AUTHOR_SERIAL}/liked` — list likes authored by one author. Supports `page` and `size`. No auth.

**GET** `/api/authors/{AUTHOR_SERIAL}/liked/{LIKE_SERIAL}` — return one like object by serial. No auth.

**GET** `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/{COMMENT_SERIAL}/likes` — list likes on one comment. Supports `page` and `size`. No auth.

**POST** `/api/authors/{AUTHOR_SERIAL}/inbox` (type `"like"` or `"Like"`) — receive like object through inbox. HTTP Basic Auth required.

Like bodies follow the examples: `type`, `author` (`type: "author"`), `published` (optional), `id`, `object` (FQID of the liked entry or comment). Outbound fan-out includes `published`. Stale likes from the same `author.id` on the same `object` are removed before upsert.

Example like object response:

```json
{
  "type": "like",
  "author": {
    "type": "author",
    "id": "http://127.0.0.1:8000/api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a"
  },
  "published": "2026-02-27T12:05:00+00:00",
  "id": "http://127.0.0.1:8000/api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/liked/l1",
  "object": "http://127.0.0.1:8000/api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/commented/c2"
}
```

## Notes

- As user stories are implemented, add endpoint purpose, request fields, response fields, types, and examples.

## Database Design Notes (US-62)

- The project uses Django ORM models with explicit foreign-key relations (`Author` <-> `Entry`, follow requests, interaction ownership) rather than denormalized blobs for core relationships.
- Indexes are added for high-traffic read paths used by APIs/UI:
  - stream/profile entry lists: visibility + deletion + publish ordering, and author + deletion + publish ordering
  - follow checks and request queues: `(object, status)` and `(actor, status)`
  - comment/like listing and lookup paths: object FQID + publish ordering, and local author + publish ordering
- Local development uses SQLite by default.
- Deployment uses PostgreSQL when `DATABASE_URL` is set to a `postgres://` or `postgresql://` connection string.
- The same migrations create equivalent index definitions across both backends.

## Schema Notes (US-63)

- No database model uses `ArrayField`.
- Remote author snapshots in interactions (`Comment.author_data`, `Like.author_data`) are stored as JSON objects only.
- Model-level validation rejects:
  - top-level arrays in `author_data`
  - nested arrays inside `author_data`
- This keeps the schema compatible with the project requirement to avoid array storage patterns in database fields.

## Deployment Architecture Notes (US-64)

- The node is served by a single Django WSGI application (`socialdistribution.wsgi.application`).
- API and browser UI are routed through the same server and host:
  - API paths under `/api/...`
  - UI/auth paths such as `/accounts/...`, `/authors/...`, `/entries/...`, `/stream/`
- Static files are served by the same service using WhiteNoise middleware.
- Deployment process configuration declares one web process in `Procfile`:
  - `web: gunicorn socialdistribution.wsgi --log-file -`

## REST Surface Notes (US-56)

- The node exposes REST-style resources for most local operations used by alternate clients:
  - authors: list/read/update
  - entries: list/create/read/update/delete (soft delete)
  - follow graph: followers/following list, follow/unfollow action, follow-request moderation
  - interactions: comments and likes collections/detail where relevant
- Endpoints consistently return JSON bodies with HTTP status codes (`200/201/204/400/401/403/404/405`) based on method and authorization.
- Browser views remain available, but equivalent API paths exist for core authoring and social actions.

## UI Communication Security Notes (US-66)

- Browser-side UI requests use same-origin API paths (for example `/api/authors/...`) rather than cross-origin absolute URLs.
- Responses include explicit security headers:
  - `Content-Security-Policy` with `connect-src 'self'` to keep browser API calls on this node
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: same-origin`
- Markdown/text rendering for entries is sanitized before HTML output to reduce script injection risk.

## Node-to-Node Federation (Part 3)

### Remote Node Management (US-57)

Remote nodes are managed through the Django admin panel at `/admin/nodes/remotenode/`.

**To add a remote node:**

1. Go to Django admin -> Remote nodes -> Add
2. Enter the remote node's display name, API base URL (e.g. `https://teammate.herokuapp.com/api/`), plus the **username** and **password** both nodes agreed on (same pair on each side's `RemoteNode` row for the other node).
3. Check `is_active` to enable sharing (default on).

**To stop sharing (US-58):** Delete the RemoteNode entry or uncheck `is_active`.

- Current implementation does not expose a dedicated REST endpoint for node removal; this is managed via Django admin (`/admin/nodes/remotenode/`).
- Effect of removal for US-58: outbound fan-out resolves destination nodes from active `RemoteNode` records, so deleting a node stops future outbound sharing to that node.

**To disable a connection (US-61):** Uncheck `is_active` on the RemoteNode.

- Current implementation for US-61 is enforced in outbound node resolution:
  - only `RemoteNode` rows with `is_active=True` are eligible for fan-out.
  - toggling `is_active=False` disables sharing to that node without deleting the record.

**Inbound authentication (US-59):** Inbox POST requests are accepted only when the HTTP Basic Auth **username** and **password** match `RemoteNode.username` and `RemoteNode.password` on an **active** row. Invalid credentials are rejected with `401`.

### Node-to-node HTTP Basic Auth (US-60)

- Each node pair agrees on a **username** and **password** stored on both sides on the `RemoteNode` row that points at the other's `api_base_url`.
- Outbound `GET` and `POST` use HTTP Basic Auth with that row's `username` and `password`.
- The implementation uses the standard `Authorization: Basic ...` flow and does not require bearer tokens or token exchange.

### Inbox API — Entry, Follow, Delete (Part 3 additions)

**URL:** `POST /api/authors/{AUTHOR_SERIAL}/inbox`  
**Authentication:** HTTP Basic Auth (remote node credentials)

The inbox now handles these additional types alongside the existing `comment` and `like`/`Like`:

**type: "entry"** — Receive a new or updated entry from a remote node.

```json
{
  "type": "entry",
  "id": "http://node2/api/authors/222/entries/249",
  "title": "Hello from node2",
  "contentType": "text/plain",
  "content": "Entry body text",
  "visibility": "PUBLIC",
  "published": "2026-03-20T12:00:00+00:00",
  "author": {
    "type": "author",
    "id": "http://node2/api/authors/222",
    "host": "http://node2/api/",
    "displayName": "Lara Croft",
    "web": "http://node2/authors/222"
  }
}
```

- Upserts the entry by its FQID (`id` field). If the entry already exists locally, it is updated.
- Image entries arrive with `contentType: "image/png;base64"` and base64-encoded `content`. The inbox decodes and stores the binary data.

**type: "entry" with visibility "DELETED"** — Delete notification for a previously received entry.

```json
{
  "type": "entry",
  "id": "http://node2/api/authors/222/entries/249",
  "visibility": "DELETED",
  "author": { "type": "author", "id": "http://node2/api/authors/222" }
}
```

- Sets `is_deleted=True` on the matching local entry (looked up by FQID).

**type: "follow"** — Remote author wants to follow a local author.

```json
{
  "type": "follow",
  "summary": "Greg wants to follow Lara",
  "actor": {
    "type": "author",
    "id": "http://node1/api/authors/111",
    "host": "http://node1/api/",
    "displayName": "Greg Johnson",
    "web": "http://node1/authors/111"
  },
  "object": {
    "type": "author",
    "id": "http://node2/api/authors/222",
    "host": "http://node2/api/",
    "displayName": "Lara Croft"
  }
}
```

- Creates a PENDING FollowRequest with actor = remote author proxy, object = local author.
- The local author can approve or deny via the existing `/follow-requests/` page.

### Outbound Fan-out (US-09, US-11, US-17, US-37)

When a local author creates, edits, or deletes an entry, the node automatically pushes the entry to the inboxes of all eligible remote followers:

- **PUBLIC/UNLISTED entries:** sent to all remote followers.
- **FRIENDS entries:** sent only to remote mutual friends.
- **Edits (US-11):** re-send the updated entry to the same recipients.
- **Deletes (US-17):** send the entry with `visibility: "DELETED"` to the same recipients.
- **Images (US-37):** image entries are sent with base64-encoded content (`image/png;base64` or `image/jpeg;base64`).

When a local author **comments on**, **likes**, or **unlikes** a **remote** entry (or interacts with a comment on such an entry), the node POSTs the payload to that **remote entry author's** inbox (`fan_out_comment` / `fan_out_like` / `fan_out_unlike` in `nodes/outbound.py`), using the same `RemoteNode` credentials.

When the target entry's author is **local**, comments, likes, and unlikes are **pushed to each eligible remote follower** (same recipient set as entry fan-out) so nodes that hold a copy of the entry stay in sync.

Fan-out is triggered automatically after both API and browser entry operations.

US-58 behavior detail:

- If a `RemoteNode` record is removed, that node is no longer eligible in outbound node resolution.
- Existing local content remains; the change affects future share attempts.

US-59 behavior detail:

- Inbox endpoints reject node-to-node requests when credentials do not match an active `RemoteNode`.
- Credentials that do not match any active `RemoteNode` username/password pair cannot authenticate inbox POSTs (no Django user fallback).

US-61 behavior detail:

- Disabling a node (`is_active=False`) immediately removes it from outbound fan-out selection.
- Re-enabling (`is_active=True`) allows the same node record to be selected again for future fan-out.

US-61 verification: `python manage.py test nodes.tests.UserStory61DisableNodeTests -v 2`

### Follow Remote Author (US-40)

**Browser:** `/follow-remote/` — form to follow a remote author by entering their full API URL.

1. User enters the remote author's FQID URL (e.g. `https://node2.herokuapp.com/api/authors/222`).
2. The node fetches the author's profile from the remote node using configured credentials.
3. Creates a local proxy Author row for the remote author (user=None).
4. Creates a FollowRequest with status APPROVED (per spec: "Just show them as followed!").
5. POSTs a follow request object to the remote author's inbox so their node knows.

After following, the remote author's entries sent to this node's inbox will appear in the stream.
