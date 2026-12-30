# Academy requirements matrix

This maps each supplied requirement to implementation and verification.
Implementation existence is not proof of test success; see the final
verification record and local test output.

| Requirement | Implementation | Verification |
| --- | --- | --- |
| US1 Registration and inactive account | auth_app serializers/views/models/tasks | RegistrationTests; Postman 01; browser email |
| US2 Login and generic errors | LoginSerializer, CookieJWTAuthentication | LoginTests; Postman 01–02 |
| US3 Logout and blacklisting | services.revoke_session; cookies | LoginTests; Postman 04 |
| US4 Password reset privacy and responsive mail | PasswordResetView, tasks, templates | PasswordResetTests; Postman 05–06; email |
| US5 Dashboard, ordering, genres, thumbnails | Video model, serializer, cached catalogue | VideoAPITests; Postman 02; browser |
| US6 480/720/1080 play, seek, fullscreen | FFmpeg VOD output, manifests/segments | ConversionTests, VideoAPITests, Postman 03; browser |
| US7 Legal information and responsiveness | Supplied, unchanged frontend | Manual review; correct legal data if deploying |
| Account register endpoint | POST /api/register/ | RegistrationTests / Postman 01 |
| Account activate endpoint | GET /api/activate/{uid}/{token}/ | RegistrationTests / Postman 01 |
| Account login endpoint | POST /api/login/ | LoginTests / Postman 02 |
| Account logout endpoint | POST /api/logout/ | LoginTests / Postman 04 |
| Access refresh endpoint | POST /api/token/refresh/ | LoginTests / Postman 04 |
| Reset request endpoint | POST /api/password_reset/ | PasswordResetTests / Postman 05 |
| Password confirm endpoint | POST /api/password_confirm/{uid}/{token}/ | PasswordResetTests / Postman 06 |
| Video list endpoint | GET /api/video/ | VideoAPITests / Postman 02 |
| HLS manifest endpoint | GET /api/video/{id}/{resolution}/index.m3u8 | VideoAPITests / Postman 03 |
| HLS segment endpoint | GET /api/video/{id}/{resolution}/{segment}/ | VideoAPITests / Postman 03 |
| Django REST Framework | apps/*/api | Django API tests |
| PostgreSQL | core/settings.py, unchanged Compose db | PostgreSQL integration and Docker |
| Redis actual caching | catalogue service and django-redis | VideoAPITests, Redis integration |
| Django RQ background tasks | signals/tasks/default worker | VideoLifecycleTests; actual RQ integration |
| Django Signals and file deletion | signals.py, storage.py | VideoLifecycleTests |
| FFmpeg/HLS and thumbnails | services/conversion.py, thumbnails.py | real FFmpeg Integration |
| django-rq, django-redis, gunicorn, psycopg2-binary, whitenoise | requirements.txt/settings | installation, Docker |
| Docker with original files | original material fork | hashes, compose startup |
| Backend only and unchanged frontend | repository contents | Git tree; browser smoke test |
| Functions at most 14 lines | scripts/check_source.py | source check |
| Views only handle HTTP responses; helpers separate | apps/*/api/views.py; auth_app/utils.py and services | source review |
| Single responsibility, documentation | domain APIs, services, docstrings | source review, Ruff |
| Pythonic, snake_case, PEP8 | ruff.toml | Ruff |
| No unused imports or variables | Ruff rules F/N | Ruff and review |
| No commented-out code | authored Python source | review |
| README and API documentation | README.md, docs, Postman | review |
| Admin upload, edit/delete, retry | video_app/admin.py | AdminTests (including permitted and denied admin deletion with file cleanup), VideoLifecycleTests, manual admin |
| No DB, private media or secrets in Git | .gitignore | Git tree inspection |

## Deliberate compatibility decisions

- No extra upload REST endpoint: the checklist requires upload and the
  API contract does not define one; Django Admin is the upload interface.
- Separate quality-specific VOD playlists, not an automatic ABR master:
  the original frontend selects a quality manually.
- The API exposes the activation token exactly as documented for
  demonstration. It is not sufficient email ownership proof in production.
- Inactive users are rejected by Django authentication. Reused activation
  and reset tokens return 400; incorrect login/refresh returns 401.
- Existing/nonexisting reset requests both receive a generic 200.
- Only thumbnails are public; the protected media directory is not covered
  by Nginx /media/.
- API origins are restricted to the configured Academy frontend origins;
  cookie lifetimes and secure flags are configurable.
- Original Docker configuration has not been rewritten. Setup caveats
  (floating image tags and local-only scope) are documented.
