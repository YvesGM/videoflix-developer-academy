"""Generate an original short test video without external media."""
from .conversion import run_media_command


def generate_demo_clip(path):
    """Write a synthetic video with a silent audio stream to the given path."""
    run_media_command([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
        "testsrc2=size=320x180:rate=24", "-f", "lavfi", "-i",
        "anullsrc=r=44100:cl=stereo", "-t", "8", "-c:v", "libx264",
        "-threads", "1", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path),
    ])
