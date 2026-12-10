# Environments

The SRS (section 12.2) requires three separate environments. This page describes how each one is used and what is configured today.

## Overview

| Environment | Purpose | Data | Status |
|---|---|---|---|
| Development | Local development and integration | Synthetic test data only | In use (Docker Compose) |
| Staging | Integration, QA and UAT | Synthetic or anonymized data | Not set up yet. Vercel preview deployments are a possible option. |
| Production | Actual deployment | Approved real user data | Planned on Vercel (see Hosting). Not created yet. |

**Rule:** real student resumes and personal information must not be copied into development or staging without an approved and secure process.

## Development (local)

1. Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD`.
2. Run `make up` (or `docker compose up --build`).
3. In a second terminal run `make migrate`.
4. Open http://localhost:5173 (frontend) and http://localhost:8000 (backend).

Run every `make` command from the project folder.

## Configuration

Settings are read from environment variables, so no code changes are needed between environments.

| Variable | Purpose | Local default |
|---|---|---|
| `POSTGRES_PASSWORD` | Database password (required) | none, set it in `.env` |
| `DJANGO_DEBUG` | Debug mode | `true` |
| `DJANGO_SECRET_KEY` | Django secret key. Required when debug is off. | empty (Django uses a local-only key) |
| `DJANGO_ALLOWED_HOSTS` | Hosts Django will serve | `localhost,127.0.0.1` |
| `CORS_ALLOWED_ORIGINS` | Frontend addresses allowed to call the API | `http://localhost:5173,http://localhost:3000` |
| `STUDENT_EMAIL_DOMAIN` | Allowed student email domain | `scds.saiuniversity.edu.in` |
| `VITE_API_BASE_URL` | Backend API address used by the frontend | `http://localhost:8000/api/v1` |
| `MAX_UPLOAD_MB` / `VITE_MAX_UPLOAD_MB` | Largest resume or graduation proof, in MB (backend check / frontend label) | `5` |
| `DJANGO_STATIC_ROOT` | Where `collectstatic` puts the admin and API-docs styling | `backend/staticfiles` |
| `PRIVATE_MEDIA_ROOT` | Folder for uploaded files when no bucket is set | `/var/lib/nexus/private_media` in Docker (a named volume) |

The backend reads its database connection from `DATABASE_URL` when it is set (for example Neon's pooled connection string, including `?sslmode=require`). Otherwise it uses `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `PGHOST` and `PGPORT`, which Docker Compose sets.

### Demo data

On start, the local backend container runs `seed_demo`, which creates demo accounts for every role. They share one password that is written in this repository, and `sys_admin` is a superuser. The command therefore only runs with `DJANGO_DEBUG=true` against a local database (`db`, `localhost` or `127.0.0.1`) and skips itself everywhere else. Never seed a hosted database.

If `DATABASE_URL` is set, it is used instead of these variables. For Neon, use the pooled connection string with `sslmode=require`.


## Hosting (Vercel)

The team decided to host on Vercel (free Hobby plan). Vercel builds from GitHub and does not use the Docker images. On the Hobby plan, only repositories in the owner's own GitHub account can be deployed, so the projects are created under the repository owner's Vercel account.

| Part | Planned Vercel project | Root directory | Notes |
|---|---|---|---|
| Frontend | `nexus-career` | `frontend` | Vite build. `frontend/vercel.json` rewrites all routes to `index.html`, so React routes work on refresh |
| Backend | `nexus-career-api` | `backend` | Django runs as a serverless function. Vercel finds `manage.py`; because `ASGI_APPLICATION` is also set, it serves `config/asgi.py`. It runs `collectstatic` (using `STATIC_ROOT`) and serves the admin and API-docs styling from its CDN |
| Database | Hosted PostgreSQL (Neon) | n/a | Use the pooled connection string, because serverless functions open many short connections |

### Hosted environment variables

Set these in the Vercel dashboard. Never commit them.

| Variable | Project | Value |
|---|---|---|
| `VITE_API_BASE_URL` | Frontend | `https://<backend domain>/api/v1`. The Vercel build stops with an error if it is missing |
| `VITE_MAX_UPLOAD_MB` | Frontend | `4` |
| `DJANGO_DEBUG` | Backend | `false` |
| `DJANGO_SECRET_KEY` | Backend | Long random value (required when debug is off) |
| `DJANGO_ALLOWED_HOSTS` | Backend | The backend's custom domain, if any. Vercel's own deployment URLs are added automatically |
| `CORS_ALLOWED_ORIGINS` | Backend | `https://<frontend domain>` |
| `CORS_ALLOWED_ORIGIN_REGEXES` | Backend | Optional, for frontend preview URLs, e.g. `^https://nexus-career-[a-z0-9-]+-<team>\.vercel\.app$` (separate several with spaces) |
| `MAX_UPLOAD_MB` | Backend | `4` (Vercel rejects request bodies above 4.5 MB) |
| `PRIVATE_STORAGE_BUCKET` | Backend | Name of a private S3-compatible bucket for uploaded files. Required on Vercel: the backend refuses to start there without it |
| `PRIVATE_STORAGE_ENDPOINT_URL` | Backend | The provider's S3 endpoint (leave empty for AWS S3) |
| `PRIVATE_STORAGE_REGION` | Backend | The bucket's region (`auto` for Cloudflare R2) |
| `PRIVATE_STORAGE_ACCESS_KEY_ID`, `PRIVATE_STORAGE_SECRET_ACCESS_KEY` | Backend | An access key limited to that bucket |
| `STUDENT_EMAIL_DOMAIN` | Backend | `scds.saiuniversity.edu.in` |
| `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `PGHOST`, `PGPORT` | Backend | From the hosted database |
| `PGSSLMODE` | Backend | `require` |
| `DJANGO_SECURE_HSTS_SECONDS` | Backend | Optional. Defaults to `31536000` when debug is off |
| `EMAIL_HOST` | Backend | SMTP server of the chosen mail provider |
| `EMAIL_PORT` | Backend | `587` |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Backend | SMTP login from the provider |
| `EMAIL_USE_TLS` | Backend | `true` |
| `DEFAULT_FROM_EMAIL` | Backend | The sender address shown on password reset emails |

### Migrations on the hosted database

Run from a developer machine with the hosted database details. Never commit or share the values.

```
HOSTED_PGHOST=<host> HOSTED_PGUSER=<user> HOSTED_PGPASSWORD=<password> HOSTED_PGDATABASE=<db> \
BACKEND_URL=https://<backend domain> FRONTEND_URL=https://<frontend domain> \
make deploy-hosted
```

This applies migrations and runs Django's checks against the hosted database, then checks the hosted site. It never seeds demo data. Without `BACKEND_URL` and `FRONTEND_URL` it skips the site check. `make verify-hosted` with the same two variables runs only the site check.

`make backup` and `make restore` only work on the local database container.

### Known limits of serverless hosting

- The server disk is read-only, so uploaded resumes and graduation proofs are stored in the private bucket set by `PRIVATE_STORAGE_BUCKET` (SRS NFR-SCL-04, NFR-SEC-07). Downloads still go through the API's permission checks.
- Request bodies are limited to 4.5 MB, hence `MAX_UPLOAD_MB=4` on the hosted site.
- There are no persistent background processes.
- Django admin and API documentation pages need static-file handling to look styled.

### Rollback

- Vercel keeps earlier deployments. If a release breaks the site, open the project's Deployments list in the dashboard and promote the last working deployment.
- Database migrations are not rolled back by redeploying. Take a backup of the hosted database before applying a risky migration, and check the provider's own backup and restore options.

## Database backup and restore

These commands work against the local database container.

| Command | What it does |
|---|---|
| `make backup` | Saves a dump to `backups/latest.dump` |
| `make restore` | Replaces the current tables with the dump |

Backups are ignored by Git (everything in `backups/` except `.gitkeep`, both `.dump` and `.sql` files). A dump can contain personal data, so never commit or share one.

Restore test, local only:

1. `make backup`
2. Wipe the local schema:
   `docker compose exec -T db psql -U nexus_user -d nexus_career -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"`
3. `make restore`
4. `make migrate` should report no pending migrations.

Never run the wipe command outside your own laptop.

## Continuous integration

On every pull request into `main`, GitHub Actions runs:

- **Backend job:** validates `docker-compose.yml`, starts PostgreSQL and Django in Docker, checks dependencies, runs `manage.py check`, checks for missing migrations, applies migrations and runs the tests. It then runs the backend the production way (debug off, `check --deploy`, `collectstatic`, and a health request to gunicorn).
- **Frontend job:** `npm ci`, a dependency audit report, lint and build.
- **Code Quality:** `ruff` on the backend for real errors.
- **Security:** a gitleaks secret scan and a report-only `pip-audit` of the backend packages. Also runs weekly.

A new push to a pull request cancels the older run for that PR. Runs on `main` are never cancelled.

Dependabot opens weekly pull requests for outdated backend, frontend, GitHub Actions and Docker dependencies. Merge small updates when the checks are green. Major version upgrades (Django, Python, Node) need testing first, so ignore them close to a deadline.

CI uses fake credentials from `.env.example`.

The **CD** workflow runs after CI passes on `main` and publishes the backend image to GitHub Container Registry (`ghcr.io/<owner>/nexus-career-backend`, tagged with the commit and `latest`). Vercel does not use this image; it is there for a container host if the team ever moves to one.

## Health check

`GET /api/v1/health/` returns `{"status": "ok"}` with a 200. It needs no login and makes no database call, so it only shows that the app is running. Use it for uptime checks.


## Logging

- The backend has no custom logging configuration. Django's defaults apply, so errors go to the console, and on Vercel they appear in the project's function logs.
- With `DJANGO_DEBUG=false`, users see a generic error page and never a stack trace (NFR-REL-02).
- Rules: never log passwords, tokens, reset links or resume text (NFR-SEC-10). When a password reset email fails, only the user id is logged (checked in the security review).
- CI prints the service logs when the backend job fails.

## Production server note

The backend image starts gunicorn by default. Docker Compose replaces that with Django's development server (`runserver`) for local work, and CI checks the gunicorn start separately. On Vercel the backend runs in Vercel's own runtime and the image is not used. To run the image on a plain container host, also serve the static files (for example with a CDN or WhiteNoise) and set `PRIVATE_STORAGE_BUCKET` or mount a volume at `PRIVATE_MEDIA_ROOT`.

## Still to define

- Backup schedule and retention period for the hosted database (the SRS requires a retention policy)
- Resume storage service
- Structured logging and monitoring (SRS 12.3, point 7)