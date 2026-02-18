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

## Notes

- As user stories are implemented, add endpoint purpose, request fields, response fields, types, and examples.
