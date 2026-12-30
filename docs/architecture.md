# Architecture

## Composition

The original Academy Compose services are db (PostgreSQL), redis, backend
(Django + RQ worker + Gunicorn) and web (Nginx). The backend entrypoint
collects static files, runs migrations, creates an admin if needed, starts
the default RQ queue's worker and starts Gunicorn. No replacement Docker
or Nginx configuration is introduced. Python 3.12 and FFmpeg are installed
by the original Alpine Dockerfile. The supplied frontend runs separately.

- core/: Django configuration and root routing
- apps/auth_app/: accounts, activation/reset, cookie JWT authentication,
  revocable sessions, emails and origin guard
- apps/video_app/: metadata, upload admin, upload/deletion signals, RQ jobs,
  FFmpeg and file streaming services
- tests/: functional and integration tests
- scripts/check_source.py: source convention check (generated migrations
  are excluded from physical line/docstring rules)

## Persistence

User extends AbstractUser. The username is retained for compatibility
with the supplied superuser bootstrap; email is unique case-insensitively
at database level. Normal registrations use normalized email for username
and email. Passwords are stored only as Django hashes. AuthSession binds
a refresh/access JWT via sid and tracks revocation and expiry. SimpleJWT
maintains the refresh-token blacklist. Video stores title, description,
category, source reference, thumbnail reference, timestamps, status and
safe processing error.

The Video model orders by created_at DESC and id DESC. The REST catalogue
does not paginate and represents only Ready records. Redis caches the
serialized catalogue for 300 seconds without host-specific absolute URLs.
Every list call first authenticates, then builds thumbnail URLs from the
request. Save/delete and conversion completion invalidate the cache.

## Account lifecycle

Registration validates credentials, creates an inactive account, generates
a purpose-specific activation token and queues delivery on commit.
Activation/reset links point to the existing pages and carry uid/token query
parameters. Django's default password reset token generator and a separate
activation generator bind the tokens to account state and expiration.
Activation and password confirmation lock the user inside a transaction
to prevent concurrent reuse. Both emails use the supplied design cues and
Academy logo as an inline PNG (derived from EmailTemplates_Backend/Logo.svg).
Plain text and HTML alternatives use the same local link.

JWT access cookies last 30 minutes by default (frontend refresh interval
is 20 minutes). Refresh lasts seven days. Cookies use the /api/ path,
HttpOnly, SameSite=Lax and Secure for HTTPS deployments. Browser POSTs
must have an allowlisted Origin; a non-browser client without Origin or
Fetch Metadata is supported for Postman. No auth is required for public
account endpoints; logout/refresh require a valid refresh cookie even if
the access token is expired. Logout blacklists refresh and revokes the
session; password replacement revokes all prior sessions.

The Academy's documented registration success returns an activation token.
This demonstration contract cannot verify email ownership against an
adversarial API client and is unsuitable for a production service. No
password-reset token is returned by its request endpoint.

## Media storage and processing

Nginx's unchanged /media/ alias would otherwise bypass authentication.
Public thumbnails therefore live under MEDIA_ROOT (media/thumbnails).
Original uploads and HLS live in PRIVATE_MEDIA_ROOT (web/media, excluded
by the original Docker build ignore and Git). This directory is retained by
the Academy source bind mount and must be backed up with PostgreSQL and
the named thumbnail volume. There is no public private-media route.

Each source upload gets a UUID generation directory:

```text
web/media/originals/<generation>/source.mp4
web/media/originals/<generation>/hls/480p/index.m3u8
web/media/originals/<generation>/hls/720p/index.m3u8
web/media/originals/<generation>/hls/1080p/index.m3u8
media/thumbnails/<generation>.jpg
```

Pre-save prepares a Pending new generation, post-save enqueues it after
commit, and post-delete removes all its files after commit. Metadata-only
changes don't transcode again. A worker atomically claims the matching
Pending generation. FFprobe verifies a video stream; FFmpeg creates three
H.264/AAC VOD renditions and MPEG-TS segments using local-only protocols,
separate argument lists, a timeout and aligned keyframes. Preserve the
aspect ratio within each quality canvas, and create a public JPEG still.
Playlist segment URIs end in .ts/ to match the supplied frontend's API.
The API returns per-resolution **media** playlists, not a multi-bitrate
master manifest, because the unchanged frontend selects a quality directly.

Only complete conversions transition to Ready. Failed jobs remove derived
files and preserve the original for retry. The admin retry action queues
failed uploads again. Replaced/deleted generations cannot be republished by
an old worker. A worker force-killed outside Python may leave a Processing
record; check the worker/RQ logs before recovering it administratively.
The original queue has a 900s job timeout; large/slow videos may require
shorter source clips for this educational configuration.

The streaming views validate quality and numeric segment filename, locate
only a ready generation, check confinement and existence, and stream with
FileResponse and no-store private cache policy. There are no direct video
or original file links. Metadata is plain text; title/description are
HTML-escaped for the Academy frontend's innerHTML consumers.

## Technical references

- Django email: https://docs.djangoproject.com/en/5.2/topics/email/
- Django transactions: https://docs.djangoproject.com/en/5.2/topics/db/transactions/
- Django RQ: https://github.com/rq/django-rq
- FFmpeg format/HLS options: https://ffmpeg.org/ffmpeg-formats.html#hls-2
- SimpleJWT: https://django-rest-framework-simplejwt.readthedocs.io/
- Docker setup: https://github.com/YvesGM/material.videoflix-docker-files
