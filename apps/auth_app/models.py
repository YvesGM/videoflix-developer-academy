"""Email-enabled user accounts and revocable JWT sessions."""
import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    """Keep the Academy admin username and use email for API login."""

    username = models.CharField(max_length=254, unique=True)
    email = models.EmailField(unique=True)

    class Meta:
        """Enforce case-insensitive email uniqueness."""

        verbose_name = "user"
        verbose_name_plural = "users"
        constraints = [
            models.UniqueConstraint(Lower("email"), name="unique_user_email"),
        ]
        ordering = ["id"]

    def __str__(self):
        """Return the account email address."""
        return self.email


class AuthSession(models.Model):
    """Track a JWT pair so logout immediately revokes access."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    revoked = models.BooleanField(default=False)

    class Meta:
        """Provide administrative labels and stable ordering."""

        verbose_name = "authentication session"
        verbose_name_plural = "authentication sessions"
        ordering = ["-created_at"]

    def __str__(self):
        """Identify the session without exposing its tokens."""
        return str(self.pk)
