# TutorNest architecture

TutorNest is a monorepo: a Next.js web app in `frontend/`, a FastAPI service in `backend/`, a background-job process that runs from the same backend code, and MySQL. The browser only ever talks to Next.js. Next.js forwards `/api/*` to FastAPI, and only the backend touches the database.

```mermaid
flowchart LR
    B[Browser] -->|pages and /api/* on one origin| N[Next.js<br/>pages, proxy.ts]
    N -->|rewrites /api/*| F[FastAPI<br/>/api/v1]
    N -->|server components fetch<br/>with the user's token| F
    F --> M[(MySQL 8)]
    J[Scheduler<br/>python -m app.jobs] --> M
    F --> S[[Private file storage]]
    F -.-> X[Razorpay, Zoom, Google]
    J -.-> E[SMTP email, SMS]
```

## Repository layout

```
TutorNest/
├── docker-compose.yml        mysql, backend, scheduler, frontend, backup
├── start-dev.ps1 / .cmd     Windows launcher without Docker (API, jobs and web windows)
├── backend/
│   ├── app/
│   │   ├── main.py           app factory: CORS, error handler, /api/v1 router
│   │   ├── core/             settings, security, errors, clock, pagination, storage,
│   │   │                     crypto (Fernet), excel (import/export), pdf (ReportLab)
│   │   ├── db/               declarative base, session, model registry
│   │   ├── api/              auth dependencies and role guards, router list
│   │   ├── jobs/             job registry and the scheduler (python -m app.jobs)
│   │   ├── modules/          one folder per feature (below)
│   │   └── scripts/          create_admin
│   ├── alembic/versions/     two migrations: initial schema, then Sections 6 and 14–17
│   └── tests/                API tests on in-memory SQLite
├── frontend/src/
│   ├── proxy.ts              redirects for the role areas
│   ├── app/                  public pages + student/, teacher/, admin/ areas
│   ├── components/           ui/, layout/, and one folder per feature
│   ├── lib/                  API clients, current user, formatting
│   └── types/                api.ts (core) + one file per feature module
└── docs/                     this file, FEATURES.md (spec coverage)
```

## Backend

### Layers

Each feature module has the same core files; large modules split the service into several files (exams: `attempts.py`, `results.py`, `bulk.py`; payments: `gateway.py`, `payouts.py`, `reports.py`).

| File | Job |
| --- | --- |
| `models.py` | SQLAlchemy tables |
| `schemas.py` | Pydantic request and response bodies; all input validation happens here |
| `service.py` | Business rules, status changes, notifications. The function a router calls owns the transaction and commits once |
| `router.py` | HTTP only. Ends with `routers = [...]`, which `app/api/router.py` mounts |
| `jobs.py` | Background jobs, registered with `@job` (below) |

Services raise errors from `app/core/exceptions.py` (`NotFound`, `Conflict`, `RuleViolation`, `PermissionDenied`, `AuthError`). The app turns them into `{"error": {"code": "...", "message": "..."}}` with the right status code. Validation errors keep FastAPI's standard 422 shape.

### Modules

176 endpoints under `/api/v1` (see `/api/docs` in development).

| Module | Spec | API prefixes | Tables |
| --- | --- | --- | --- |
| `auth`, `users` | 2 | `/auth`, `/users` | users |
| `teachers` | 3 | `/teachers` | teacher_profiles, teacher_subjects, teacher_documents |
| `bookings`, `reviews` | 4–5 | `/bookings`, `/reviews` | bookings, reviews |
| `batches` | 6.1, 14.3 | `/batches` | student_batches, student_batch_members |
| `exams` | 6 | `/questions`, `/exams`, `/admin/exams` | exams, questions, question_options, exam_questions, exam_assignments, exam_attempts, exam_answers |
| `classes` | 14 | `/classes`, `/admin/classes` | live_classes, class_invitees, class_materials |
| `attendance` | 17 | `/attendance`, `/leave-requests`, `/admin/attendance` | attendance_records, attendance_changes, leave_requests, attendance_alerts |
| `certificates` | 15 | `/certificates`, `/admin/certificates`, `/admin/certificate-templates` | certificate_templates, certificates |
| `payments` | 16 | `/fees`, `/admin/finance` | fee_dues, payments, refunds, teacher_payouts, teacher_bank_details, ledger_entries |
| `integrations` | 14.3, 17.2 | `/integrations` | meeting_accounts |
| `notifications` | 9 | `/notifications` | notifications, outbound_messages |
| `admin` | 3, 8 | `/admin/dashboard`, `/admin/teachers`, `/admin/students`, `/admin/bookings`, `/admin/settings` | platform_settings |
| `courses` | 18 | none yet | courses, course_sections, lessons, course_batches, coupons, coupon_courses, course_orders, enrollments, lesson_progress, course_reviews, lesson_questions |

### How modules depend on each other

Modules call each other only through these functions. Each one is imported inside a function where a top-level import would create a cycle.

| Function | Defined in | Used by | Purpose |
| --- | --- | --- | --- |
| `resolve_audience(db, teacher_id, audience, statuses)` | batches/service.py | exams, classes | "All my students, these students, these batches", limited to students with the right booking status |
| `student_ids_for_teacher(...)`, `students_for_teacher(...)` | bookings/service.py | batches, teachers (`GET /teachers/me/students`) | A teacher's students |
| `is_blocked_for_overdue(db, student_id)` | payments/access.py | exams (start a test), attendance (join a class) | Section 16.9 overdue block |
| `on_booking_completed`, `on_exam_results_published` | certificates/hooks.py | bookings, exams | Issue certificates automatically; run inside the caller's transaction |
| `create_meeting`, `fetch_participants` | integrations/meetings.py | classes, attendance | Automatic Meet/Zoom links and participant reports |
| `notify(...)`, `notify_parent(...)` | notifications/service.py | every module | In-app notification plus email/SMS copies |
| `get_setting(db, key)` | admin/platform_settings.py | payments, attendance, certificates, classes | Admin-editable rules |

### Notifications

`notify()` saves the in-app notification and, when email or SMS is configured, adds rows to `outbound_messages` in the same transaction. The `deliver-messages` job sends them, retries failures up to 5 times, and records the last error. Because the action and its messages commit together, a rolled-back action never sends an email. Parents have no account; `notify_parent()` sends to the parent email or phone saved on the student. Demo accounts from `app.scripts.seed_demo` (see [app/core/demo.py](../backend/app/core/demo.py)) get the in-app notification only, never email or SMS.

### Background jobs

`python -m app.jobs` runs the scheduler; `python -m app.jobs --once [--job NAME]` runs jobs once, for cron or debugging. Run exactly one scheduler. Every job is idempotent: it records what it did (for example `reminder_60_sent_at`), so a restart never sends anything twice.

| Job | Every | What it does |
| --- | --- | --- |
| `deliver-messages` | 1 min | Sends queued email and SMS |
| `exam-clock` | 1 min | Submits attempts whose time is up; moves tests Scheduled → Live → Closed; publishes instant results once every attempt is marked |
| `exam-reminders` | 5 min | "Test starting in 1 hour", once per test |
| `class-reminders` | 1 min | Class reminders 1 hour and 10 minutes before |
| `class-status` | 1 min | Scheduled → Live → Completed; on completion every invitee gets an attendance record (Absent, or Excused with approved leave) |
| `low-attendance-alerts` | 6 h | Alerts students and parents below the minimum, at most once a month per teacher |
| `fee-dues` | 1 h | Monthly and per-class dues once the billing day has come |
| `fee-reminders` | 1 h | Reminders before and on the due date, Due → Overdue, late fee after the grace period |

### Settings the admin manages

`/admin/settings` edits these rows of `platform_settings`. Code reads them with `get_setting(db, key)`. A key never saved returns its default (`admin/platform_settings.py`).

| Group | Keys |
| --- | --- |
| Fees and commission | `commission.tuition_percent`, `fees.due_day`, `fees.days_to_pay`, `fees.reminder_days_before`, `fees.grace_days`, `fees.late_fee`, `fees.prorate_first_month`, `fees.block_after_overdue_days` |
| GST | `gst.enabled`, `gst.rate_percent`, `gst.gstin`, `gst.legal_name`, `gst.address` |
| Classes and attendance | `attendance.join_opens_minutes`, `attendance.late_after_minutes`, `attendance.minimum_percent`, `attendance.teacher_edit_hours` |
| Certificates | `certificates.number_prefix`, `certificates.completion_min_attendance_percent`, `certificates.achievement_min_percent` |

### Where the code differs from the spec's names

- Tests are called exams in code (`exams`, `exam_attempts`, ...), so model names never collide with pytest's `Test*` classes.
- Classes are `live_classes`, because `class` is a Python keyword.
- A teacher's subjects are rows in `teacher_subjects`, so search by subject uses an index.
- The optional Payments table (spec table 12) is replaced by tables 21–25. The permanent transaction log is `ledger_entries`.
- Batches (`student_batches`) are not in the spec's table list; Sections 6.1 and 14.3 need them.

### Data conventions

Set in `app/db/base.py`:

- Primary and foreign keys are BIGINT.
- Every MySQL/MariaDB connection sets the UTC time zone and MySQL 8's strict SQL mode (`db/session.py`), so XAMPP's MariaDB rejects bad data the way MySQL 8 does.
- Every DATETIME stores UTC without a time zone (`app.core.clock.utcnow`). Responses send them with a trailing `Z` (`UTCDateTime`); clients send ISO 8601 with an offset (`UTCDateTimeIn`). Dates shown to users, such as "today" for booking rules, use `APP_TIMEZONE` (default Asia/Kolkata).
- Enums are stored as VARCHAR, so adding a value needs no `ALTER TABLE`.
- Money is DECIMAL(10, 2) in rupees and reaches the client as a string, e.g. `"2500.00"`.
- Constraint and index names follow one naming convention, so migrations are deterministic.

## Authentication and access

1. Login and sign-up return the token and also set it in the `tn_access_token` cookie: httpOnly, SameSite=Lax, and Secure in production.
2. The browser calls `/api/*` on the Next.js origin, which rewrites to FastAPI. The cookie is first-party, so no CORS setup is needed.
3. Server components call FastAPI directly and send the cookie's token as a bearer token (`src/lib/api/server.ts`).
4. `src/proxy.ts` reads the token's role and redirects anyone in the wrong area. It does not verify the token; it only saves a wasted page render.
5. FastAPI checks every request (`app/api/deps.py`): the token must be valid, the user must exist and be active, and the role must match. Blocking a student or suspending a teacher takes effect on their next request.
6. Downloads (PDFs, Excel files, uploaded documents) are plain links to `/api/v1/...`; the same cookie authorises them.

## Frontend

- **Pages** are server components. They fetch with `serverApi()` and pass the data to client components.
- **Client components** call `api()` from `src/lib/api/client.ts` for actions, then `router.refresh()` to re-render with fresh data.
- **Role areas** (`app/student`, `app/teacher`, `app/admin`) each have a `layout.tsx` that loads the user with `requireUser(role)` and defines the grouped sidebar menu.
- **Types** mirror the backend schemas: `src/types/api.ts` for the core, plus `exams.ts`, `classes.ts`, `attendance.ts`, `payments.ts`, `certificates.ts`, `integrations.ts`.
- **Backend address:** `BACKEND_URL` (default `http://127.0.0.1:8000`). The `/api` rewrite is fixed at build time, so Docker passes it as a build argument.

## Adding a feature

1. Write `models.py`, `schemas.py`, `service.py` and `router.py` in `backend/app/modules/<name>/`, ending `router.py` with `routers = [...]`.
2. Import the models in `backend/app/db/models.py` and the router module in `backend/app/api/router.py`. Add `jobs.py` to `JOB_MODULES` in `backend/app/jobs/registry.py` if it has jobs.
3. Run `alembic revision --autogenerate -m "..."`, read the file (add `server_default` for new NOT NULL columns on existing tables), then `alembic upgrade head`.
4. Add tests in `backend/tests/`. Fixtures: `client`, `db`, `admin_token`, `approved_teacher`; helpers in `tests/factories.py`.
5. Add the types in `frontend/src/types/`, the pages under `frontend/src/app/<role>/`, and a menu entry in that role's `layout.tsx`.

## Security checklist (spec Section 13)

| Spec item | How it is handled |
| --- | --- |
| Hash all passwords | Argon2 (`core/security.py`) |
| Validate all inputs on the server | A Pydantic schema on every endpoint |
| Protect forms against CSRF | SameSite=Lax cookie and a JSON-only API on one origin |
| Store documents privately | Kept outside any public folder; type and file signature checked on upload; served only through permission-checked endpoints |
| HTTPS | The API refuses to start in production without `COOKIE_SECURE=true`, a 32+ character `JWT_SECRET` and `DATA_ENCRYPTION_KEY`, or with the fake payment gateway |
| Change the default admin password | There is no default admin. `create_admin` requires a 12+ character password |
| Back up the database daily | `backup` service in `docker-compose.yml` |
| Privacy policy and terms of use | Draft pages at `/privacy` and `/terms`, with placeholders to fill in |
| Store teacher bank details encrypted; keep gateway keys on the server | `core/crypto.py` (Fernet); keys only in backend settings |
| Allow only Meet or Zoom class links | Validated in `classes/service.py` |

Still to do: rate limiting on login and on the public certificate check (certificate numbers are sequential), an audit log of admin actions, cloud storage for uploads, and a font with Indic script support for certificate PDFs.
