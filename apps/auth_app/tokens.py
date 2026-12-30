"""Purpose-specific account activation tokens."""
from django.contrib.auth.tokens import PasswordResetTokenGenerator


class ActivationTokenGenerator(PasswordResetTokenGenerator):
    """Bind the activation token to the account activation state."""

    key_salt = "videoflix.account.activation"

    def _make_hash_value(self, user, timestamp):
        """Invalidate a token following activation or password rotation."""
        value = super()._make_hash_value(user, timestamp)
        return f"{value}{user.is_active}"


activation_token = ActivationTokenGenerator()
