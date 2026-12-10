# Nexus Career

**A Centralized Jobs, Internships, Eligibility & Alumni Referral Platform**

Nexus Career is a university-focused career management platform designed to streamline placements by connecting students, recruiters, alumni, and the Internship and Placement Cell (IPC) through a centralized digital ecosystem.

Students can discover opportunities, evaluate eligibility, manage applications, and connect with verified alumni for professional guidance and referrals. Recruiters and placement administrators manage opportunities and recruitment workflows through role-based interfaces.

> **Project Status:** Active development. Core backend workflows have been implemented incrementally, with frontend integration and additional recruitment features continuing.

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [User Roles](#user-roles)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Repository Structure](#repository-structure)
- [Getting Started](#getting-started)
- [API Documentation](#api-documentation)
- [Testing and Quality Assurance](#testing-and-quality-assurance)
- [Development Workflow](#development-workflow)
- [Security](#security)
- [Project Documentation](#project-documentation)
- [Roadmap](#roadmap)

## Overview

Traditional placement processes often involve fragmented communication, manually checking eligibility, scattered opportunity listings, and limited alumni engagement.

Nexus Career addresses these challenges through a centralized platform for job and internship discovery, academic eligibility verification, resume management, applications, recruitment workflows, alumni networking, referrals, and placement administration.

The platform follows a modular architecture, allowing individual features to be developed, tested, and extended independently.

## Key Features

### Student Portal

- Student registration and JWT-based authentication.
- Academic and professional profile management.
- Resume upload and management.
- Job and internship discovery.
- Opportunity eligibility checking against academic criteria.
- Explanations for unmet or missing eligibility requirements.
- Platform-based application submission.
- Application tracking and status history.
- Verified alumni discovery.
- Alumni referral requests.
- In-app notifications.

### Opportunity Management

- Job and internship listings.
- Opportunity details and eligibility criteria.
- Application deadlines and publication states.
- Recruiter-controlled opportunity workflows.
- IPC approval and publishing workflows.
- Public discovery of published and unexpired opportunities.

### Eligibility Management

Students can evaluate eligibility against configured opportunity criteria, including CGPA, graduation year, degree programme, department, and required skills. The system identifies satisfied, unmet, and missing criteria to help students understand their eligibility before applying.

### Application Management

- Authenticated platform application submission.
- Duplicate application prevention.
- Private preservation of the resume used at submission.
- Application tracking and status history.
- Deadline and opportunity-state validation.

For external opportunities, students are redirected to the configured application URL. Nexus Career does not claim to track applications submitted externally.

### Alumni Network & Referrals

- Alumni profile management.
- Graduation proof submission.
- IPC-controlled alumni verification.
- Verified alumni directory.
- Referral availability management.
- Student referral requests with opportunity links, resumes, and messages.
- Referral acceptance, rejection, and additional-information workflows.
- Referral status tracking and history.
- In-app referral notifications.
- Alumni engagement metrics.

### Recruiter & IPC Workflows

- Company and recruiter verification.
- Opportunity creation and management.
- Opportunity approval workflows.
- Role-based access control.
- Administrative oversight of recruitment processes.

Additional recruiter application-review and administrative reporting capabilities are part of the broader project scope and should be considered separately from currently documented implementation.

## User Roles

| Role | Responsibilities |
|---|---|
| Student | Manage profile, discover opportunities, evaluate eligibility, apply, track applications, and request referrals. |
| Recruiter | Manage company information and recruitment opportunities through authorized workflows. |
| Alumni | Maintain professional profiles, manage referral availability, and respond to student referral requests. |
| IPC Administrator | Verify alumni and recruiters, approve opportunities, and oversee placement workflows. |
| System Administrator | Maintain infrastructure, configuration, and technical operations. |

Access to protected resources is controlled through backend authentication and authorization.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 19 |
| Language | TypeScript |
| Frontend tooling | Vite |
| Routing | React Router |
| Backend | Python 3.12 |
| Backend framework | Django 5.2 |
| API framework | Django REST Framework |
| Authentication | Simple JWT |
| Database | PostgreSQL 17 |
| API documentation | drf-spectacular / OpenAPI |
| Infrastructure | Docker and Docker Compose |
| Backend quality | Django tests, pytest, Ruff |
| Frontend quality | ESLint, TypeScript, production build |
| CI/CD | GitHub Actions |

## System Architecture

Nexus Career follows a modular client-server architecture.

```text
                    USERS
      Students | Recruiters | Alumni | IPC
                       |
                       v
              React + TypeScript
                  Frontend
                       |
                  REST API
                       |
                       v
             Django REST Framework
                       |
          +------------+-------------+
          |            |             |
          v            v             v
     Accounts     Opportunities   Applications
          |            |             |
          v            v             v
       Students      Eligibility   Notifications
          |
          v
       Alumni & Referrals
          |
          v
       PostgreSQL Database
```

The backend provides centralized business logic, authentication, validation, and access control. PostgreSQL stores persistent application data. Resume files and alumni verification documents are handled through private file-access workflows.

## Repository Structure

```text
nexus-career/
├── .github/
│   └── workflows/          # CI and quality workflows
├── backend/
│   ├── api/
│   │   ├── core/
│   │   └── v1/
│   ├── apps/
│   │   ├── accounts/       # Authentication and user management
│   │   ├── students/       # Student profiles
│   │   ├── alumni/         # Alumni verification and referrals
│   │   ├── recruiters/     # Recruiter and company workflows
│   │   ├── opportunities/  # Opportunity lifecycle and eligibility
│   │   ├── applications/   # Applications and status history
│   │   └── notifications/  # In-app notifications
│   ├── config/             # Django configuration
│   ├── requirements/       # Dependency configurations
│   ├── tests/              # Backend tests
│   ├── Dockerfile
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── features/
│   │   ├── mocks/
│   │   └── ...
│   ├── package.json
│   └── vite.config.ts
├── docs/                   # Technical and project documentation
├── .env.example
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites

- Git
- Docker Desktop
- Python 3.12
- Node.js 24 and npm
- Visual Studio Code (recommended)

Docker Compose provides PostgreSQL, so a separate local PostgreSQL installation is not required.

### 1. Clone the Repository

```bash
git clone https://github.com/Deepak392/nexus-career.git
cd nexus-career
```

### 2. Configure Environment Variables

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Configure the required environment variables in `.env`. Do not commit secrets, credentials, or production configuration to GitHub.

### 3. Start Backend and Database

```bash
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
```

### 4. Start the Frontend

Open a separate terminal:

```bash
cd frontend
npm ci
npm run dev
```

Vite will display the local development URL, typically http://localhost:5173/.

### 5. Access the Backend

| Service | URL |
|---|---|
| Backend | http://localhost:8000/ |
| Django Admin | http://localhost:8000/admin/ |
| OpenAPI Schema | http://localhost:8000/api/schema/ |
| Swagger UI | http://localhost:8000/api/docs/ |
| ReDoc | http://localhost:8000/api/redoc/ |

## API Documentation

The backend exposes a versioned REST API under `/api/v1/`.

### Authentication

| Endpoint | Method | Description |
|---|---|---|
| `/auth/register/` | POST | Student registration |
| `/auth/login/` | POST | Obtain JWT tokens |
| `/auth/refresh/` | POST | Refresh access token |
| `/auth/me/` | GET | Retrieve authenticated user |
| `/auth/logout/` | POST | Invalidate refresh token |
| `/auth/password-reset/` | POST | Request password reset |
| `/auth/password-reset/confirm/` | POST | Confirm password reset |

### Student Profiles

| Endpoint | Methods | Description |
|---|---|---|
| `/students/profile/` | GET, POST, PUT, PATCH | Manage student profile |

### Alumni

| Endpoint | Methods | Description |
|---|---|---|
| `/alumni/profile/` | GET, POST, PUT, PATCH | Manage alumni profile |
| `/alumni/search/` | GET | Search verified alumni |
| `/alumni/graduation-proof/` | POST | Submit graduation evidence |
| `/alumni/metrics/` | GET | View alumni engagement metrics |

### Referrals

| Endpoint | Methods | Description |
|---|---|---|
| `/alumni/referral-requests/` | GET, POST | List and create referral requests |
| `/alumni/referral-requests/{id}/` | GET | Retrieve a referral |
| `/alumni/referral-requests/{id}/{action}/` | POST | Perform an authorized referral action |
| `/alumni/referral-requests/{id}/resume/` | GET | Download referral resume |

### Notifications

| Endpoint | Methods | Description |
|---|---|---|
| `/notifications/` | GET | Retrieve notifications |
| `/notifications/{id}/read/` | POST | Mark notification as read |

### Opportunities

| Endpoint | Methods | Description |
|---|---|---|
| `/opportunities/` | GET | Discover published opportunities |
| `/opportunities/{id}/` | GET | Retrieve opportunity details |

Recruiter and IPC opportunity-management actions are exposed through their respective authenticated routes. For the complete API contract, use the generated OpenAPI schema and Swagger UI.

## Testing and Quality Assurance

### Backend Tests

Run the Django test suite:

```bash
docker compose exec backend python manage.py test
```

Or, from the backend directory with the virtual environment activated:

```bash
python manage.py test
```

Optional pytest workflow:

```bash
pytest
```

### Frontend Quality Checks

From the frontend directory:

```bash
npm ci
npm run lint
npm run build
```

### Automated CI

GitHub Actions is configured to perform backend dependency verification, Django checks, migration checks, backend tests, frontend linting, and production build validation.

## Development Workflow

The project follows a collaborative Git-based development workflow:

1. Synchronize your local branch with `main`.
2. Create a focused feature or bug-fix branch.
3. Implement the assigned module or functionality.
4. Add or update automated tests.
5. Run the relevant quality checks.
6. Submit a pull request against `main`.
7. Review the implementation and CI results.
8. Merge after approval and required checks pass.

Example:

```bash
git checkout main
git pull origin main
git checkout -b feature/alumni-referrals

# Implement changes

git add .
git commit -m "feat: improve alumni referral workflow"
git push -u origin feature/alumni-referrals
```

## Security

Security is an integral part of the platform architecture.

- JWT-based authentication.
- Role-based access control.
- Backend-enforced authorization.
- Restricted access to application and referral records.
- Private resume and graduation-proof access.
- Secure password-reset workflows.
- Environment-based configuration and secrets.
- Input validation and controlled error handling.
- Organization-level recruiter access restrictions.

Production deployment must use HTTPS and appropriately configured secrets, storage, and email infrastructure.

## Project Documentation

Refer to the `docs/` directory for detailed implementation and technical documentation.

| Document | Description |
|---|---|
| [Student Eligibility and Applications](docs/student-eligibility-and-applications.md) | Eligibility evaluation, application workflow, and API details |
| [Alumni Referrals and Verification](docs/alumni-referrals-and-verification.md) | Alumni verification, referral lifecycle, and access controls |
| [Sprint 1–3 Delivery Notes](docs/sprint-1-3-delivery.md) | Delivered functionality, SRS traceability, and remaining implementation work |

## Roadmap

The broader project specification identifies the following areas for continued development and enhancement:

- Complete frontend integration across student, recruiter, alumni, and IPC workflows.
- Expand recruiter application-review and recruitment-status management.
- Strengthen administrative dashboards and placement analytics.
- Implement report exports and additional administrative capabilities.
- Improve opportunity personalization and discovery.
- Expand notification and deadline-reminder workflows.
- Enhance automated testing, security validation, and deployment readiness.
- Refine responsive UI and establish a consistent enterprise-grade design system.

Feature availability may vary by development branch and deployment environment.

## Contributing

Contributions from project team members should follow the agreed issue, branch, review, and CI workflow.

Before submitting a pull request:

- Keep changes modular.
- Follow existing coding conventions.
- Add meaningful tests.
- Update relevant documentation.
- Avoid committing credentials or generated artifacts.
- Ensure the required checks pass.

## License

This repository is maintained as an academic software engineering project.

Add an explicit open-source license if redistribution or external contributions are intended.

---

**Repository:** https://github.com/Deepak392/nexus-career

**Nexus Career — Connecting Students, Opportunities, and Alumni.**
