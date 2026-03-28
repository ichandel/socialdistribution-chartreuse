# Testing Guide (Work in Progress)

## Test strategy

- Use Django test runner for API and application behavior tests.
- Add tests story-by-story as features are implemented.
- A story is not done unless relevant tests pass.

## Run tests

From repository root:

```bash
python manage.py test
```

Windows PowerShell:

```powershell
python manage.py test
```

## Current test coverage

- Health check endpoint response.
- Author identity model behavior (`fqid` and `page` stability).
- Single-author API response shape.
- CSRF failure page behavior (`CsrfFailureViewTests`): when CSRF validation fails (e.g., stale form/session mismatch), users see the custom friendly error page with recovery links.
- **US-16 (multiple authors on node):**
  - Author list API: empty list, returns authors, pagination (`page`/`size`), invalid params (400), method not allowed (405).
  - Author update API (PUT): owner can update (200), other user gets 403, unauthenticated gets 401, invalid JSON gets 400.
  - Authors list page: renders and shows authors.
- Author profile page render.
- Logged-in author profile management:
  - `/profile/` redirects to the user's author page
  - `/profile/edit/` requires login
  - logged-in author can edit name, description, GitHub, and upload/replace profile image
  - edited profile images are updated in db author image fields and served via `/authors/{author_id}/image/` with correct image content type
  
- Browser entry management:
  - login required for `/entries/` and `/entries/new/`
  - logged-in author can create an entry from browser form
  - logged-in author can create `PUBLIC`, `UNLISTED`, and `FRIENDS` entries
  - `/entries/` lists only the logged-in author's entries
  - logged-in author can edit only their own entries
  - logged-in author can soft-delete only their own entries
  - Entries API:
    - owner can create entries through `POST /api/authors/{author_id}/entries`
    - non-owner/anonymous create attempts are rejected
    - entry collection API returns visible entries
    - owner can update and soft-delete via `PUT`/`DELETE /api/authors/{author_id}/entries/{entry_id}`
    - non-owner cannot modify via API

- **US-52 (images hosted on node for CommonMark entries):**
  - supports image entries (`content_type=image/*`) with upload
  - API multipart upload flow is tested end-to-end:
    - create image entry via `POST /api/authors/{author_id}/entries` using multipart form data
    - assert `201` and non-empty `image` URL in response
    - assert returned URL points to `/entries/{ENTRY_ID}/image/`
    - fetch returned image URL and assert `200` plus correct image content type
  - CommonMark image use flow is tested end-to-end:
    - create hosted image entry first
    - create markdown entry that embeds that exact image URL in `![alt](...)`
    - request markdown entry page and assert rendered HTML contains `<img>` with `src` equal to the hosted image URL
  - entries page/stream shows hosted image URL and copyable markdown snippet (`![Hosted image](...)`) (can be removed later for compatability with other nodes, mainly for easy access during demo right now)
  - friends-only image endpoint access is enforced at `/entries/{entry_id}/image/`:
    - anonymous users get `404`
    - non-friends and one-way followers get `404`
    - mutual friends get `200` and image content type
  - plain-text entries reject image uploads
  - removing an image, keeping an existing image without re-upload, and switching image entries to markdown
  
- Browser stream page:
  - login required for `/stream/`
  - includes public entries + logged-in author's own entries
  - excludes non-public entries from other authors
  - sorts entries newest first
  
- **US-30 (only followers can see unlisted entries):**
  - follower sees UNLISTED entries from authors they follow (follow has been approved)
  - non-follower does not see UNLISTED entries
  - pending follow does not unlock UNLISTED entries
  - follower still sees PUBLIC entries from followed authors
  
- Follow system (`follows` app, US-09–12, 34–35): FollowRequest model and `are_friends` (mutual approved = friends, unfollow breaks it). API tests for followers/following lists (paginated), POST follow (new vs already following vs self-follow), DELETE unfollow, GET follow-requests, PUT approve/deny. Web: follow-requests page (login required, approve/deny works), profile Follow/Unfollow/“request sent” and form POSTs.

- **US-29 (friends-only entry visibility):**
  - owner can view their own friends-only entry by direct link
  - mutual follower (friend) can view friends-only entry by direct link
  - non-friend logged-in author gets 404 on friends-only entry
  - unreciprocated follower can not see friend-only entry 
  - anonymous user gets 404 on friends-only entry

- **US-13 (comments on entries):**
  - authenticated author can post a comment to an entry (`POST /api/authors/{author_id}/commented`)
  - posted comment is persisted and returns `201` with a full URL FQID (`/commented/{serial}`)
  - unauthenticated comment attempt is rejected (`401/403`)
  - comments collection endpoints return correct JSON shape:
    - per-entry comments (`GET /api/authors/{author_id}/entries/{entry_id}/comments`)
    - per-author commented history (`GET /api/authors/{author_id}/commented`)
  - comments support pagination (`page` and `size`)
  - single comment retrieval works (`GET /api/authors/{author_id}/commented/{comment_serial}`)
  - inbox accepts remote comment payloads via Basic auth (`POST /api/authors/{author_id}/inbox`)
  
- **US-14 (likes on entries):**
  - authenticated author can like an entry (`POST /api/authors/{author_id}/entries/{entry_id}/likes`)
  - duplicate like by same author/object does not create a second row (idempotent behavior)
  - author can unlike an entry (`DELETE /api/authors/{author_id}/entries/{entry_id}/likes`)
  - unauthenticated like attempt is rejected (`401/403`)
  - likes collection endpoints return correct JSON shape:
    - per-entry likes (`GET /api/authors/{author_id}/entries/{entry_id}/likes`)
    - per-author liked history (`GET /api/authors/{author_id}/liked`)
  - single like retrieval works (`GET /api/authors/{author_id}/liked/{like_serial}`)
  - like IDs are returned as full URL FQIDs (`/liked/{serial}`)
  - inbox accepts remote like payloads via Basic auth (`POST /api/authors/{author_id}/inbox`)
  - inbox accepts `unlike` payloads (Basic auth) and deletes the like by `id`
  - inbox replaces prior remote likes when the same author likes the same object again (dedupe by `author.id` + `object`)

- **US-15 (likes on comments):**
  - authenticated author can like a comment by sending `object=<comment_fqid>` to entry likes endpoint
  - duplicate comment-like by same author/object is idempotent (single stored like)
  - comment likes endpoint returns correct JSON shape (`GET /api/authors/{author_id}/entries/{entry_id}/comments/{comment_serial}/likes`)
  - comment-like `object` field is stored/returned as full comment FQID (`/commented/{serial}`)
  - inbox accepts remote likes that target comment FQIDs via Basic auth

- **US-34 (Only node admin can see deleted entries):**
  - @override_settings(STORAGES=...) forces StaticFilesStorage during this test class so Django Admin pages can render without a missing staticfiles manifest error, only lasts for this test
  - test_deleted_entry_is_visible_in_django_admin_ui logs in as a superuser and verifies the soft-deleted entry appears in the admin changelist (admin:entries_entry_changelist) and is accessible via the admin change page (admin:entries_entry_change), confirming node admins (Django Admins) can view deleted entries through Django Admin Panel

- **US-53 (manage author users):**
  - author management handled through Django built-in Admin Panel
  - tested add/edit/delete in `AuthorModerationTests` (`authors/tests.py`)
  - deleting an author through admin also deletes the linked Django `User` account

- **US-54 (admin approval required for signup):**
  - registration creates inactive users (`is_active=False`) and still auto-creates linked `Author`
  - registration uses PRG and shows a pending-approval message after successful signup
  - pending message is one-time (session flag, removed on next GET)
  - inactive (unapproved) users cannot authenticate through login view
  - node admin can approve pending accounts through Django Admin Panel actions

- **US-62 (well-indexed relational database):**
  - model-level index coverage test verifies hot query path indexes on entries, follows, comments, likes, and authors
  - migration-backed indexes are created for stream/feed sorting, follower/following status checks, and interaction lookups by object/author
  - test confirms these indexes remain present as models evolve
  - settings support SQLite for local dev and PostgreSQL via `DATABASE_URL` for deployment

- **US-63 (no arrays stored in DB fields):**
  - schema guard test verifies no model uses `ArrayField`
  - interaction model validation rejects array payloads in `author_data` (including nested arrays)
  - local and inbox comment/like storage paths persist author snapshots as JSON objects only

- **US-64 (single frontend/backend web server):**
  - architecture test verifies UI and API routes are served from the same host by one Django server
  - settings test verifies a single WSGI application with WhiteNoise static serving middleware
  - Procfile test verifies exactly one declared web process

- **US-56 (RESTful interface for most operations):**
  - API smoke test verifies alternate clients can perform core operations over HTTP:
    - authors read/update
    - entries list/create/read/update/delete
    - follows send/list requests
    - comments/likes create/list

- **US-65 (Deleted entries stay in DB; removed from UI and API):**
  - test_deleted_entry_detail_returns_not_found_via_api deletes an entry via DELETE /api/authors/{author_id}/entries/{entry_id} (expects 204) then verifies the entry detail endpoint returns 404 (deleted entries are hidden from the API)
  - test_deleted_entry_is_hidden_from_author_entries_list_api deletes one entry, calls the author’s entries list endpoint, and confirms the deleted entry is not present in the returned src list while a non-deleted entry is present

- **US-66 (UI only communicates with this node's server):**
  - security-header test verifies `Content-Security-Policy` includes `connect-src 'self'`
  - UI and API responses include anti-XSS/security headers (`nosniff`, `DENY` frame policy, same-origin referrer policy)
  - browser fetches in entry detail use same-origin relative `/api/...` paths

- **US-58 (remove nodes and stop sharing):**
  - node fan-out tests verify sharing is attempted when a matching remote node exists
  - removing that remote node record stops outbound sharing for future fan-out attempts
  - tests: `nodes.tests.UserStory58RemoveNodeTests`

- **US-59 (reject invalid node credentials):**
  - inbox accepts only credentials that match an active `RemoteNode` (`username` + `password`)
  - wrong password, wrong username, or non-node credentials are rejected with `401`
  - tests: `interactions.tests.InteractionApiTests` inbox auth cases

- **US-61 (disable node-to-node interfaces):**
  - when `RemoteNode.is_active=False`, fan-out does not send to that node
  - re-enabling (`is_active=True`) restores fan-out delivery to that node
  - tests: `nodes.tests.UserStory61DisableNodeTests`

- **US-60 (node-to-node HTTP Basic Auth):**
  - outbound inbox POSTs and remote GETs use HTTP Basic Auth `RemoteNode.username` and `RemoteNode.password`
  - inbound inbox auth matches Basic Auth username and password against an active `RemoteNode`
  - comment/like/unlike fan-out (remote owners or local entry + remote followers): `nodes.tests.FanOutCommentLikeTests`
  - canonical `Entry.fqid` in API/detail helpers: `entries.tests.EntryFqidCanonicalTests`
  - related tests are in:
    - `nodes.tests.UserStory60BasicAuthTests`
    - `interactions.tests.InteractionApiTests` inbox auth cases

- **US-67 (API objects use full URL identifiers):**
  - author payloads return full FQIDs
  - entry create responses return full entry IDs and nested author FQIDs
  - comment and like create responses return full URL IDs and full URL object references
  - follow-request list/detail responses return full URL IDs
  - tests that pertain to this US are incorporated in tests under:
    - `entries.tests.EntryApiTests`
    - `interactions.tests.InteractionApiTests`
    - `follows.tests.FollowRequestsApiTests`

## Manual test commands (US-62)

From repository root:

```bash
# Apply migrations and verify migration state
python manage.py migrate
python manage.py showmigrations authors entries follows interactions

# Verify index definitions are still present in models
python manage.py test interactions.tests.DatabaseIndexCoverageTests

# Confirm which backend Django selected
python manage.py shell -c "from django.conf import settings; print(settings.DATABASES['default']['ENGINE'])"
```

Deployed verification (Heroku + PostgreSQL):

```bash
# Replace with your app name
APP_NAME="salty-fortress-04757"

# Verify app process is healthy
heroku ps -a "$APP_NAME"

# Confirm Postgres URL is present
heroku config:get DATABASE_URL -a "$APP_NAME"

# Confirm deployed Django uses PostgreSQL
heroku run -a "$APP_NAME" -- python manage.py shell -c "from django.conf import settings; print(settings.DATABASES['default']['ENGINE'])"

# Verify migrations are applied on deployed DB
heroku run -a "$APP_NAME" -- python manage.py showmigrations authors entries follows interactions

# Health endpoint check
curl -sS "https://${APP_NAME}.herokuapp.com/api/health/"
```

Optional SQLite index inspection:

```bash
sqlite3 db.sqlite3 "SELECT name, tbl_name FROM sqlite_master WHERE type='index' ORDER BY tbl_name, name;"
```

US-63 validation checks:

```bash
python manage.py test interactions.tests.DatabaseNoArrayStorageTests
```

US-64 validation checks:

```bash
python manage.py test authors.tests.SingleServerArchitectureTests
```

US-56 validation checks:

```bash
python manage.py test authors.tests.RestfulInterfaceSmokeTests
```

US-66 validation checks:

```bash
python manage.py test authors.tests.UiSameOriginSecurityTests
```

US-58 validation checks:

```bash
python manage.py test nodes.tests.UserStory58RemoveNodeTests -v 2
```

US-59 validation checks:

```bash
python manage.py test interactions.tests.InteractionApiTests.test_inbox_rejects_invalid_node_credentials interactions.tests.InteractionApiTests.test_inbox_rejects_non_registered_node_user interactions.tests.InteractionApiTests.test_inbox_rejects_wrong_username -v 2
```

US-58 manual verification:

```bash
# 1) start app and login as admin at /admin/
python manage.py runserver

# 2) add a RemoteNode in admin:
#    /admin/nodes/remotenode/add/
#    set display_name, api_base_url, username, password (agreed with the other node), is_active=True

# 3) trigger fan-out by creating/updating a PUBLIC entry (UI or API)

# 4) remove that RemoteNode in admin
#    /admin/nodes/remotenode/

# 5) trigger fan-out again by creating/updating a PUBLIC entry
#    expected: the removed node is no longer selected for outbound sharing
```

US-61 validation checks:

```bash
python manage.py test nodes.tests.UserStory61DisableNodeTests -v 2
```

US-61 manual verification:

```bash
python manage.py runserver
```

In admin (`/admin/nodes/remotenode/`): set a node active, trigger fan-out; set it inactive, trigger fan-out; re-enable and trigger again.  
Expected: inactive nodes are skipped; re-enabled nodes are used again.

