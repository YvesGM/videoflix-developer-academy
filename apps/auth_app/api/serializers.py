"""Validation and response serialization for the account API."""
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers

User = get_user_model()
INVALID_INPUT = "Please check your input and try again."


def validate_strength(password, user):
    """Apply configured Django password validators."""
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(INVALID_INPUT) from exc


class RegistrationSerializer(serializers.Serializer):
    """Accept an email address and matching strong passwords."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirmed_password = serializers.CharField(
        write_only=True, trim_whitespace=False,
    )

    def validate(self, attrs):
        """Normalize and validate registration without exposing accounts."""
        email = attrs["email"].lower()
        if (attrs["password"] != attrs["confirmed_password"]
                or User.objects.filter(email__iexact=email).exists()):
            raise serializers.ValidationError(INVALID_INPUT)
        validate_strength(attrs["password"], User(email=email, username=email))
        attrs["email"] = email
        return attrs

    def create(self, validated_data):
        """Persist an inactive user and handle concurrent duplicates."""
        email = validated_data["email"]
        try:
            with transaction.atomic():
                return User.objects.create_user(
                    username=email, email=email, is_active=False,
                    password=validated_data["password"],
                )
        except IntegrityError as exc:
            raise serializers.ValidationError(INVALID_INPUT) from exc


class LoginSerializer(serializers.Serializer):
    """Validate an email and password without identifying account failures."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        """Authenticate using the email-associated Django username."""
        email = attrs["email"].lower()
        account = User.objects.filter(email__iexact=email).first()
        user = authenticate(
            request=self.context.get("request"),
            username=account.username if account else email,
            password=attrs["password"],
        )
        if not account or not user or account.pk != user.pk:
            raise serializers.ValidationError(INVALID_INPUT)
        attrs["user"] = user
        return attrs


class EmailSerializer(serializers.Serializer):
    """Validate the email for password reset."""

    email = serializers.EmailField()


class PasswordSerializer(serializers.Serializer):
    """Validate a matching replacement password."""

    new_password = serializers.CharField(
        write_only=True, trim_whitespace=False,
    )
    confirm_password = serializers.CharField(
        write_only=True, trim_whitespace=False,
    )

    def validate(self, attrs):
        """Reject different passwords."""
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError(INVALID_INPUT)
        return attrs

    def validate_for_user(self, user):
        """Apply password strength checks against the resolved user."""
        validate_strength(self.validated_data["new_password"], user)
