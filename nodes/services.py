from .models import RemoteNode

# Fixed username for outbound Basic Auth; receivers authenticate by shared password only.
NODE_BASIC_AUTH_USERNAME = "node"


def authenticate_remote_node(username, password):
    """Return active RemoteNode matching the shared password, else None.

    Username from Basic Auth is ignored; only the password must match an active
    RemoteNode row (unique per bilateral agreement between admins).
    """
    _ = username  # Basic Auth includes a username; we match on password only
    if not password:
        return None
    return (
        RemoteNode.objects.filter(
            password=password,
            is_active=True,
        )
        .order_by("id")
        .first()
    )
