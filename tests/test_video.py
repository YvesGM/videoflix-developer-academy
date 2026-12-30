"""Video catalogue, file lifecycle, HLS access and conversion tests."""

import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.video_app.admin import retry_video
from apps.video_app.models import Video
from apps.video_app.services.catalogue import invalidate_catalogue
from apps.video_app.services.storage import (
    cleanup_generation,
    hls_directory,
    source_directory,
    thumbnail_name,
)
from apps.video_app.tasks import process_video
from apps.video_app.validators import validate_plain_text, validate_video_file

from .helpers import create_video, login, make_user, sample_video_file


class VideoAPITests(APITestCase):
    """Exercise exact catalogue and protected HLS file endpoints."""

    def setUp(self):
        """Create a ready film and an unpublished upload."""
        cache.clear()
        make_user()
        self.video = create_video()
        self.source = self.video.video_file.name
        self.addCleanup(cleanup_generation, self.source)
        self.make_ready()
        pending = create_video("Pending")
        self.addCleanup(cleanup_generation, pending.video_file.name)

    def make_ready(self):
        """Create small fixture playlist and segment files for HTTP tests."""
        for quality in ("480p", "720p", "1080p"):
            directory = hls_directory(self.source) / quality
            directory.mkdir(parents=True)
            (directory / "index.m3u8").write_text("#EXTM3U\n000.ts/\n")
            (directory / "000.ts").write_bytes(b"segment")
        Video.objects.filter(pk=self.video.pk).update(
            processing_status=Video.Status.READY,
            thumbnail=thumbnail_name(self.source),
        )

    def test_unauthenticated(self):
        """Block catalogue, manifest and segment requests without JWTs."""
        base = f"/api/video/{self.video.pk}/480p/"
        for path in ("/api/video/", base + "index.m3u8", base + "000.ts/"):
            self.assertEqual(self.client.get(path).status_code, 401)

    def test_catalogue_contract(self):
        """Return just published records with exact fields and absolute URL."""
        login(self.client)
        response = self.client.get("/api/video/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        item = response.data[0]
        self.assertEqual(set(item), {
            "id", "created_at", "title", "description",
            "thumbnail_url", "category",
        })
        self.assertEqual(item["id"], self.video.pk)
        url = item["thumbnail_url"]
        self.assertTrue(url.startswith("http://testserver/media/"))

    def test_cache_invalidation(self):
        """Invalidate catalogue metadata after an updated record commits."""
        login(self.client)
        self.assertEqual(
            self.client.get("/api/video/").data[0]["title"], "Test Film"
        )
        self.video.refresh_from_db()
        self.video.title = "Updated"
        with self.captureOnCommitCallbacks(execute=True):
            self.video.save()
        self.assertEqual(
            self.client.get("/api/video/").data[0]["title"], "Updated"
        )

    def test_newest_first(self):
        """Sort ready records newest first without pagination."""
        older = self.video
        newest = create_video("Newest")
        self.addCleanup(cleanup_generation, newest.video_file.name)
        Video.objects.filter(pk=newest.pk).update(
            processing_status=Video.Status.READY
        )
        invalidate_catalogue()
        login(self.client)
        self.assertEqual(
            [item["id"] for item in self.client.get("/api/video/").data],
            [newest.pk, older.pk],
        )

    def test_all_renditions(self):
        """Serve the specified MIME types and real binary response bytes."""
        login(self.client)
        for quality in ("480p", "720p", "1080p"):
            path = f"/api/video/{self.video.pk}/{quality}/"
            manifest = self.client.get(path + "index.m3u8")
            self.assertEqual(
                manifest["Content-Type"], "application/vnd.apple.mpegurl"
            )
            self.assertIn(b"000.ts/", b"".join(manifest.streaming_content))
            segment = self.client.get(path + "000.ts/")
            self.assertEqual(segment["Content-Type"], "video/MP2T")
            self.assertEqual(b"".join(segment.streaming_content), b"segment")
            self.assertEqual(segment["Cache-Control"], "private, no-store")

    def test_not_found_and_traversal(self):
        """Return 404 for invalid resolution, segments and missing records."""
        login(self.client)
        base = f"/api/video/{self.video.pk}/"
        for route in ("4k/index.m3u8", "480p/999.ts/", "480p/source.mp4/",
                      "480p/../", "480p/index.m3u8/"):
            with self.subTest(route=route):
                response = self.client.get(base + route)
                self.assertEqual(response.status_code, 404)
        missing = self.client.get("/api/video/99999/480p/index.m3u8")
        self.assertEqual(missing.status_code, 404)

    def test_private_storage_not_exposed(self):
        """Direct media URLs cannot expose protected source or HLS files."""
        direct = f"/media/{self.source}"
        self.assertEqual(self.client.get(direct).status_code, 404)
        direct = f"/private-media/{self.source}"
        self.assertEqual(self.client.get(direct).status_code, 404)


class VideoLifecycleTests(TestCase):
    """Exercise transactional signals, retry and deletion."""

    def setUp(self):
        """Isolate cached state and mock background dispatch."""
        cache.clear()
        self.patcher = patch("apps.video_app.signals.django_rq.enqueue")
        self.enqueue = self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def upload(self):
        """Save an upload and execute post-commit callbacks."""
        with self.captureOnCommitCallbacks(execute=True):
            video = create_video()
        self.addCleanup(cleanup_generation, video.video_file.name)
        return video

    def test_upload_and_update(self):
        """Queue once on upload, not for metadata-only edits."""
        video = self.upload()
        self.assertEqual(video.processing_status, Video.Status.PENDING)
        self.enqueue.assert_called_once()
        with self.captureOnCommitCallbacks(execute=True):
            video.title = "Changed"
            video.save()
        self.enqueue.assert_called_once()

    def test_replace_source(self):
        """Delete the old generation and schedule a new one."""
        video = self.upload()
        old = source_directory(video.video_file.name)
        with self.captureOnCommitCallbacks(execute=True):
            video.video_file = SimpleUploadedFile("new.mp4", b"new")
            video.save()
        self.addCleanup(cleanup_generation, video.video_file.name)
        self.assertFalse(old.exists())
        self.assertEqual(self.enqueue.call_count, 2)
        self.assertEqual(video.processing_status, Video.Status.PENDING)

    def test_delete_removes_files(self):
        """Delete original, thumbnail and derived HLS after commit."""
        video = self.upload()
        source = video.video_file.name
        directory = hls_directory(source)
        directory.mkdir()
        (directory / "index.m3u8").write_text("#EXTM3U")
        thumbnail = Path(settings.MEDIA_ROOT) / thumbnail_name(source)
        thumbnail.parent.mkdir(parents=True, exist_ok=True)
        thumbnail.write_bytes(b"image")
        with self.captureOnCommitCallbacks(execute=True):
            video.delete()
        self.assertFalse(directory.exists())
        self.assertFalse(thumbnail.exists())

    def test_queue_failure_and_retry(self):
        """Record queue failure and permit requeue without replacing source."""
        self.enqueue.side_effect = RuntimeError("offline")
        video = self.upload()
        video.refresh_from_db()
        self.assertEqual(video.processing_status, Video.Status.FAILED)
        self.enqueue.side_effect = None
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(retry_video(video), 1)
        video.refresh_from_db()
        self.assertEqual(video.processing_status, Video.Status.PENDING)

    def test_invalid_uploads(self):
        """Reject unsupported types and unsafe plain-text markup."""
        for upload in (
            SimpleUploadedFile("file.exe", b"x"),
            SimpleUploadedFile("empty.mp4", b""),
        ):
            with self.assertRaises(ValidationError):
                validate_video_file(upload)
        with self.assertRaises(ValidationError):
            validate_plain_text("<script>bad</script>")


class ConversionTests(TestCase):
    """Use real FFmpeg, with no external media or network access."""

    def setUp(self):
        """Skip only if FFmpeg is unavailable and prepare test storage."""
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("FFmpeg/FFprobe are required for media integration.")
        cache.clear()

    def upload_generated(self):
        """Save an original generated clip for all three HLS encodings."""
        with TemporaryDirectory() as directory:
            sample = sample_video_file(Path(directory) / "sample.mp4")
            video = create_video(payload=sample.read_bytes())
        self.addCleanup(cleanup_generation, video.video_file.name)
        return video

    def test_actual_conversion(self):
        """Generate all renditions, a thumbnail and publish the video."""
        video = self.upload_generated()
        process_video(video.pk, video.video_file.name)
        video.refresh_from_db()
        self.assertEqual(video.processing_status, Video.Status.READY)
        self.assertTrue(Path(video.thumbnail.path).is_file())
        self.assert_renditions(video)
        process_video(video.pk, video.video_file.name)
        self.assertEqual(
            Video.objects.get(pk=video.pk).processing_status,
            Video.Status.READY,
        )

    def assert_renditions(self, video):
        """Verify the manifest and segment resolution using FFprobe."""
        for quality, height in (("480p", 480), ("720p", 720), ("1080p", 1080)):
            directory = hls_directory(video.video_file.name) / quality
            manifest = (directory / "index.m3u8").read_text()
            self.assertIn("#EXT-X-ENDLIST", manifest)
            self.assertIn("000.ts/", manifest)
            self.assertIn(str(height), self.probe_height(directory / "000.ts"))

    def probe_height(self, path):
        """Read the video stream height using FFprobe."""
        return subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=height", "-of", "csv=p=0", str(path),
        ], text=True)

    def test_invalid_source_fails(self):
        """Keep the original and hide the failed upload from the catalogue."""
        video = create_video(payload=b"not a video")
        self.addCleanup(cleanup_generation, video.video_file.name)
        with self.assertRaises(subprocess.CalledProcessError):
            process_video(video.pk, video.video_file.name)
        video.refresh_from_db()
        self.assertEqual(video.processing_status, Video.Status.FAILED)
        self.assertTrue(Path(video.video_file.path).is_file())
        self.assertFalse(hls_directory(video.video_file.name).exists())
