# Testing Guide (Work in Progress)

## Test strategy

- Use Django test runner for API and application behavior tests.
- Add tests story-by-story as features are implemented.
- A story is not done unless relevant tests pass.

## Run tests

From repository root:

```powershell
.\.venv\Scripts\python manage.py test
```

## Current test coverage

- Health check endpoint response.
- Author identity model behavior (`fqid` and `page` stability).
- Single-author API response shape.
- **US-16 (multiple authors on node):**
  - Author list API: empty list, returns authors, pagination (`page`/`size`), invalid params (400), method not allowed (405).
  - Author update API (PUT): owner can update (200), other user gets 403, unauthenticated gets 401, invalid JSON gets 400.
  - Authors list page: renders and shows authors.
- Author profile page render.
- Logged-in author profile management:
  - `/profile/` redirects to the user's author page
  - `/profile/edit/` requires login
  - logged-in author can edit name, description, GitHub, and upload/replace profile image
- Browser entry management:
  - login required for `/entries/` and `/entries/new/`
  - logged-in author can create an entry from browser form
  - logged-in author can create `PUBLIC`, `UNLISTED`, and `FRIENDS` entries
  - `/entries/` lists only the logged-in author's entries
  - logged-in author can edit only their own entries
  - logged-in author can soft-delete only their own entries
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
