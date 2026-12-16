# Environments

The SRS (section 12.2) requires three separate environments. This page describes how each one is used and what is configured today.

## Overview

| Environment | Purpose | Data | Status |
|---|---|---|---|
| Development | Local development and integration | Synthetic test data only | In use (Docker Compose) |
| Staging | Integration, QA and UAT | Synthetic test data only | Uses separate Vercel projects once provisioned. |
| Production | Actual deployment | Approved real user data | Planned on Vercel (see Hosting). Not created yet. |

**Rule:** real student resumes and personal information must not be copied into development or staging without an approved and secure process.

## Development (local)

1. Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD`.
2. Run `make up` (or `docker compose up --build`).
3. In a second terminal run `make migrate`.
4. Open http://localhost:5173 (frontend) and http://localhost:8000 (backend).

Run `make seed` explicitly when you need synthetic accounts in the local debug database. The hosted deployment script applies migrations without creating demo users. If an earlier deployment seeded demo accounts into a hosted database, review and disable those accounts and revoke their sessions before admitting real users.

For a local setup without Docker, install the backend and test dependencies with `python -m pip install -r backend/requirements/development.txt`.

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

The backend reads its database connection from `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `PGHOST` and `PGPORT`. Docker Compose sets these.

If `DATABASE_URL` is set, it is used instead of these variables. For Neon, use the pooled connection string with `sslmode=require`.


## Hosting (Vercel)

The team decided to host on Vercel (free Hobby plan). Vercel builds from GitHub and does not use the Docker images. On the Hobby plan, only repositories in the owner's own GitHub account can be deployed, so the projects are created under the repository owner's Vercel account.

| Part | Planned Vercel project | Root directory | Notes |
|---|---|---|---|
| Frontend | `nexus-career` | `frontend` | Vite build. `frontend/vercel.json` rewrites all routes to `index.html`, so React routes work on refresh |
| Backend | `nexus-career-api` | `backend` | Use the Django preset and the default build and install commands. Vercel reads `backend/requirements.txt` during framework detection. |
| Database | Hosted PostgreSQL (Neon) | n/a | Use the pooled connection string, because serverless functions open many short connections |

### Hosted environment variables

Set backend `MAX_UPLOAD_MB` and frontend `VITE_MAX_UPLOAD_MB` to the same positive integer (default 4, or 4,194,304 bytes). Keep 4 on Vercel to leave room for multipart data. For preview origins, prefer an explicit allowlist. Optional `CORS_ALLOWED_ORIGIN_REGEXES` accepts space-separated patterns anchored to the team's frontend project.

Set these in the Vercel dashboard. Never commit them.

| Variable | Project | Value |
|---|---|---|
| `VITE_API_BASE_URL` | Frontend | `https://<backend domain>/api/v1` |
| `DJANGO_DEBUG` | Backend | `false` |
| `DJANGO_SECRET_KEY` | Backend | Long random value (required when debug is off) |
| `DJANGO_ALLOWED_HOSTS` | Backend | The backend's domain |
| `CORS_ALLOWED_ORIGINS` | Backend | `https://<frontend domain>` |
| `FRONTEND_BASE_URL` | Backend | `https://<frontend domain>` for email verification and password reset links |
| `STUDENT_EMAIL_DOMAIN` | Backend | `scds.saiuniversity.edu.in` |
| `PRIVATE_MEDIA_BUCKET` | Backend | Private S3-compatible bucket with public access blocked |
| `PRIVATE_MEDIA_REGION` | Backend | Bucket region, when required by the provider |
| `PRIVATE_MEDIA_ENDPOINT_URL` | Backend | HTTPS endpoint for S3-compatible providers, when needed |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Backend | Scoped storage credentials when the runtime has no workload identity |
| `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `PGHOST`, `PGPORT` | Backend | From the hosted database |
| `PGSSLMODE` | Backend | `require` |
| `DJANGO_SECURE_HSTS_SECONDS` | Backend | Optional. Defaults to `31536000` when debug is off |
| `EMAIL_HOST` | Backend | SMTP server of the chosen mail provider |
| `EMAIL_PORT` | Backend | `587` |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Backend | SMTP login from the provider |
| `EMAIL_USE_TLS` | Backend | `true` |
| `DEFAULT_FROM_EMAIL` | Backend | The sender address shown on password reset emails |

#### SMTP setup and delivery check (#76)

1. Verify a sender with the mail provider and obtain a dedicated SMTP login. Use a sandbox sender for staging and restrict delivery to approved test inboxes.
2. In each backend project's Vercel environment settings, enter the provider host, port, username, password, TLS flag and verified sender from the table. Store the password as a secret. Keep these values out of frontend builds and untrusted PR previews.
3. With debug off, leave `EMAIL_BACKEND` unset to select Django SMTP, or set it to `django.core.mail.backends.smtp.EmailBackend`. Use port 587 with STARTTLS. Set `FRONTEND_BASE_URL` to the corresponding site.
4. Run `python manage.py check --deploy` in the configured backend environment. Warning `accounts.W001` lists missing or unsuitable settings without showing their values. This check sends no mail.
5. Redeploy the backend. Request a password reset for an approved test account, confirm inbox delivery and check the reset link points to that environment. The generic reset response alone cannot confirm delivery. Never paste reset links or credentials into an issue.

#### Request limits and private downloads

Apply `python manage.py migrate` to the target PostgreSQL database before routing traffic to the new login and upload views. The accounts migration creates shared counters. The recruiters migration adds workflow audit choices.

The JWT login endpoint allows five failed attempts per client address per minute. Successful requests release their slot. Only Vercel deployments use the [Vercel client address header](https://vercel.com/docs/headers/request-headers#x-vercel-forwarded-for). Other deployments use the direct peer address. Multipart writes to the student profile, referral requests and graduation proofs share ten attempts per authenticated user per minute. A blocked request returns HTTP 429 and `Retry-After`.

The API records each authorized private document GET as `DOCUMENT_DOWNLOADED` before streaming. The event stores the actor, timestamp, record type and ID, field name and a SHA-256 digest of the storage name. It records the start of delivery, not confirmation that a client saved the whole file.

#### Hosted login troubleshooting

Find the Django project in the Vercel dashboard by checking for the `backend` root directory. Open its deployment URL with `/api/v1/health/` appended. A working API returns JSON with `status` set to `ok`. If the dashboard only has the project with the `frontend` root directory, deploy the Django API before configuring sign-in.

In the frontend project, enable access to System Environment Variables and set `VITE_API_BASE_URL` to the Django HTTPS URL ending in `/api/v1` for the environment you are testing. The Vercel build checks this value when system variables are enabled. In the API project, set `DJANGO_ALLOWED_HOSTS` to the API hostname and `CORS_ALLOWED_ORIGINS` to the exact frontend origin. Redeploy the project after changing its variables. [Vercel environment variables](https://vercel.com/docs/environment-variables/managing-environment-variables)

### Staging deployment

1. Create separate Vercel frontend and API projects linked to this repository. Suggested names are `nexus-career-staging` and `nexus-career-api-staging`. Use the `frontend` and `backend` root directories. Deploy the reviewed release branch as a Preview and assign stable staging origins for the frontend and API. [Vercel Preview environments](https://vercel.com/docs/deployments/environments)
2. Give the staging API a fresh PostgreSQL database, a private bucket, its own Django secret, and an SMTP sender configured to deliver only to approved test addresses. Use the staging API origin in `VITE_API_BASE_URL` and the staging frontend origin in `CORS_ALLOWED_ORIGINS` and `FRONTEND_BASE_URL`.
3. Apply migrations using the staging database connection. Create synthetic accounts through the app or an authorized staging administrator. The local `seed_demo` command is reserved for local debug databases.
4. Set `BACKEND_URL` and `FRONTEND_URL` to the staging HTTPS origins and run `bash scripts/verify-hosted-availability.sh --staging`. This checks the public routes, a database-backed API route, and the cross-origin request required for authenticated browser actions.
5. In a browser, confirm a synthetic student's signup email and password reset email. Upload a synthetic PDF, submit an application, and download the PDF as an authorized recruiter. Verify that a recruiter from another company cannot open it. Upload a synthetic PDF of exactly 4,194,304 bytes, then verify that a file one byte larger gets a validation error. Vercel documents function body limits and a separate beta for larger inbound requests. [Vercel Functions limits](https://vercel.com/docs/functions/limitations) · [Larger request bodies beta](https://vercel.com/changelog/vercel-functions-now-support-request-bodies-up-to-20mib)

### Migrations on the hosted database

Run from a developer machine with the hosted database details. Never commit or share the values.

```
docker compose run --rm --no-deps -e PGHOST=<host> -e PGPORT=5432 -e PGUSER=<user> -e PGPASSWORD=<password> -e PGDATABASE=<db> -e PGSSLMODE=require backend python manage.py migrate
```

`make backup` and `make restore` only work on the local database container.

### Known limits of serverless hosting

- Vercel requires `PRIVATE_MEDIA_BUCKET` at startup. Store documents in a bucket with public access blocked and verify an upload and authenticated download with synthetic records before admitting real users.
- There are no persistent background processes.
- Django admin and API documentation pages need static-file handling to look styled.

### Existing private documents

Docker Compose now persists uploads in `/var/lib/nexus/private_media`. Before recreating an older backend container, copy the contents of that directory to an access-controlled backup. If the old setup wrote to `/app/private_media`, preserve the existing volume and verify the restored files as well. Restore the files into the new volume with UID 1000 ownership. For a move to object storage, copy the backed-up files into the private bucket using their existing relative names, including the `private/` prefix. Database records already reference those names. Check an existing download and a new upload before retiring the old storage.

### Rollback

- Vercel keeps earlier deployments. If a release breaks the site, open the project's Deployments list in the dashboard and promote the last working deployment.
- Database migrations are not rolled back by redeploying. Take a backup of the hosted database before applying a risky migration, and check the provider's own backup and restore options.

## Database backup and restore

These commands work against the local database container.

| Command | What it does |
|---|---|
| `make backup` | Saves a dump to `backups/latest.dump` |
| `make restore` | Replaces the current tables with the dump |

Backups are ignored by Git (`backups/` is in `.gitignore`). A dump can contain personal data, so never commit or share one.

Restore test, local only:

1. `make backup`
2. Wipe the local schema:
   `docker compose exec -T db psql -U nexus_user -d nexus_career -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"`
3. `make restore`
4. `make migrate` should report no pending migrations.

Never run the wipe command outside your own laptop.

## Continuous integration

On every pull request into `main`, GitHub Actions runs:

- **Backend job:** validates `docker-compose.yml`, starts PostgreSQL and Django in Docker, runs system and migration checks, and runs pytest across `tests/`, `api/`, and `apps/`.
- **Frontend job:** `npm ci`, a dependency audit report, lint, tests and build.
- **Code Quality:** `ruff` on the backend for real errors.
- **Security:** a gitleaks secret scan and a report-only `pip-audit` of the backend packages. Also runs weekly.

A new push to a pull request cancels the older run for that PR. Runs on `main` are never cancelled.

Dependabot opens weekly pull requests for outdated backend, frontend, GitHub Actions and Docker dependencies. Merge small updates when the checks are green. Major version upgrades (Django, Python, Node) need testing first, so ignore them close to a deadline.

CI uses fake credentials from `.env.example`.

## Health check

`GET /api/v1/health/` returns `{"status": "ok"}` with a 200. It needs no login and makes no database call, so it only shows that the app is running. Use it for uptime checks.


## Logging

- The backend has no custom logging configuration. Django's defaults apply, so errors go to the console, and on Vercel they appear in the project's function logs.
- With `DJANGO_DEBUG=false`, users see a generic error page and never a stack trace (NFR-REL-02).
- Rules: never log passwords, tokens, reset links or resume text (NFR-SEC-10). When a password reset email fails, only the user id is logged (checked in the security review).
- CI prints the service logs when the backend job fails.

## Production server note

The Docker image runs Django's development server (`runserver`), so it is for local development and CI only. On Vercel the backend runs in Vercel's own runtime and this image is not used. If the hosting changes to a plain server, a production web server (for example gunicorn) must be added first.

## Still to define

- Backup schedule and retention period for the hosted database (the SRS requires a retention policy)
- Structured logging and monitoring (SRS 12.3, point 7)

## Backend image publishing

After a successful CI push run on main, CD publishes the tested commit to GHCR with its SHA and the latest tag. Pull request checks do not publish images.
