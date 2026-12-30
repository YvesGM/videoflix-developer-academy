"""Video domain configuration."""
from django.apps import AppConfig


class VideoAppConfig(AppConfig):
    """Connect video upload and deletion lifecycle signals."""

    name = "apps.video_app"
    verbose_name = "Videos"

    def ready(self):
        """Register signal handlers during Django initialization."""
        from . import signals  # noqa: F401
