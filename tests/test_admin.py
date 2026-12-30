"""Verify the admin workflow used for all video uploads."""
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.auth_app.models import AuthSession
from apps.video_app.models import Video
from apps.video_app.services.storage import (
    cleanup_generation,
    hls_directory,
    source_directory,
    thumbnail_name,
)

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

    def create_delete_fixture(self):
        """Prepare a video with original, manifest and thumbnail files."""
        video = create_video("Admin delete")
        source = video.video_file.name
        self.addCleanup(cleanup_generation, source)
        directory = hls_directory(source)
        directory.mkdir()
        (directory / "index.m3u8").write_text("#EXTM3U")
        (directory / "000.ts").write_bytes(b"segment")
        thumbnail = Path(settings.MEDIA_ROOT) / thumbnail_name(source)
        thumbnail.parent.mkdir(parents=True, exist_ok=True)
        thumbnail.write_bytes(b"image")
        return video

    def test_admin_delete_video(self):
        """Delete a video through admin and remove all associated files."""
        video = self.create_delete_fixture()
        source = video.video_file.name
        url = reverse("admin:video_app_video_delete", args=[video.pk])
        thumbnail = Path(settings.MEDIA_ROOT) / thumbnail_name(source)
        self.assertEqual(self.client.get(url).status_code, 200)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(url, {"post": "yes"})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Video.objects.filter(pk=video.pk).exists())
        self.assertFalse(source_directory(source).exists())
        self.assertFalse(hls_directory(source).exists())
        self.assertFalse(thumbnail.exists())

    def test_non_staff_cannot_delete_video(self):
        """Reject deletion by an ordinary user and retain the source."""
        video = self.create_delete_fixture()
        self.client.force_login(make_user())
        url = reverse("admin:video_app_video_delete", args=[video.pk])
        response = self.client.post(url, {"post": "yes"})
        self.assertRedirects(response, f"{reverse('admin:login')}?next={url}",
                             fetch_redirect_response=False)
        self.assertTrue(Video.objects.filter(pk=video.pk).exists())
        self.assertTrue(source_directory(video.video_file.name).is_dir())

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
