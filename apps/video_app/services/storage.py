"""Manage private source/HLS directories and public thumbnails."""
import shutil
import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage


def private_storage():
    """Use a storage root that the Academy Nginx alias cannot expose."""
    return FileSystemStorage(
        location=settings.PRIVATE_MEDIA_ROOT, base_url="/private-media/",
    )


def source_upload_path(instance, filename):
    """Give each uploaded source an isolated generation directory."""
    suffix = Path(filename).suffix.lower()
    return f"originals/{uuid.uuid4().hex}/source{suffix}"


def source_directory(source_name):
    """Resolve only a managed source generation within private storage."""
    root = Path(settings.PRIVATE_MEDIA_ROOT).resolve() / "originals"
    source = (root.parent / source_name).resolve()
    if source.parent.parent != root or not source.name.startswith("source."):
        raise ValueError("Invalid source generation path.")
    return source.parent


def hls_directory(source_name):
    """Return the private HLS output root for the specified generation."""
    return source_directory(source_name) / "hls"


def thumbnail_name(source_name):
    """Derive a public thumbnail filename from the source generation."""
    return f"thumbnails/{source_directory(source_name).name}.jpg"


def cleanup_generation(source_name):
    """Remove an obsolete source, all its renditions and its thumbnail."""
    if source_name:
        shutil.rmtree(source_directory(source_name), ignore_errors=True)
        thumbnail = Path(settings.MEDIA_ROOT) / thumbnail_name(source_name)
        thumbnail.unlink(missing_ok=True)


def cleanup_output(source_name):
    """Remove incomplete derived files while keeping the original upload."""
    shutil.rmtree(hls_directory(source_name), ignore_errors=True)
    thumbnail = Path(settings.MEDIA_ROOT) / thumbnail_name(source_name)
    thumbnail.unlink(missing_ok=True)
