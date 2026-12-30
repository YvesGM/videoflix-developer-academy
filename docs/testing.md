# Testing and review checklist

## Run backend checks inside the official Docker setup

Start the stack following README.md. Run from the repository root:

```bash
docker compose exec -T backend ruff check .
docker compose exec -T backend python scripts/check_source.py
docker compose exec -T backend python manage.py check
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend coverage run manage.py test --settings=core.test_settings -v 2
docker compose exec -T backend coverage report -m
```

The test settings use Django's separate PostgreSQL test DB, in-memory email,
isolated Redis DBs 14 (queue) and 15 (cache), and a temporary media root.
Do not use these Redis databases for application data. No production DB
writes are required. FFmpeg tests create original synthetic videos and
check all three real output heights with FFprobe. Integration failures
must be investigated, not ignored.
The invalid-source regression intentionally logs an FFprobe failure;
it must finish with an `ok` result and the overall suite must pass.

If Docker is not present but PostgreSQL, Redis and FFmpeg are installed,
use a Python 3.12 virtual environment, install requirements.txt, configure
DB_HOST/DB_PORT and REDIS_HOST/REDIS_PORT/REDIS_LOCATION to dedicated test
services and run the same Python commands. For restricted environments
only, VIDEOFLIX_TEST_LOCAL=1 falls back to in-memory SQLite and local cache
inside core.test_settings; results do not prove PostgreSQL/Redis behavior.

## Postman

1. Start Docker and wait for one Ready video. For repeatability run
   `docker compose exec backend python manage.py seed_demo_video` and
   check admin / logs until the RQ worker finishes.
2. Keep the console mail backend for dummy accounts (example.test).
3. Import **Videoflix.postman_collection.json** and
   **Videoflix.postman_environment.json** from postman/. Select Videoflix
   Local. base_url has no trailing slash. Keep the Postman cookie jar
   enabled, and clear stale cookies for 127.0.0.1 before a new run. Enable
   the runner's variable persistence option if present so the generated
   test account remains available for the final folder.
4. Run the entire collection. Registration creates a fresh dummy email,
   stores uid and token, tests inactive login and activation/replay,
   then verifies login cookies, catalogue, all HLS quality manifests and
   TS segments, invalid paths, refresh, logout and denied anonymous
   requests. The runner stops at the actual password reset request.
5. Read the local worker console output:
   `docker compose logs --tail=250 backend`.
   Find the **confirm_password.html** link for the current test email
   and copy the uid and token parameters into the environment's
   reset_uid and reset_token. Do not open the link and change the
   password before executing the collection. If the link expires, request
   a new reset using folder 05 for the same test email.
6. Run folder **06 - Confirm password reset and login** using the same
   environment. It checks bad tokens, exact success response, token reuse,
   old password failure, new password login and final logout.
7. Do not commit any exported populated environment. The supplied
   environment contains sample test passwords, not account secrets.

The Academy's documented registration token is used for automatic
activation in Postman. The browser smoke test also verified the actual activation
email independently; see [verification.md](verification.md). Reset deliberately requires the actual email;
there is no token disclosure/debug endpoint.

Optional CLI (Node/Newman, installed separately from the project):

```bash
newman run postman/Videoflix.postman_collection.json \
  -e postman/Videoflix.postman_environment.json \
  --export-environment /tmp/videoflix-postman-run.json
# Set reset_uid/reset_token in the exported temporary environment.
newman run postman/Videoflix.postman_collection.json \
  -e /tmp/videoflix-postman-run.json \
  --folder "06 - Confirm password reset and login"
```

In Windows, choose a suitable temporary file path instead of /tmp.

## Manual browser acceptance

- Open the supplied frontend at http://127.0.0.1:5500.
- Register, verify invalid/mismatched input, and verify inactive login.
- Follow actual activation mail link; log in.
- Check responsive desktop/mobile catalogue and hero video; categories,
  title, descriptions and thumbnails must render.
- Open the video overlay; test play/pause, seeking, fullscreen and manual
  480p, 720p and 1080p. Browser network should show M3U8/TS HTTP 200.
- Log out. Direct API catalogue/stream requests should fail.
- Request a password reset for active and nonexisting accounts. Check
  same response; follow actual reset link; confirm new password, and
  verify the old password and previously issued login are invalid.
- In admin, replace an uploaded video, verify a new conversion, and
  delete it; confirm the original/HLS/thumbnail files are removed.
- Check the separate frontend's legal links and responsive layout. Legal
  identity/privacy content must be correct before a public deployment.

## Troubleshooting

- Docker fails to start: check Docker Desktop/daemon, .env, `docker compose
  config --quiet`, and `docker compose logs db redis backend web`.
- Linux Docker socket permission denied after joining the docker group:
  log out and back in so all terminals inherit membership, or use
  `newgrp docker` for the current terminal. Do not loosen socket permissions.
- Cookies absent: use 127.0.0.1 in both origins and COOKIE_SECURE=False
  only for HTTP local development. Confirm CSRF_TRUSTED_ORIGINS and
  FRONTEND_URL match the frontend port.
- Pending video: ensure default RQ worker is running in backend logs.
- Failed video: verify valid input and sufficient disk/CPU; retry in admin.
- No SMTP email: console is default; configure SMTP, recreate backend.
- Tests require DB creation permissions (the Academy PostgreSQL role has
  them); do not change app settings to SQLite to pass production tests.

The official Academy PM test collection is separate from this project, if
provided. Run it against the completed backend before submission.
