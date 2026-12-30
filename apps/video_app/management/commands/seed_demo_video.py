"""Create a synthetic video for the Academy dashboard and API tests."""
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files import File
from django.core.management.base import BaseCommand

from ...models import Video
from ...services.demo import generate_demo_clip

TITLE = "Videoflix synthetic demo"


def create_demo():
    """Generate an upload and let normal signals schedule its conversion."""
    with TemporaryDirectory() as directory:
        path = Path(directory) / "demo.mp4"
        generate_demo_clip(path)
        with path.open("rb") as source:
            return Video.objects.create(
                title=TITLE, description="Original generated test pattern.",
                category="Demo", video_file=File(source, name="demo.mp4"),
            )


class Command(BaseCommand):
    """Generate an optional demo video without downloading protected media."""

    help = "Queue a synthetic test video through the normal upload pipeline."

    def handle(self, *args, **options):
        """Create a demo only if one is not already present."""
        video = Video.objects.filter(title=TITLE).first()
        if video:
            self.stdout.write(f"Demo already exists: {video.pk}")
            return
        video = create_demo()
        self.stdout.write(f"Demo upload created: {video.pk}")
