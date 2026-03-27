from .models import RemoteNode


def authenticate_remote_node(username, password):
    """Return active RemoteNode matching Basic Auth username and password, else None."""
    if not username or not password:
        return None
    return (
        RemoteNode.objects.filter(
            username=username,
            password=password,
            is_active=True,
        )
        .order_by("id")
        .first()
    )
