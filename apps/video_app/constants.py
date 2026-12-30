"""Central HLS renditions and catalogue cache settings."""
RESOLUTIONS = {
    "480p": (854, 480, "1000k"),
    "720p": (1280, 720, "2500k"),
    "1080p": (1920, 1080, "4500k"),
}
SEGMENT_DURATION = 4
CATALOGUE_CACHE_KEY = "video-catalogue-v1"
VIDEO_EXTENSIONS = {"mp4", "mov", "mkv", "webm", "avi", "m4v"}
