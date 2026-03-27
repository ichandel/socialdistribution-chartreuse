import logging

import requests

from .services import NODE_BASIC_AUTH_USERNAME

logger = logging.getLogger(__name__)


def post_to_inbox(remote_node, author_fqid, payload):
    """POST a JSON payload to a remote author's inbox using the node's credentials."""
    inbox_url = f"{author_fqid.rstrip('/')}/inbox"
    password = (remote_node.password or "").strip()
    auth = (NODE_BASIC_AUTH_USERNAME, password)
    # Heroku apps on Eco plans can take a few seconds to cold-start.
    # Retry once with a longer timeout before giving up.
    for attempt in (1, 2):
        try:
            resp = requests.post(
                inbox_url,
                json=payload,
                auth=auth,
                timeout=10,
            )
            if resp.status_code >= 400:
                body = (resp.text or "")[:500]
                logger.warning(
                    "Inbox POST %s returned %s body=%r",
                    inbox_url,
                    resp.status_code,
                    body,
                )
            return resp
        except requests.RequestException as exc:
            if attempt == 2:
                logger.warning("Inbox POST %s failed: %s", inbox_url, exc)
                return None
            logger.warning(
                "Inbox POST %s attempt %s failed: %s; retrying once",
                inbox_url,
                attempt,
                exc,
            )


def get_remote_resource(remote_node, url):
    """GET a JSON resource from a remote node."""
    try:
        resp = requests.get(
            url,
            auth=(NODE_BASIC_AUTH_USERNAME, remote_node.password),
            timeout=10,
        )
        if resp.status_code == 200:
            return resp.json()
    except requests.RequestException as exc:
        logger.warning("GET %s failed: %s", url, exc)
    return None
