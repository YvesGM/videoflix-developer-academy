"""Thin HTTP handlers for the documented account endpoints."""
import django_rq
from django.db import transaction
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from ..services import (
    activate_account,
    issue_tokens,
    reset_password,
    revoke_session,
    validate_refresh,
)
from ..tasks import send_activation_email, send_reset_email
from ..tokens import activation_token
from ..utils import clear_token_cookies, set_token_cookie
from .serializers import (
    INVALID_INPUT,
    EmailSerializer,
    LoginSerializer,
    PasswordSerializer,
    RegistrationSerializer,
)


class PublicView(APIView):
    """Allow account lifecycle operations without an access cookie."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get_authenticate_header(self, request):
        """Preserve the documented HTTP 401 status."""
        return "Cookie"


class RegistrationView(PublicView):
    """Create an inactive user and schedule activation mail."""

    def post(self, request):
        """Return the Academy registration response."""
        serializer = RegistrationSerializer(data=request.data)
        if not serializer.is_valid():
            raise ValidationError({"detail": INVALID_INPUT})
        user = serializer.save()
        token = activation_token.make_token(user)
        transaction.on_commit(
            lambda: django_rq.enqueue(send_activation_email, user.pk, token),
        )
        return Response({
            "user": {"id": user.pk, "email": user.email}, "token": token,
        }, status=status.HTTP_201_CREATED)


class ActivationView(PublicView):
    """Activate a registered account using the email link."""

    def get(self, request, uidb64, token):
        """Activate or return a generic invalid-token response."""
        activate_account(uidb64, token)
        return Response({"message": "Account successfully activated."})


def login_response(user):
    """Create the session and set both cookies on the documented response."""
    access, refresh = issue_tokens(user)
    response = Response({
        "detail": "Login successful",
        "user": {"id": user.pk, "username": user.email},
    })
    set_token_cookie(response, "access_token", access)
    set_token_cookie(response, "refresh_token", refresh)
    return response


class LoginView(PublicView):
    """Issue a revocable cookie-based JWT session."""

    def post(self, request):
        """Authenticate an active user and set both cookies."""
        serializer = LoginSerializer(
            data=request.data, context={"request": request},
        )
        if not serializer.is_valid():
            raise AuthenticationFailed(INVALID_INPUT)
        return login_response(serializer.validated_data["user"])


def refresh_cookie(request):
    """Return the required refresh cookie or raise HTTP 400."""
    raw = request.COOKIES.get("refresh_token")
    if not raw:
        raise ValidationError({"detail": "Refresh token is required."})
    return raw


class TokenRefreshView(PublicView):
    """Renew the access token using a valid refresh cookie."""

    def post(self, request):
        """Set a new access cookie and return the documented response."""
        refresh = validate_refresh(refresh_cookie(request))
        access = refresh.access_token
        response = Response({
            "detail": "Token refreshed", "access": str(access),
        })
        set_token_cookie(response, "access_token", access)
        return response


class LogoutView(PublicView):
    """Revoke the refresh session and delete both cookies."""

    def post(self, request):
        """Return success only after revoking the session."""
        revoke_session(refresh_cookie(request))
        response = Response({
            "detail": "Logout successful! All tokens will be deleted. "
                      "Refresh token is now invalid.",
        })
        clear_token_cookies(response)
        return response


class PasswordResetView(PublicView):
    """Accept password-reset requests without account enumeration."""

    def post(self, request):
        """Schedule the same background operation for every valid email."""
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        django_rq.enqueue(send_reset_email, serializer.validated_data["email"])
        return Response({
            "detail": "An email has been sent to reset your password.",
        })


class PasswordConfirmView(PublicView):
    """Complete password changes with the emailed one-time token."""

    def post(self, request, uidb64, token):
        """Validate and replace the old password."""
        serializer = PasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reset_password(uidb64, token, serializer)
        return Response({
            "detail": "Your Password has been successfully reset.",
        })
