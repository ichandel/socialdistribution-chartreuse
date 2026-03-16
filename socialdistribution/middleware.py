from django.conf import settings


class SecurityHeadersMiddleware:
    """Attach explicit security headers for browser-delivered responses."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        csp_value = getattr(settings, "CONTENT_SECURITY_POLICY", "").strip()
        if csp_value:
            response["Content-Security-Policy"] = csp_value
        return response
