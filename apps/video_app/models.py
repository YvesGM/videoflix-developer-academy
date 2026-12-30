"""Video metadata and processing lifecycle."""
from django.db import models

from .services.storage import private_storage, source_upload_path
from .validators import validate_plain_text, validate_video_file


class Video(models.Model):
    """Store one source video and its published catalogue metadata."""

    class Status(models.TextChoices):
        """Track asynchronous conversion progress."""

        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    title = models.CharField(max_length=200, validators=[validate_plain_text])
    description = models.TextField(validators=[validate_plain_text])
    category = models.CharField(
        max_length=80, validators=[validate_plain_text],
    )
    video_file = models.FileField(
        upload_to=source_upload_path, storage=private_storage,
        validators=[validate_video_file],
    )
    thumbnail = models.ImageField(upload_to="thumbnails/", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    processing_status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING,
        db_index=True,
    )
    processing_error = models.CharField(max_length=300, blank=True)

    class Meta:
        """Expose readable admin labels and newest-first ordering."""

        ordering = ["-created_at", "-id"]
        verbose_name = "video"
        verbose_name_plural = "videos"

    def __str__(self):
        """Return the video title for the admin interface."""
        return self.title
