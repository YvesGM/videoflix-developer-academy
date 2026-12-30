"""Video upload, processing inspection and retry administration."""
from django import forms
from django.contrib import admin, messages
from django.db import transaction

from .models import Video
from .services.catalogue import invalidate_catalogue
from .signals import enqueue_conversion


class VideoAdminForm(forms.ModelForm):
    """Use a plain upload widget, not a public source-file hyperlink."""

    class Meta:
        """Select all editable model fields and a non-linking file widget."""

        model = Video
        fields = ("title", "description", "category", "video_file")
        widgets = {"video_file": forms.FileInput}


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    """Manage uploads, metadata and conversion failures."""

    form = VideoAdminForm
    list_display = ("title", "category", "processing_status", "created_at")
    list_filter = ("category", "processing_status")
    search_fields = ("title", "description")
    readonly_fields = (
        "thumbnail", "processing_status", "processing_error",
        "created_at", "updated_at", "source_name",
    )
    actions = ("retry_failed",)

    @admin.display(description="Original file")
    def source_name(self, obj):
        """Show the stored source name without linking to a private file."""
        return obj.video_file.name if obj and obj.video_file else "-"

    @admin.action(description="Retry failed video conversions")
    def retry_failed(self, request, queryset):
        """Reset failed jobs and schedule them after commit."""
        count = 0
        for video in queryset.filter(processing_status=Video.Status.FAILED):
            with transaction.atomic():
                count += retry_video(video)
        self.message_user(
            request, f"Queued {count} video(s).", messages.SUCCESS,
        )


def retry_video(video):
    """Atomically claim a failed video for a new conversion attempt."""
    count = Video.objects.filter(
        pk=video.pk, processing_status=Video.Status.FAILED,
    ).update(processing_status=Video.Status.PENDING, processing_error="")
    if count:
        transaction.on_commit(
            lambda: enqueue_conversion(video.pk, video.video_file.name),
        )
        transaction.on_commit(invalidate_catalogue)
    return count
