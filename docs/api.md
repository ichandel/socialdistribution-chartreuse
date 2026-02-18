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

## Notes

- As user stories are implemented, add endpoint purpose, request fields, response fields, types, and examples.
