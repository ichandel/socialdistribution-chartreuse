import json
import logging
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)

GITHUB_API = "https://api.github.com"


def extract_github_username(github_url):
    """Parse a GitHub profile URL or plain username and return the username, or None."""
    if not github_url:
        return None
    url = github_url.strip().rstrip("/")
    if "github.com" in url:
        path = urlparse(url).path.strip("/")
        parts = path.split("/")
        if parts and parts[0]:
            return parts[0]
        return None
    # Treat as a plain username if there's no slash
    if "/" not in url:
        return url
    return None


def _describe_event(event):
    """Map a GitHub event dict to a (title, content) tuple, or None to skip it."""
    etype = event.get("type", "")
    repo = (event.get("repo") or {}).get("name", "")
    payload = event.get("payload") or {}

    if etype == "PushEvent":
        branch = (payload.get("ref") or "").replace("refs/heads/", "")
        commits = payload.get("size", 0)
        title = f"Pushed {commits} commit(s) to {repo}"
        content = (
            f"Pushed {commits} commit(s) to **{branch}** in "
            f"[{repo}](https://github.com/{repo})."
        )
        return title, content

    if etype == "CreateEvent":
        ref_type = payload.get("ref_type", "")
        ref = payload.get("ref") or ""
        title = f"Created {ref_type} in {repo}"
        suffix = f" **{ref}**" if ref else ""
        content = f"Created {ref_type}{suffix} in [{repo}](https://github.com/{repo})."
        return title, content

    if etype == "IssuesEvent":
        action = payload.get("action", "")
        issue = payload.get("issue") or {}
        issue_title = issue.get("title", "")
        issue_url = issue.get("html_url", "")
        title = f"{action.capitalize()} issue in {repo}"
        content = (
            f"{action.capitalize()} issue: [{issue_title}]({issue_url}) "
            f"in [{repo}](https://github.com/{repo})."
        )
        return title, content

    if etype == "IssueCommentEvent":
        issue = payload.get("issue") or {}
        issue_title = issue.get("title", "")
        comment_url = (payload.get("comment") or {}).get("html_url", "")
        title = f"Commented on issue in {repo}"
        content = (
            f"Commented on [{issue_title}]({comment_url}) "
            f"in [{repo}](https://github.com/{repo})."
        )
        return title, content

    if etype == "PullRequestEvent":
        action = payload.get("action", "")
        pr = payload.get("pull_request") or {}
        pr_title = pr.get("title", "")
        pr_url = pr.get("html_url", "")
        title = f"{action.capitalize()} pull request in {repo}"
        content = (
            f"{action.capitalize()} pull request: [{pr_title}]({pr_url}) "
            f"in [{repo}](https://github.com/{repo})."
        )
        return title, content

    if etype == "WatchEvent":
        title = f"Starred {repo}"
        content = f"Starred [{repo}](https://github.com/{repo})."
        return title, content

    if etype == "ForkEvent":
        forkee = (payload.get("forkee") or {}).get("full_name", "")
        title = f"Forked {repo}"
        content = (
            f"Forked [{repo}](https://github.com/{repo}) "
            f"to [{forkee}](https://github.com/{forkee})."
        )
        return title, content

    return None


def fetch_public_events(username):
    """Call the GitHub public events API for username. Returns a list of event dicts or []."""
    url = f"{GITHUB_API}/users/{username}/events/public?per_page=30"
    req = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "SocialDistribution/1.0",
        },
    )
    try:
        with urlopen(req, timeout=10) as resp:
            return json.loads(resp.read())
    except URLError as exc:
        logger.warning("GitHub events fetch failed for %s: %s", username, exc)
        return []
    except Exception as exc:
        logger.warning("Unexpected error fetching GitHub events for %s: %s", username, exc)
        return []


def sync_author_github(author):
    """Fetch GitHub events for author and create Entry rows for unseen events.

    Skips events already tracked by source_id to prevent duplicates.
    Returns the number of new entries created.
    """
    from entries.models import Entry
    from django.utils.dateparse import parse_datetime

    username = extract_github_username(author.github)
    if not username:
        return 0

    events = fetch_public_events(username)
    created = 0

    for event in events:
        event_id = event.get("id")
        if not event_id:
            continue

        source_id = f"github_{event_id}"
        if Entry.objects.filter(source_id=source_id).exists():
            continue

        result = _describe_event(event)
        if result is None:
            continue

        title, content = result

        published_at = None
        created_at_str = event.get("created_at")
        if created_at_str:
            published_at = parse_datetime(created_at_str)

        kwargs = dict(
            author=author,
            title=title[:200],
            content=content,
            content_type="text/markdown",
            visibility="PUBLIC",
            source_id=source_id,
        )
        if published_at:
            kwargs["published_at"] = published_at

        Entry.objects.create(**kwargs)
        created += 1

    return created
