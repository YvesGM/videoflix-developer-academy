"""Schedule new uploads and clean obsolete files after database commit."""
import django_rq
from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Video
from .services.catalogue import invalidate_catalogue
from .services.storage import cleanup_generation
from .tasks import process_video


def enqueue_conversion(video_id, source_name):
    """Queue conversion and report queue failures in the admin."""
    try:
        django_rq.enqueue(process_video, video_id, source_name)
    except Exception:
        Video.objects.filter(pk=video_id, video_file=source_name).update(
            processing_status=Video.Status.FAILED,
            processing_error="Queue unavailable. Retry conversion in admin.",
        )
        invalidate_catalogue()


@receiver(pre_save, sender=Video)
def prepare_source(sender, instance, **kwargs):
    """Prepare a fresh source generation before the database save."""
    old = (sender.objects.filter(pk=instance.pk).first()
           if instance.pk else None)
    changed = not old or not instance.video_file._committed
    instance._source_changed = changed
    instance._old_source = old.video_file.name if old and changed else ""
    if changed:
        instance.processing_status = Video.Status.PENDING
        instance.processing_error = ""
        instance.thumbnail = ""


@receiver(post_save, sender=Video)
def schedule_source(sender, instance, **kwargs):
    """Invalidate the catalogue and enqueue only new source generations."""
    transaction.on_commit(invalidate_catalogue)
    if getattr(instance, "_source_changed", False) and instance.video_file:
        video_id, source = instance.pk, instance.video_file.name
        transaction.on_commit(lambda: enqueue_conversion(video_id, source))
    old = getattr(instance, "_old_source", "")
    if old and old != instance.video_file.name:
        transaction.on_commit(lambda: cleanup_generation(old))


@receiver(post_delete, sender=Video)
def delete_source(sender, instance, **kwargs):
    """Remove source and derived files after committed deletion."""
    name = instance.video_file.name
    transaction.on_commit(lambda: cleanup_generation(name))
    transaction.on_commit(invalidate_catalogue)
