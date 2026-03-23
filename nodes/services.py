from .models import RemoteNode


def authenticate_remote_node(username, password):
    """Return active RemoteNode matching Basic Auth credentials, else None."""
    if not username:
        return None
    return (
        RemoteNode.objects.filter(
            outbound_username=username,
            outbound_password=password,
            is_active=True,
        )
        .order_by("id")
        .first()
    )
