"""Verify the optional synthetic demo management command."""
import shutil
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from apps.video_app.models import Video
from apps.video_app.services.storage import cleanup_generation


class DemoTests(TestCase):
    """Ensure the optional seed command uses the normal upload lifecycle."""

    def test_demo_command(self):
        """Generate one real original test clip and avoid duplicate seeds."""
        if not shutil.which("ffmpeg"):
            self.skipTest("FFmpeg is required.")
        with patch("apps.video_app.signals.django_rq.enqueue") as enqueue:
            with self.captureOnCommitCallbacks(execute=True):
                call_command("seed_demo_video", stdout=StringIO())
        video = Video.objects.get()
        self.addCleanup(cleanup_generation, video.video_file.name)
        self.assertGreater(video.video_file.size, 0)
        enqueue.assert_called_once()
        call_command("seed_demo_video", stdout=StringIO())
        self.assertEqual(Video.objects.count(), 1)
