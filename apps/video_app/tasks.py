"""RQ conversion jobs with generation-aware publication and cleanup."""
import logging
from pathlib import Path

from django.conf import settings

from .models import Video
from .services.catalogue import invalidate_catalogue
from .services.conversion import convert_video
from .services.storage import cleanup_generation, cleanup_output, hls_directory
from .services.thumbnails import generate_thumbnail

logger = logging.getLogger(__name__)


def matching_video(video_id, source_name):
    """Resolve only the specific source generation for this job."""
    return Video.objects.filter(pk=video_id, video_file=source_name)


def claim_job(video_id, source_name):
    """Prevent duplicate conversion jobs from claiming the same source."""
    return matching_video(video_id, source_name).filter(
        processing_status=Video.Status.PENDING,
    ).update(processing_status=Video.Status.PROCESSING, processing_error="")


def finish_job(video_id, source_name, thumbnail):
    """Publish only if the original generation still belongs to the video."""
    updated = matching_video(video_id, source_name).update(
        processing_status=Video.Status.READY, thumbnail=thumbnail,
        processing_error="",
    )
    if not updated:
        cleanup_generation(source_name)
    invalidate_catalogue()


def fail_job(video_id, source_name, error):
    """Keep the original for retry and record a safe processing failure."""
    cleanup_output(source_name)
    updated = matching_video(video_id, source_name).update(
        processing_status=Video.Status.FAILED,
        processing_error=f"Conversion failed ({type(error).__name__}).",
    )
    if not updated:
        cleanup_generation(source_name)
    invalidate_catalogue()


def process_video(video_id, source_name):
    """Convert all renditions in RQ and publish only complete results."""
    if not claim_job(video_id, source_name):
        return
    source = Path(settings.PRIVATE_MEDIA_ROOT) / source_name
    try:
        convert_video(source, hls_directory(source_name))
        thumbnail = generate_thumbnail(source_name, source)
        finish_job(video_id, source_name, thumbnail)
    except Exception as error:
        logger.exception("Video conversion failed for video %s", video_id)
        fail_job(video_id, source_name, error)
        raise
