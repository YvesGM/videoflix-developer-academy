"""Authenticated catalogue, playlist and segment API views."""
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from ..services.catalogue import cached_catalogue
from ..services.conversion import SEGMENT_PATTERN
from ..services.streaming import stream_file
from .serializers import VideoSerializer


class VideoListView(APIView):
    """Return the unpaginated newest-first catalogue of ready videos."""

    def get(self, request):
        """Build absolute thumbnail URLs with the current request host."""
        catalogue = []
        for video in cached_catalogue(VideoSerializer):
            item = dict(video)
            if item["thumbnail_url"]:
                item["thumbnail_url"] = request.build_absolute_uri(
                    item["thumbnail_url"],
                )
            catalogue.append(item)
        return Response(catalogue)


class ManifestView(APIView):
    """Stream the selected quality's HLS media playlist."""

    def get(self, request, movie_id, resolution):
        """Serve the m3u8 manifest only to authenticated users."""
        return stream_file(
            movie_id, resolution, "index.m3u8",
            "application/vnd.apple.mpegurl",
        )


class SegmentView(APIView):
    """Stream an individual protected MPEG-TS video segment."""

    def get(self, request, movie_id, resolution, segment):
        """Serve the selected segment only after JWT validation."""
        if not SEGMENT_PATTERN.fullmatch(segment):
            raise NotFound("Segment not found.")
        return stream_file(movie_id, resolution, segment, "video/MP2T")
