import logging

import requests

logger = logging.getLogger(__name__)


def post_to_inbox(remote_node, author_fqid, payload):
    """POST a JSON payload to a remote author's inbox using the node's credentials."""
    inbox_url = f"{author_fqid.rstrip('/')}/inbox"
    try:
        resp = requests.post(
            inbox_url,
            json=payload,
            auth=(remote_node.outbound_username, remote_node.outbound_password),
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
        logger.warning("Inbox POST %s failed: %s", inbox_url, exc)
        return None


def get_remote_resource(remote_node, url):
    """GET a JSON resource from a remote node."""
    try:
        resp = requests.get(
            url,
            auth=(remote_node.outbound_username, remote_node.outbound_password),
            timeout=10,
        )
        if resp.status_code == 200:
            return resp.json()
    except requests.RequestException as exc:
        logger.warning("GET %s failed: %s", url, exc)
    return None
