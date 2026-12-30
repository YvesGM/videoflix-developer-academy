"""Validate uploaded video files and plain-text catalogue fields."""
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

from .constants import VIDEO_EXTENSIONS


def validate_video_file(upload):
    """Reject unsupported extensions, empty or excessively large files."""
    extension = Path(upload.name).suffix.lower().lstrip(".")
    if extension not in VIDEO_EXTENSIONS:
        raise ValidationError("Unsupported video file type.")
    if not 0 < upload.size <= settings.MAX_VIDEO_BYTES:
        raise ValidationError("Video file is empty or exceeds 2 GiB.")


def validate_plain_text(value):
    """Prevent markup in metadata rendered by the supplied frontend."""
    if "<" in value or ">" in value:
        raise ValidationError("Enter plain text without HTML markup.")
