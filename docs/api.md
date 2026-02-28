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

### Author Profile Page

- **URL**: `/authors/{AUTHOR_ID}/`
- **Method**: `GET`
- **Purpose**: Stable browser-facing profile page URL for an author.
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

### Browser Stream Page

- **URL**: `/stream/`
- **Method**: `GET`
- **Purpose**: Browser stream showing entries a logged-in author currently should know about.
- **Behavior**:
  - includes local public entries
  - includes the logged-in author's own non-deleted entries
  - sorted newest first
- **Authentication**: Session login required

### Comments (US-13)

- **GET** `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments` — list comments for one entry. Supports `page` and `size`. No auth.
- **POST** `/api/authors/{AUTHOR_SERIAL}/commented` — create a comment for the authenticated author. Body includes `comment`, `contentType`, and entry FQID in `entry`. Session auth required.
- **GET** `/api/authors/{AUTHOR_SERIAL}/commented` — list comments authored by that author. Supports `page` and `size`. No auth.
- **GET** `/api/authors/{AUTHOR_SERIAL}/commented/{COMMENT_SERIAL}` — return one comment object by serial. No auth.
- **POST** `/api/authors/{AUTHOR_SERIAL}/inbox` (type `"comment"`) — receive comment object through inbox. HTTP Basic Auth required.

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

- **POST** `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/likes` — create like on the entry or a provided `object` FQID (comment like). Session auth required. Returns `201` new, `200` if already liked.
- **DELETE** `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/likes` — remove like on the entry or provided `object` FQID. Session auth required. Returns `204`.
- **GET** `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/likes` — list likes on one entry. Supports `page` and `size`. No auth.
- **GET** `/api/authors/{AUTHOR_SERIAL}/liked` — list likes authored by one author. Supports `page` and `size`. No auth.
- **GET** `/api/authors/{AUTHOR_SERIAL}/liked/{LIKE_SERIAL}` — return one like object by serial. No auth.
- **GET** `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/{COMMENT_SERIAL}/likes` — list likes on one comment. Supports `page` and `size`. No auth.
- **POST** `/api/authors/{AUTHOR_SERIAL}/inbox` (type `"like"` or `"Like"`) — receive like object through inbox. HTTP Basic Auth required.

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
