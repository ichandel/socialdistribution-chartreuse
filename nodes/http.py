import logging
import os

import requests

logger = logging.getLogger(__name__)


def _sender_url():
    """Best-effort: return this node's base URL for use as the 'from' address in logs."""
    return (os.getenv("BASE_URL") or os.getenv("NODE_BASE_URL") or "http://127.0.0.1:8000").rstrip("/") + "/"


def _log_outbound(method, receiver_url, payload, resp, error_detail=""):
    """Write a RequestLog row for an outbound call without crashing the caller."""
    try:
        from .models import RequestLog

        if resp is not None:
            status_code = resp.status_code
            succeeded = status_code < 400
            detail = "" if succeeded else (resp.text or "")[:500]
        else:
            status_code = None
            succeeded = False
            detail = error_detail

        RequestLog.objects.create(
            direction=RequestLog.DIRECTION_OUTBOUND,
            method=method.upper(),
            sender_url=_sender_url(),
            receiver_url=receiver_url,
            payload=payload if isinstance(payload, (dict, list)) else None,
            status=RequestLog.STATUS_SUCCESS if succeeded else RequestLog.STATUS_FAILURE,
            http_status_code=status_code,
            error_detail=detail,
        )
    except Exception as exc:  # never break real requests due to logging
        logger.warning("RequestLog write failed: %s", exc)


def post_to_inbox(remote_node, author_fqid, payload):
    """POST a JSON payload to a remote author's inbox using the node's credentials."""
    inbox_url = f"{author_fqid.rstrip('/')}/inbox"
    username = (remote_node.username or "").strip()
    password = (remote_node.password or "").strip()
    auth = (username, password)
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
            _log_outbound("POST", inbox_url, payload, resp)
            return resp
        except requests.RequestException as exc:
            if attempt == 2:
                logger.warning("Inbox POST %s failed: %s", inbox_url, exc)
                _log_outbound("POST", inbox_url, payload, None, error_detail=str(exc))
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
            auth=(
                (remote_node.username or "").strip(),
                (remote_node.password or "").strip(),
            ),
            timeout=10,
        )
        _log_outbound("GET", url, None, resp)
        if resp.status_code == 200:
            return resp.json()
    except requests.RequestException as exc:
        logger.warning("GET %s failed: %s", url, exc)
        _log_outbound("GET", url, None, None, error_detail=str(exc))
    return None
