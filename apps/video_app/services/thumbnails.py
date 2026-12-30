"""Create a small public still image from the private source video."""
from pathlib import Path

from django.conf import settings

from .conversion import ffmpeg_input, run_media_command
from .storage import thumbnail_name


def generate_thumbnail(source_name, source):
    """Extract the first video frame and return its public relative path."""
    relative = thumbnail_name(source_name)
    output = Path(settings.MEDIA_ROOT) / relative
    output.parent.mkdir(parents=True, exist_ok=True)
    options = [
        "-map", "0:v:0", "-frames:v", "1",
        "-vf", "scale=640:-2", "-q:v", "3", str(output),
    ]
    run_media_command(ffmpeg_input(source) + options)
    if not output.is_file() or not output.stat().st_size:
        raise ValueError("No thumbnail was generated.")
    return relative
