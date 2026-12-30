"""DRF authentication using the Academy HttpOnly access cookie."""
from rest_framework_simplejwt.authentication import JWTAuthentication

from ..services import active_session


class CookieJWTAuthentication(JWTAuthentication):
    """Authenticate and enforce the revocable session for every request."""

    def authenticate(self, request):
        """Return the authenticated user and verified access token."""
        raw = request.COOKIES.get("access_token")
        if not raw:
            return None
        token = self.get_validated_token(raw)
        session = active_session(token)
        return session.user, token
