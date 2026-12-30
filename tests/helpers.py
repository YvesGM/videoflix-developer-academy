"""Shared fixtures for API, admin and actual media tests."""

import subprocess
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from apps.video_app.models import Video

PASSWORD = "Example!Safe-4826"
NEW_PASSWORD = "Another!Safe-6492"
EMAIL = "member@example.test"


def make_user(email=EMAIL, active=True):
    """Create an account without scheduling any email."""
    return get_user_model().objects.create_user(
        username=email,
        email=email,
        password=PASSWORD,
        is_active=active,
    )


def uid_for(user):
    """Encode the user identifier exactly as in the Academy links."""
    return urlsafe_base64_encode(force_bytes(user.pk))


def credentials(email=EMAIL, password=PASSWORD):
    """Return login credentials in the documented format."""
    return {"email": email, "password": password}


def signup(email=EMAIL, password=PASSWORD):
    """Return the complete registration payload."""
    return {**credentials(email, password), "confirmed_password": password}


def replacement(password=NEW_PASSWORD):
    """Return the complete password confirmation payload."""
    return {"new_password": password, "confirm_password": password}


def login(client, email=EMAIL, password=PASSWORD):
    """Log in via the API so JWT checks run for subsequent requests."""
    return client.post("/api/login/", credentials(email, password))


def sample_video_file(path):
    """Generate an original two-second synthetic video using FFmpeg."""
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
        "testsrc2=size=320x180:rate=24", "-f", "lavfi", "-i",
        "anullsrc=r=44100:cl=stereo", "-t", "2", "-c:v", "libx264",
        "-threads", "1", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path),
    ], check=True, capture_output=True)
    return Path(path)


def create_video(title="Test Film", payload=b"fake source"):
    """Save an upload; test callers control the queue dispatch."""
    return Video.objects.create(
        title=title,
        description="A test film.",
        category="Drama",
        video_file=SimpleUploadedFile("clip.mp4", payload),
    )
