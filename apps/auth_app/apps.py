"""Authentication domain configuration."""
from django.apps import AppConfig


class AuthAppConfig(AppConfig):
    """Register the account domain."""

    name = "apps.auth_app"
    verbose_name = "Accounts"
