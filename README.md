# Nexus Career

**A centralized university placement and career platform**

[Live Application](https://nexus-career-iota.vercel.app/) · [Source Code](https://github.com/Deepak392/nexus-career)

Nexus Career brings students, recruiters, alumni, and the Internship & Placement Cell (IPC) together in one platform. It is designed to make campus opportunity discovery, eligibility evaluation, applications, and alumni referrals easier to manage and more transparent.

## Product Overview

The platform supports the placement journey—from discovering a role and understanding its requirements to applying and engaging with alumni.

### Student Experience
- Maintain academic and professional profile information.
- Explore job and internship opportunities.
- Review eligibility requirements and identify unmet criteria.
- Apply to platform-managed opportunities and follow application progress.
- Discover verified alumni and request referrals.
- Receive in-app notifications about relevant activity.

### Recruiter Experience
- Maintain company and recruiter information through authorized workflows.
- Create and manage recruitment opportunities.
- Submit opportunities for IPC review and publication.
- Manage recruitment activity within role-based access boundaries.

### Alumni Experience
- Maintain an alumni profile and submit graduation verification.
- Appear in the verified alumni directory after approval.
- Set referral availability.
- Respond to referral requests and track their lifecycle.

### IPC & Administration
- Review recruiter and alumni verification.
- Approve and oversee opportunity publication.
- Maintain oversight of placement workflows and platform activity.

## Core Capabilities

| Area | What it supports |
|---|---|
| Opportunity discovery | Centralized job and internship listings |
| Eligibility evaluation | Criteria-based assessment, including academic and programme requirements |
| Applications | Submission, duplicate prevention, status tracking, and application history |
| Alumni referrals | Verified alumni discovery and structured referral request/response flow |
| Notifications | In-app updates for relevant application and referral events |
| Access control | Authenticated, role-aware access to protected workflows |

## Technology

| Component | Stack |
|---|---|
| Frontend | React, TypeScript, Vite, React Router |
| Backend | Python, Django, Django REST Framework |
| Authentication | JWT (Simple JWT) |
| Database | PostgreSQL |
| API contract | OpenAPI / drf-spectacular |
| Quality & automation | Django tests, pytest, Ruff, ESLint, TypeScript, GitHub Actions |
| Deployment | Vercel frontend; backend deployment configuration documented in the repository |

## Architecture

Nexus Career uses a client-server architecture with a React application consuming versioned REST endpoints from Django REST Framework. Backend modules encapsulate authentication and user accounts, student profiles, alumni and referrals, recruiter workflows, opportunities, applications, and notifications. PostgreSQL provides persistent data storage.

```text
Students ─┐
Recruiters ├──> React + TypeScript UI ──> Django REST API ──> PostgreSQL
Alumni ────┤                              │
IPC ───────┘                              ├── Accounts & Profiles
                                         ├── Opportunities & Eligibility
                                         ├── Applications
                                         ├── Alumni & Referrals
                                         └── Notifications
```

## Repository Layout

```text
nexus-career/
├── backend/       # Django API and domain modules
├── frontend/      # React + TypeScript application
├── docs/          # Feature, API, delivery, and security documentation
├── database/      # Database-related assets
├── scripts/       # Project scripts
├── .github/       # CI workflows
├── docker-compose.yml
├── Makefile
└── README.md
```

## Documentation

- [Student Eligibility & Applications](docs/student-eligibility-and-applications.md)
- [Alumni Referrals & Verification](docs/alumni-referrals-and-verification.md)
- [Recruiter Workflow](docs/sprint-2-recruiter-workflow.md)
- [API Conventions](docs/api-conventions.md)
- [Environment & Deployment Notes](docs/environments.md)
- [Security Review](docs/security-review.md)
- [Sprint Delivery Notes](docs/sprint-1-3-delivery.md)
- [Product Requirements Document](https://github.com/Deepak392/nexus-career/blob/main/_PRD.v1.NexusCareer.pdf)

## Project Status

Nexus Career is under active development. Features and workflows evolve as implementation, integration, and testing progress. Refer to the linked documentation and current repository code for implementation-specific details.

## Contribution

Team contributions are managed through issues, focused branches, pull requests, and automated checks. Please see [CONTRIBUTING.md](CONTRIBUTING.md) for the project contribution workflow.

---

**Nexus Career — Connecting students, opportunities, and alumni.**
