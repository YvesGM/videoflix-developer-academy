"""Resolve protected HLS files without exposing arbitrary filesystem paths."""
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import NotFound

from ..constants import RESOLUTIONS
from .catalogue import ready_videos
from .conversion import SEGMENT_PATTERN
from .storage import hls_directory


def requested_file(movie_id, resolution, name):
    """Resolve an allowed file inside a ready video's HLS directory."""
    if resolution not in RESOLUTIONS:
        raise NotFound("Video or resolution not found.")
    if name != "index.m3u8" and not SEGMENT_PATTERN.fullmatch(name):
        raise NotFound("Segment not found.")
    video = get_object_or_404(ready_videos(), pk=movie_id)
    root = hls_directory(video.video_file.name).resolve()
    path = (root / resolution / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise NotFound("Video file not found.")
    return path


def stream_file(movie_id, resolution, name, content_type):
    """Stream the requested file privately, without buffering it in memory."""
    path = requested_file(movie_id, resolution, name)
    try:
        response = FileResponse(path.open("rb"), content_type=content_type)
    except FileNotFoundError as exc:
        raise NotFound("Video file not found.") from exc
    response["Cache-Control"] = "private, no-store"
    return response
