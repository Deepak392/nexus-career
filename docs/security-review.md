# Security review: resume upload and private-file access

Review date: 25 November 2026. Updated: 9 December 2026 (finding 3 fixed, findings 2 and 4 rechecked, finding 10 added). Reviewer: Roopa (DevOps and security). Scope: resume and document upload, private-file download, authorization of student data, and production settings. Method: code reading of `main` plus the existing tests. Resume parsing does not exist in `main` yet, so it is covered as requirements only.

## Results

| Check | Result | Evidence |
|---|---|---|
| Upload validation (PDF only, 4 MB default) | Pass (basic) | `validate_pdf_resume` checks size, `.pdf` extension, declared content type and the `%PDF-` signature |
| Validator used on every upload path | Pass | Student profile, referral request and graduation proof use it. Applications copy the student's stored resume. |
| Generated file names | Pass | Files are stored as `private/.../<random id>.pdf`, never under the client's name |
| No public URL for files | Pass | `MEDIA_ROOT` is `private_media`, and `urls.py` has no media route |
| API does not expose file paths | Pass | `resume` is write-only, responses show only `has_resume`, and a test covers it |
| A student cannot read another student's referral resume | Pass | `referral_queryset_for_user` filters by owner, other users get 404 |
| Alumni see only referrals addressed to them | Pass | Queryset filtered by `alumni_profile__user` |
| Recruiters and IPC admins cannot read referral resumes | Pass | Other roles get `PermissionDenied` |
| Graduation proof download | Pass | IPC admin only |
| Students see only their own applications | Pass | Queryset filtered by `student=request.user`, `IsStudent` permission |
| Recruiters see only their company's opportunities | Pass | Queryset filtered by company |
| Password reset does not log emails or tokens | Pass | Only the user id is logged |
| Secrets come from the environment | Pass | `SECRET_KEY`, `EMAIL_HOST_PASSWORD`, hosts and CORS read from env vars |
| HTTPS and cookie settings | Pass | `settings.py` sets `SECURE_PROXY_SSL_HEADER`, secure session and CSRF cookies when debug is off, `SECURE_CONTENT_TYPE_NOSNIFF`, and HSTS (`DJANGO_SECURE_HSTS_SECONDS`, 1 year by default, 0 in debug) |
| Resume parsing | Not applicable | Not implemented yet (see requirements below) |

## Findings

| # | Severity | Finding | Acceptance criteria | Suggested owner |
|---|---|---|---|---|
| 1 | Hosted test pending | The validator, Compose settings and frontend now default to 4 MB. | Local multipart tests accept 4,194,304 bytes and reject one byte more. Repeat with a staging student. | Backend and hosting |
| 2 | Implemented | JWT login failures and multipart writes use shared PostgreSQL counters. | Tests verify HTTP 429, retry timing, user isolation and expiry. | Backend |
| 3 | Fixed (was Medium) | HTTPS and cookie settings were missing. They are now in `settings.py`: proxy SSL header, secure session and CSRF cookies, HSTS, and nosniff. | With debug off, cookies are marked secure and HTTPS headers are sent. Met by the settings. | Backend |
| 4 | Hosting pending | Deployment check accounts.W001 reports incomplete SMTP configuration. | Configure the provider and verify password reset delivery to a test inbox. | DevOps and hosting |
| 5 | Low | The PDF check relies on a header and client-declared type. No malware scan. | Optional: a PDF library confirms the structure once parsing exists | Backend |
| 6 | Low | Alumni keep access to a referral resume after declining it or losing verified status. Is this intended? | The team decides, and the behaviour is documented and tested | Product, then backend |
| 7 | To check | No endpoint was found that lets recruiters view applications or applicant resumes (BR-09, UC-04) | When built, a recruiter cannot reach another company's applicant, covered by tests | Backend |
| 8 | Low | Alumni views check roles inline, while other modules use permission classes | Alumni views use the shared permission classes | Backend |
| 9 | Implemented | Private PDF downloads create workflow audit events. | Tests verify the user, record, file reference and timestamp without logging document data. | Backend |
| 10 | High | `scripts/deploy-hosted.sh` runs `seed_demo` after `migrate` in both modes. In cloud mode (`HOSTED_PGHOST` set) this writes demo data to the hosted database. | The hosted database gets only `migrate`. `seed_demo` is removed from the cloud path or runs only when asked for explicitly. | DevOps, with Manoj and Deepak |

## Requirements for resume parsing (not built yet)

- Parse only files that passed `validate_pdf_resume`.
- Set a page limit and a time limit.
- Treat extracted text as untrusted: never render it as HTML and never write it to logs.
- Store only the text the eligibility feature needs.
- Pin the parsing library in `backend/requirements.txt`, so Dependabot and `pip-audit` watch it.
- Return a clean error for unreadable files, with no stack trace.

## Tests

Authorization tests are in `backend/apps/alumni/test_private_file_access.py`: unauthenticated, other student, other alumnus, recruiter, IPC admin and system admin are denied on referral resumes, and only the two participants can download them. Graduation proofs are limited to the IPC admin. The existing team tests (`test_resume_download_is_restricted_to_request_participants`, `test_only_ipc_can_access_graduation_proof_and_verify_profile`, `test_resume_uploads.py`) cover upload validation and part of the access rules.
