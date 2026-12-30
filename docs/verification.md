# Implementation verification

The following checks were executed during development with isolated local
services, not against a production installation. The source, regression
and complete Newman checks were repeated after the final Academy review
changes.

| Check | Result |
| --- | --- |
| Ruff | Passed |
| Source conventions | Passed; 53 authored Python files |
| Dependency consistency (`pip check`) | Passed |
| Django system and migration consistency checks | Passed |
| PostgreSQL migration and static collection | Passed |
| Django unit/integration suite (PostgreSQL 16.2, Redis 6.2.14) | 41/41 passed |
| Statement coverage (configured application and core modules) | 98%; 728 statements, 16 missed |
| Admin deletion authorization and file cleanup | Both regression tests passed |
| Academy view/helper separation | Account response and cookie helpers in utils.py; no standalone helpers in API views.py |
| Real FFmpeg/FFprobe conversion | Three HLS resolutions and thumbnail verified |
| Actual RQ worker and Redis queue | Demo conversion and email jobs completed |
| Gunicorn HTTP/Postman (Newman) | 36/36 requests, 69/69 assertions passed |
| Actual reset email token in Postman | Passed; no debug API used |
| Chromium browser with unchanged Academy frontend | Registration, activation, login, catalogue, decoded 480p/720p/1080p, pause/seek, mobile catalogue viewport, logout, reset and new login passed |
| Academy Docker file bytes | Matched upstream Git blobs |
| Dependency wheels for Alpine Linux x86-64/Python 3.12 | Download verified |

Newman was run in two parts because the reset confirmation uses the token
from the actual email: 30 requests/62 assertions, then 6 requests/7
assertions. These are the included collection's checks, not separately
provided Academy grading tests.

## Local Docker acceptance reported by the project owner

The project owner's terminal output from the original Compose setup
confirmed the following before the final helper/test-only changes:

- Alpine backend image built successfully; PostgreSQL, Redis, Gunicorn/RQ
  and Nginx containers running, with PostgreSQL healthy.
- Migrations, static collection, initial superuser creation and worker
  startup completed successfully.
- Real synthetic demo conversion completed through RQ in about six seconds.
- First five Postman folders: 62 assertions passed, zero failed, including
  catalogue, public thumbnail and private HLS endpoints through Nginx.
- Ruff, source conventions, Django check and migration check passed;
  39/39 Django tests passed with 98% application coverage.

The original Docker files and API routes are unchanged by the final
review changes. The owner should pull the final commit, repeat the local
41-test suite, and finish the reset-confirmation folder if not already
completed. The separately tested development environment did not itself
provide Docker; the results above are from the owner's reported run.

## Remaining environment-dependent acceptance

The console email backend and in-memory email tests were used. Delivery
through your own SMTP provider, including recipient delivery/spam handling,
requires your credentials and a real destination address.

The browser test served the unchanged frontend on 127.0.0.1:5500 and
connected to Gunicorn on 127.0.0.1:8000. HLS.js 1.6.7 was supplied locally
in the browser from the same package version as the Academy CDN URL.
The full flow passed, including actual console-email activation and reset
links. Fullscreen, exhaustive responsive layouts and real CDN delivery
were not independently verified.

Two pre-existing frontend details were observed: the registration submit
button is not disabled when mandatory fields are blank (submission is
validated), and `validatePW` on the password confirmation page attempts
to read `confirmed_password` although its input is `repeated_password`.
Chromium reported a null-access error on blur; the password reset and
subsequent login still passed. These are frontend-only issues outside the
backend repository. Confirm with the Academy before changing its assets.

Follow the remaining manual browser and reviewer acceptance checklist in
[testing.md](testing.md). The provided frontend was not changed.
