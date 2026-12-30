"""Protect cookie-based API mutations without modifying Academy JavaScript."""
from django.conf import settings
from django.http import JsonResponse

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def allowed_origin(request):
    """Require trusted browser origins and allow non-browser API clients."""
    origin = request.headers.get("Origin")
    if origin is not None:
        return origin in settings.FRONTEND_ORIGINS
    return request.headers.get("Sec-Fetch-Site") is None


class ApiOriginMiddleware:
    """Reject untrusted browser-origin mutations before DRF handles them."""

    def __init__(self, get_response):
        """Store the downstream handler."""
        self.get_response = get_response

    def __call__(self, request):
        """Validate unsafe API requests and pass other traffic through."""
        unsafe = (request.path.startswith("/api/")
                  and request.method not in SAFE_METHODS)
        if unsafe and not allowed_origin(request):
            return JsonResponse({"detail": "Untrusted origin."}, status=403)
        return self.get_response(request)
