"""Verify the admin workflow used for all video uploads."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.auth_app.models import AuthSession
from apps.video_app.models import Video
from apps.video_app.services.storage import cleanup_generation

from .helpers import PASSWORD, create_video, make_user


class AdminTests(TestCase):
    """Test admin authorization and documented video management."""

    def setUp(self):
        """Create a superuser using the supplied entrypoint's signature."""
        self.admin = get_user_model().objects.create_superuser(
            username="admin", email="admin@example.test", password=PASSWORD,
        )
        self.client.force_login(self.admin)

    def test_create_video(self):
        """Upload a file using the admin form and schedule conversion."""
        url = reverse("admin:video_app_video_add")
        with patch("apps.video_app.signals.django_rq.enqueue") as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(url, {
                    "title": "Admin film", "description": "Test",
                    "category": "Drama",
                    "video_file": SimpleUploadedFile("clip.mp4", b"video"),
                })
        self.assertEqual(response.status_code, 302)
        video = Video.objects.get(title="Admin film")
        self.addCleanup(cleanup_generation, video.video_file.name)
        enqueue.assert_called_once()

    def test_non_staff_denied(self):
        """Prevent ordinary accounts from accessing Django administration."""
        self.client.force_login(make_user())
        response = self.client.get(reverse("admin:video_app_video_add"))
        self.assertEqual(response.status_code, 302)

    def test_session_read_only_creation(self):
        """Ensure sessions cannot be manually added through the admin."""
        response = self.client.get(reverse("admin:auth_app_authsession_add"))
        self.assertEqual(response.status_code, 403)

    def test_model_labels(self):
        """Provide useful model string representations."""
        self.assertEqual(str(self.admin), "admin@example.test")
        session = AuthSession(user=self.admin)
        self.assertEqual(str(session), str(session.pk))
        self.assertEqual(str(Video(title="Film")), "Film")

    def test_retry_action(self):
        """Retry a failed video through the actual admin form action."""
        video = create_video()
        self.addCleanup(cleanup_generation, video.video_file.name)
        Video.objects.filter(pk=video.pk).update(processing_status="failed")
        url = reverse("admin:video_app_video_changelist")
        with patch("apps.video_app.signals.django_rq.enqueue") as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(url, {
                    "action": "retry_failed", "_selected_action": video.pk,
                })
        self.assertEqual(response.status_code, 302)
        enqueue.assert_called_once()
