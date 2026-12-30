"""Account operations and session JWT lifecycle."""
from datetime import datetime, timezone

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.utils import timezone as django_timezone
from django.utils.http import urlsafe_base64_decode
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AuthSession
from .tokens import activation_token

User = get_user_model()
INVALID_TOKEN = "Invalid or expired token."


def token_user(uid, token, generator, active):
    """Lock and validate an account and a purpose-specific token."""
    try:
        pk = int(urlsafe_base64_decode(uid).decode())
        user = User.objects.select_for_update().get(pk=pk, is_active=active)
    except (ValueError, OverflowError, TypeError, User.DoesNotExist) as exc:
        raise ValidationError({"detail": INVALID_TOKEN}) from exc
    if not generator.check_token(user, token):
        raise ValidationError({"detail": INVALID_TOKEN})
    return user


@transaction.atomic
def activate_account(uid, token):
    """Activate an account only once using a valid activation token."""
    user = token_user(uid, token, activation_token, False)
    user.is_active = True
    user.save(update_fields=["is_active"])


@transaction.atomic
def reset_password(uid, token, serializer):
    """Validate a reset token, update the password and revoke sessions."""
    user = token_user(uid, token, default_token_generator, True)
    serializer.validate_for_user(user)
    user.set_password(serializer.validated_data["new_password"])
    user.save(update_fields=["password"])
    AuthSession.objects.filter(user=user).update(revoked=True)


def active_session(token):
    """Resolve the matching unrevoked, unexpired authenticated session."""
    try:
        return AuthSession.objects.select_related("user").get(
            pk=token["sid"], user_id=token["user_id"], revoked=False,
            expires_at__gt=django_timezone.now(), user__is_active=True,
        )
    except (AuthSession.DoesNotExist, KeyError, ValueError) as exc:
        raise AuthenticationFailed(INVALID_TOKEN) from exc


@transaction.atomic
def issue_tokens(user):
    """Create the session and return its access and refresh JWTs."""
    refresh = RefreshToken.for_user(user)
    expiry = datetime.fromtimestamp(refresh["exp"], tz=timezone.utc)
    session = AuthSession.objects.create(user=user, expires_at=expiry)
    refresh["sid"] = str(session.pk)
    return refresh.access_token, refresh


def validate_refresh(raw):
    """Check the refresh signature, blacklist and session."""
    try:
        refresh = RefreshToken(raw)
    except TokenError as exc:
        raise AuthenticationFailed(INVALID_TOKEN) from exc
    active_session(refresh)
    return refresh


@transaction.atomic
def revoke_session(raw):
    """Blacklist the refresh JWT and immediately revoke its session."""
    refresh = validate_refresh(raw)
    refresh.blacklist()
    AuthSession.objects.filter(pk=refresh["sid"]).update(revoked=True)
