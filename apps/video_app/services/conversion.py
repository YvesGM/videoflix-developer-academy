"""FFmpeg and FFprobe calls for independent video-on-demand renditions."""
import json
import re
import subprocess
from pathlib import Path

from django.conf import settings

from ..constants import RESOLUTIONS, SEGMENT_DURATION

SEGMENT_PATTERN = re.compile(r"[0-9]{3,}\.ts")


def run_media_command(arguments):
    """Execute local media tooling without a shell or network protocols."""
    result = subprocess.run(
        arguments, capture_output=True, check=True, text=True,
        timeout=settings.FFMPEG_TIMEOUT,
    )
    return result.stdout


def probe_video(source):
    """Require a real video stream in the uploaded source."""
    output = run_media_command([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
        "-show_streams", "-show_format", "-of", "json", str(source),
    ])
    streams = json.loads(output).get("streams", [])
    if not any(stream["codec_type"] == "video" for stream in streams):
        raise ValueError("The uploaded file contains no video stream.")


def ffmpeg_input(source):
    """Build the common local-only FFmpeg input options."""
    return [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-protocol_whitelist", "file,pipe", "-i", str(source),
    ]


def scale_filter(width, height):
    """Fit the source into the requested canvas without distortion."""
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease:"
        f"force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
        "setsar=1"
    )


def video_options(resolution):
    """Return the H.264/AAC options for one centrally defined resolution."""
    width, height, bitrate = RESOLUTIONS[resolution]
    return [
        "-map", "0:v:0", "-map", "0:a:0?", "-vf", scale_filter(width, height),
        "-c:v", "libx264", "-threads", "2", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-b:v", bitrate,
        "-force_key_frames", f"expr:gte(t,n_forced*{SEGMENT_DURATION})",
        "-sc_threshold", "0", "-c:a", "aac", "-b:a", "128k",
    ]


def hls_options(directory):
    """Produce a finalized VOD playlist and numbered MPEG-TS segments."""
    return [
        "-f", "hls", "-hls_time", str(SEGMENT_DURATION),
        "-hls_playlist_type", "vod", "-hls_flags",
        "independent_segments+temp_file",
        "-hls_segment_filename", str(directory / "%03d.ts"),
        str(directory / "index.m3u8"),
    ]


def normalize_segment(line, directory):
    """Ensure every playlist segment is local and uses the API route."""
    if line.startswith("#") or not line:
        return line
    if not SEGMENT_PATTERN.fullmatch(line) or not (directory / line).is_file():
        raise ValueError("Invalid or missing HLS segment.")
    return f"{line}/"


def normalize_playlist(directory):
    """Write an Academy-compatible manifest with trailing segment slashes."""
    playlist = directory / "index.m3u8"
    lines = playlist.read_text(encoding="utf-8").splitlines()
    if not lines or "#EXT-X-ENDLIST" not in lines:
        raise ValueError("Incomplete HLS playlist.")
    converted = [normalize_segment(line, directory) for line in lines]
    if not any(line.endswith(".ts/") for line in converted):
        raise ValueError("HLS conversion produced no segments.")
    playlist.write_text("\n".join(converted) + "\n", encoding="utf-8")


def convert_resolution(source, output, resolution):
    """Convert the source into one validated HLS rendition."""
    directory = Path(output) / resolution
    directory.mkdir(parents=True, exist_ok=True)
    arguments = ffmpeg_input(source) + video_options(resolution)
    run_media_command(arguments + hls_options(directory))
    normalize_playlist(directory)


def convert_video(source, output):
    """Validate the source and build every required quality level."""
    probe_video(source)
    for resolution in RESOLUTIONS:
        convert_resolution(source, output, resolution)
