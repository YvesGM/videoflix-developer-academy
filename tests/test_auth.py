"""Academy authentication endpoints, validation and token security."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.auth_app.models import AuthSession
from apps.auth_app.tasks import send_activation_email, send_reset_email
from apps.auth_app.tokens import activation_token

from .helpers import (
    EMAIL,
    NEW_PASSWORD,
    PASSWORD,
    credentials,
    login,
    make_user,
    replacement,
    signup,
    uid_for,
)

User = get_user_model()


class RegistrationTests(APITestCase):
    """Verify inactive registration, generic errors and activation."""

    def register(self, payload=None):
        """Create a user and capture the scheduled mail callback."""
        with patch("apps.auth_app.api.views.django_rq.enqueue") as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(
                    "/api/register/", payload or signup()
                )
        return response, enqueue

    def test_registration_contract(self):
        """Return the exact response and schedule one activation email."""
        response, enqueue = self.register()
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email=EMAIL)
        self.assertFalse(user.is_active)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(
            response.data["user"], {"id": user.pk, "email": EMAIL}
        )
        enqueue.assert_called_once_with(
            send_activation_email, user.pk, response.data["token"],
        )

    def test_duplicate_email(self):
        """Reject a case-insensitive duplicate with a generic error."""
        make_user()
        response, enqueue = self.register(signup(EMAIL.upper()))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(User.objects.count(), 1)
        enqueue.assert_not_called()

    def test_invalid_registration(self):
        """Reject missing, malformed, mismatching and weak credentials."""
        for data in (
            {},
            signup("not-email"),
            signup(password="123"),
            {**signup(), "confirmed_password": "different"},
        ):
            with self.subTest(data=data):
                response = self.client.post("/api/register/", data)
                self.assertEqual(response.status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_activation(self):
        """Allow one activation and reject reuse."""
        response, _ = self.register()
        user = User.objects.get(email=EMAIL)
        path = f"/api/activate/{uid_for(user)}/{response.data['token']}/"
        self.assertEqual(login(self.client).status_code, 401)
        self.assertEqual(
            self.client.get(path).data,
            {"message": "Account successfully activated."},
        )
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertEqual(self.client.get(path).status_code, 400)
        self.assertEqual(login(self.client).status_code, 200)

    def test_invalid_activation(self):
        """Reject malformed or unrelated activation credentials."""
        user = make_user(active=False)
        for uid, token in (
            ("bad", "bad"),
            (uid_for(user), "bad"),
            (uid_for(user), default_token_generator.make_token(user)),
        ):
            response = self.client.get(f"/api/activate/{uid}/{token}/")
            self.assertEqual(response.status_code, 400)

    @override_settings(PASSWORD_RESET_TIMEOUT=-1)
    def test_expired_activation(self):
        """Reject activation after the configured token expiry."""
        user = make_user(active=False)
        token = activation_token.make_token(user)
        path = f"/api/activate/{uid_for(user)}/{token}/"
        self.assertEqual(self.client.get(path).status_code, 400)

    def test_email_rendering(self):
        """Check the real multipart activation email and inline logo."""
        user = make_user(active=False)
        token = activation_token.make_token(user)
        send_activation_email(user.pk, token)
        message = mail.outbox[0]
        self.assertEqual(message.to, [EMAIL])
        self.assertIn(
            f"activate.html?uid={uid_for(user)}&token={token}", message.body
        )
        self.assertIn("Activate account", message.alternatives[0].content)
        self.assertIn("cid:videoflix-logo", message.alternatives[0].content)
        self.assertEqual(len(message.attachments), 1)


class LoginTests(APITestCase):
    """Verify documented cookie JWT issuance and revocation."""

    def setUp(self):
        """Create an active account."""
        self.user = make_user()

    def test_login_contract(self):
        """Return the user data and both secure-by-scope HttpOnly cookies."""
        response = login(self.client)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data, {"detail": "Login successful",
                            "user": {"id": self.user.pk, "username": EMAIL}},
        )
        for name in ("access_token", "refresh_token"):
            self.assertTrue(response.cookies[name]["httponly"])
            self.assertEqual(response.cookies[name]["path"], "/api/")
            self.assertEqual(response.cookies[name]["samesite"], "Lax")

    def test_generic_login_errors(self):
        """Use identical failure responses for unknown or wrong credentials."""
        wrong = login(self.client, password="wrong")
        unknown = login(self.client, email="unknown@example.test")
        self.assertEqual(wrong.status_code, 401)
        self.assertEqual(wrong.data, unknown.data)

    def test_refresh_and_logout(self):
        """Refresh, blacklist the old refresh and reject a replayed access."""
        login(self.client)
        access = self.client.cookies["access_token"].value
        refresh = self.client.cookies["refresh_token"].value
        response = self.client.post("/api/token/refresh/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertEqual(self.client.post("/api/logout/").status_code, 200)
        self.client.cookies["access_token"] = access
        self.client.cookies["refresh_token"] = refresh
        self.assertEqual(self.client.get("/api/video/").status_code, 401)
        refreshed = self.client.post("/api/token/refresh/")
        self.assertEqual(refreshed.status_code, 401)

    def test_logout_without_access(self):
        """Allow logout with a valid refresh even when the access is absent."""
        login(self.client)
        del self.client.cookies["access_token"]
        result = self.client.post("/api/logout/")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.cookies["access_token"].value, "")
        self.assertEqual(result.cookies["refresh_token"].value, "")
        self.assertTrue(AuthSession.objects.get().revoked)

    def test_missing_and_invalid_refresh(self):
        """Distinguish missing and malformed tokens."""
        for endpoint in ("/api/logout/", "/api/token/refresh/"):
            self.assertEqual(self.client.post(endpoint).status_code, 400)
        self.client.cookies["refresh_token"] = "invalid"
        for endpoint in ("/api/logout/", "/api/token/refresh/"):
            self.assertEqual(self.client.post(endpoint).status_code, 401)

    def test_origin_guard(self):
        """Cross-origin mutation cannot use the cookie session."""
        for origin, expected in (("https://evil.test", 403),
                                 ("http://127.0.0.1:5500", 200)):
            response = self.client.post(
                "/api/login/", credentials(), HTTP_ORIGIN=origin,
            )
            self.assertEqual(response.status_code, expected)

    def test_browser_missing_origin(self):
        """Reject browser mutation with missing Origin metadata."""
        response = self.client.post(
            "/api/login/",
            credentials(),
            HTTP_SEC_FETCH_SITE="same-site",
        )
        self.assertEqual(response.status_code, 403)

    @override_settings(COOKIE_SECURE=True)
    def test_https_cookie_configuration(self):
        """Use Secure cookies when HTTPS is configured."""
        response = login(self.client)
        self.assertTrue(response.cookies["access_token"]["secure"])


class PasswordResetTests(APITestCase):
    """Verify reset email privacy and one-time password replacement."""

    def setUp(self):
        """Create an active user and a purpose-specific reset link."""
        self.user = make_user()
        self.token = default_token_generator.make_token(self.user)
        self.path = f"/api/password_confirm/{uid_for(self.user)}/{self.token}/"

    def test_reset_request_privacy(self):
        """Queue the same operation for existing and unknown users."""
        with patch("apps.auth_app.api.views.django_rq.enqueue") as enqueue:
            known = self.client.post("/api/password_reset/", {"email": EMAIL})
            unknown = self.client.post(
                "/api/password_reset/",
                {"email": "unknown@example.test"},
            )
        self.assertEqual(known.status_code, 200)
        self.assertEqual(known.data, unknown.data)
        self.assertEqual(enqueue.call_count, 2)

    def test_password_change(self):
        """Revoke old sessions, reject replay and accept the new password."""
        login(self.client)
        result = self.client.post(self.path, replacement())
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data, {
            "detail": "Your Password has been successfully reset.",
        })
        self.assertEqual(self.client.get("/api/video/").status_code, 401)
        replay = self.client.post(self.path, replacement())
        self.assertEqual(replay.status_code, 400)
        self.assertEqual(login(self.client).status_code, 401)
        updated = login(self.client, password=NEW_PASSWORD)
        self.assertEqual(updated.status_code, 200)

    def test_reset_validation(self):
        """Reject mismatched, weak or invalid-token password changes."""
        for data in (
            {},
            replacement("123"),
            {**replacement(), "confirm_password": "different"},
        ):
            self.assertEqual(
                self.client.post(self.path, data).status_code, 400
            )
        path = f"/api/password_confirm/{uid_for(self.user)}/invalid/"
        self.assertEqual(
            self.client.post(path, replacement()).status_code, 400
        )

    def test_email_delivery(self):
        """Send a real reset multipart email only to a valid active user."""
        send_reset_email("unknown@example.test")
        self.assertEqual(len(mail.outbox), 0)
        send_reset_email(EMAIL)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertIn(
            f"confirm_password.html?uid={uid_for(self.user)}", message.body
        )
        self.assertIn("Reset password", message.alternatives[0].content)
