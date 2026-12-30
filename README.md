# Videoflix — Django REST API

Backend-only implementation of the Developer Academy Videoflix assignment.
The supplied frontend remains unchanged: [project.Videoflix](https://github.com/YvesGM/project.Videoflix).
The original [Academy Docker setup](https://github.com/YvesGM/material.videoflix-docker-files)
is preserved, including its Nginx configuration and entrypoint.

## Quickstart (Docker)

Prerequisites: Docker Engine/Desktop with Compose v2, Git and a browser.
Use Linux, macOS or Windows with Docker Desktop/WSL2. No host Python,
PostgreSQL, Redis or FFmpeg installation is required.

From this repository root:

```bash
cp .env.example .env
```

Generate two random values (one for SECRET_KEY and one for DB_PASSWORD)
using a local password manager or, if available, `openssl rand -hex 32`.
Edit **.env** and replace these two placeholders plus
`DJANGO_SUPERUSER_PASSWORD` with a strong password. Set the preferred admin
email and username. Keep the Academy variable names and service hosts.
The console email backend is the default for local end-to-end testing.

```bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs -f backend
```

Wait until migrations, static collection, the RQ worker and Gunicorn are
ready. The original entrypoint creates the superuser automatically if the
configured username is not present. Changing its environment password
doesn't change an existing user's password; use
`docker compose exec backend python manage.py changepassword admin`.

Open [Django Admin](http://127.0.0.1:8000/admin/) and sign in with the
configured **username** and password. Regular API accounts authenticate
with email. In Videos → Add video, upload an authorized MP4/MOV/MKV/WebM
(or AVI/M4V), add title, description and category, then save. The worker
automatically produces the thumbnail and all three renditions. Refresh the
admin list until status is Ready. Failed conversions can be retried using
the admin action. A ready video is necessary to run streaming tests.

Alternatively create an original synthetic demo, without external media:

```bash
docker compose exec backend python manage.py seed_demo_video
docker compose logs -f backend
```

Then run the separate Academy frontend from its repository root with VS Code
Live Server (port 5500). Use **127.0.0.1** consistently for both frontend
and backend (not a mix of localhost and 127.0.0.1). The frontend's existing
API URL is already correct. No frontend assets are bundled in this backend.

Test registration using your local email address. Open the activation URL
from the backend console logs (or the received email), log in and watch the
demo in all three qualities. The reset email link opens the supplied
password confirmation page.

## Configuration and email

The preserved `.env.template` is the Academy's original sample. Use
`.env.example` for the additional app settings, with the original variable
names retained. Never commit your populated `.env`.

For real email delivery, set in .env:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=your-smtp-provider
EMAIL_PORT=587
EMAIL_HOST_USER=your-account
EMAIL_HOST_PASSWORD=your-provider-app-password
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
DEFAULT_FROM_EMAIL=your-verified-sender
```

Use the SMTP provider's actual settings, never enable both TLS and SSL.
Recreate the backend after modifying environment variables:

```bash
docker compose up -d --force-recreate backend
```

Activation and reset mail are background jobs. Console delivery prints the
complete email only for local testing; it is not internet email. If mail
delivery fails, check `docker compose logs backend` and the SMTP settings.
Password reset can be requested again. For an inactive account whose mail
failed, activate via the documented demo token for local testing or remove
the inactive test account in admin and register again.

The frontend URL and allowed origins are configured via FRONTEND_URL and
CSRF_TRUSTED_ORIGINS. The frontend refreshes access every 20 minutes, so the
default access lifetime is 30 minutes; refresh lifetime is 7 days.
Token validity for activation/reset is one hour by default
(PASSWORD_RESET_TIMEOUT seconds).

## REST endpoints

All API paths are under `/api/`. See the accompanying Postman collection
for exact example requests and responses. Access and refresh JWTs live in
HttpOnly cookies; do not use a Bearer token in the frontend.

| Method | Path | Success | Authentication |
| --- | --- | ---: | --- |
| POST | /api/register/ | 201 | None |
| GET | /api/activate/{uidb64}/{token}/ | 200 | None |
| POST | /api/login/ | 200 | None |
| POST | /api/logout/ | 200 | Refresh cookie |
| POST | /api/token/refresh/ | 200 | Refresh cookie |
| POST | /api/password_reset/ | 200 | None |
| POST | /api/password_confirm/{uidb64}/{token}/ | 200 | None |
| GET | /api/video/ | 200 | Access cookie |
| GET | /api/video/{movie_id}/{resolution}/index.m3u8 | 200 | Access cookie |
| GET | /api/video/{movie_id}/{resolution}/{segment}/ | 200 | Access cookie |

Registration accepts email, password and confirmed_password. Login accepts
email and password. Refresh/logout require an empty body and a valid refresh
cookie. Password reset accepts email; confirmation accepts new_password and
confirm_password. The catalogue is a newest-first array of ready video
metadata containing id, created_at, title, description, thumbnail_url and
category. Playlists are VOD M3U8 and segments MPEG-TS, not JSON.
The manifest path intentionally has no trailing slash; segment paths do.

## Verification

Run the following inside the running Docker stack:

```bash
docker compose exec -T backend ruff check .
docker compose exec -T backend python scripts/check_source.py
docker compose exec -T backend python manage.py check
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend coverage run manage.py test --settings=core.test_settings -v 2
docker compose exec -T backend coverage report -m
```

Tests use a separate Django-created PostgreSQL database, Redis databases
14/15 and temporary storage. The production/normal development DB remains
PostgreSQL. For a limited offline unit-test fallback only, use
VIDEOFLIX_TEST_LOCAL=1 with core.test_settings; that fallback does not verify
PostgreSQL or Redis. Never use test settings for running the application.

Import both files in [postman/](postman/) and follow
[docs/testing.md](docs/testing.md) for the full runner workflow, including
the real email reset token handoff. The official Academy PM tests must still
be run by the reviewer/student if supplied separately.

## Structure and requirements

- [Architecture](docs/architecture.md)
- [Requirement matrix](docs/requirements-matrix.md)
- [Testing and Postman](docs/testing.md)
- [Executed verification and remaining checks](docs/verification.md)

The original Docker files were copied from the supplied fork. The
backend.entrypoint.sh Git executable bit is set so the source bind mount
does not override the image's chmod. Its byte content is unchanged.

## Scope and important notes

This is a local educational backend, not a production streaming service.
The Academy has not specified a video upload API or adaptive automatic
quality-selection frontend; the admin upload and manual 480p/720p/1080p
selector implement its contract. The Academy register response exposes
the activation token for demonstration. It therefore is not sufficient proof
of email ownership for a real public service; public deployment would need
a revised contract. Legal pages and attribution are in the separate
frontend and must be completed for public deployment. Use only material
you are authorized to upload and transcode.

The unchanged Academy Compose uses floating postgres/redis/nginx images,
Gunicorn --reload and the original startup process. It is not a hardened
production deployment. Original uploads and HLS are private inside
`web/media/` (bind-mounted project storage), not Nginx's public `media/`
volume; only thumbnails are published. Back up the DB, private directory
and thumbnail volume together. Do not remove private media while a job is
running. `docker compose down` retains data; `down -v` destroys named
volumes, including PostgreSQL data and thumbnails.
