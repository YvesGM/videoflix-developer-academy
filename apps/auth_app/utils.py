"""Cookie and account-link helpers."""
from django.conf import settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework_simplejwt.settings import api_settings

COOKIE_NAMES = ("access_token", "refresh_token")


def set_token_cookie(response, name, token):
    """Set a session JWT in an HttpOnly cookie."""
    lifetime = (api_settings.ACCESS_TOKEN_LIFETIME if name == "access_token"
                else api_settings.REFRESH_TOKEN_LIFETIME)
    response.set_cookie(
        name, str(token), max_age=int(lifetime.total_seconds()),
        httponly=True, secure=settings.COOKIE_SECURE, samesite="Lax",
        path="/api/",
    )


def clear_token_cookies(response):
    """Delete both cookies using the same scope as issuance."""
    for name in COOKIE_NAMES:
        response.delete_cookie(name, path="/api/", samesite="Lax")


def account_link(user, token, page):
    """Link to the exact frontend page and query parameters."""
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    return f"{settings.FRONTEND_URL}/pages/auth/{page}?uid={uid}&token={token}"
