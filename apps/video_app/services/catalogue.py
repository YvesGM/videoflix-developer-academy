"""Cache ready video metadata independently of authentication."""
from django.conf import settings
from django.core.cache import cache

from ..constants import CATALOGUE_CACHE_KEY
from ..models import Video


def invalidate_catalogue():
    """Remove cached catalogue data following committed changes."""
    cache.delete(CATALOGUE_CACHE_KEY)


def ready_videos():
    """Return only fully processed videos in the model's newest-first order."""
    return Video.objects.filter(processing_status=Video.Status.READY)


def cached_catalogue(serializer_class):
    """Cache serialized metadata without request-specific absolute URLs."""
    return cache.get_or_set(
        CATALOGUE_CACHE_KEY, lambda: serializer_class(
            ready_videos(), many=True,
        ).data, timeout=settings.VIDEO_CACHE_SECONDS,
    )
