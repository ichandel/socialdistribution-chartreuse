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
- **Request body (JSON)**: Optional fields — `displayName`, `description`, `github`, `profileImage` (string URL). Only provided fields are updated.

Example request:

`PUT /api/authors/6e3b17cc-9ddf-4ef0-b6f1-8fd594f8434a/`  
Body: `{"displayName": "New Name"}`

Example response: 200 with the updated author object (same shape as GET single author).

Status codes: 200 success, 400 invalid JSON or validation (e.g. empty displayName), 401 unauthenticated, 403 not the owner, 404 author not found, 405 method not allowed.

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

- **URL**: `/authors/`
- **Method**: `GET`
- **Purpose**: (US-16) Public page listing all authors on this node. Links to each author's profile page.
- **Authentication**: None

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

## Notes

- As user stories are implemented, add endpoint purpose, request fields, response fields, types, and examples.
