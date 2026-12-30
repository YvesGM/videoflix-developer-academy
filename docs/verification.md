# Implementation verification

The following checks were executed during development with isolated local
services, not against a production installation.

| Check | Result |
| --- | --- |
| Ruff | Passed |
| Source conventions | Passed; 53 authored Python files |
| Dependency consistency (`pip check`) | Passed |
| Django system and migration consistency checks | Passed |
| PostgreSQL migration and static collection | Passed |
| Django unit/integration suite (PostgreSQL 16.2, Redis 6.2.14) | 39/39 passed |
| Statement coverage (application and tests as configured) | 98%; 725 statements, 16 missed |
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

## Remaining environment-dependent acceptance

The execution environment did not provide Docker. Building and starting
all four original Compose services together, including Nginx routing,
must be verified locally. The individual application services were tested
outside Docker. Downloading Alpine-compatible wheels does not establish
that the Academy container image builds or runs successfully.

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
