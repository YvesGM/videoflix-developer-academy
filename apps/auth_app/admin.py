"""Administrative tools for user accounts and sessions."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import AuthSession, User


@admin.register(User)
class VideoflixUserAdmin(UserAdmin):
    """Display account activation status and allow standard user management."""

    list_display = ("username", "email", "is_active", "is_staff")
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Email", {"fields": ("email",)}),
    )


@admin.register(AuthSession)
class AuthSessionAdmin(admin.ModelAdmin):
    """Inspect sessions without disclosing raw JWTs."""

    list_display = ("id", "user", "created_at", "expires_at", "revoked")
    readonly_fields = ("id", "user", "created_at", "expires_at")
    list_filter = ("revoked",)

    def has_add_permission(self, request):
        """Disallow manually creating authentication sessions."""
        return False
