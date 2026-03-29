"""Canonical JSON shapes for API responses (cmpu_404_api_examples_reference.md §2–6)."""


def canonical_author_dict(author_data):
    """Author object key order per reference §2: type, id, host, displayName, github, profileImage, web."""
    if not isinstance(author_data, dict):
        return author_data
    d = dict(author_data)
    d.setdefault("type", "author")
    return {
        "type": d.get("type", "author"),
        "id": d.get("id", ""),
        "host": d.get("host", ""),
        "displayName": d.get("displayName", ""),
        "github": d.get("github") or "",
        "profileImage": d.get("profileImage") or "",
        "web": d.get("web") or "",
    }
