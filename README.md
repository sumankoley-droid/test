# TutorNest

An online tuition platform. Students find verified teachers, book tuition, join online classes, take tests, pay fees and receive certificates. Teachers run classes, tests and attendance and track their earnings. Admins verify teachers and manage the platform.

The product spec is [Tuition Management System.docx](Tuition%20Management%20System.docx). Every feature in its Sections 1–17 is built; [docs/FEATURES.md](docs/FEATURES.md) maps each one to its screen and lists what is only partly done. How the code is organised is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

| Layer | Technology |
| --- | --- |
| Web app | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| API | FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Background jobs | `python -m app.jobs`: reminders, monthly fee dues, email and SMS delivery |
| Database | MySQL 8.4 |
| Auth | JWT in an httpOnly cookie, Argon2 password hashing |

## Run everything with Docker

```bash
cp .env.example .env                    # set the passwords and JWT_SECRET
cp backend/.env.example backend/.env    # optional: email, SMS, Razorpay, Zoom, Google keys
docker compose up --build
docker compose exec backend python -m app.scripts.create_admin --email you@yourdomain.in --name "Your Name"
```

Open http://localhost:3000. The API docs are at http://localhost:8000/api/docs.

Compose starts five services: `mysql`, `backend` (the API, which applies migrations at start), `scheduler` (background jobs; run exactly one), `frontend`, and `backup`. The backup service writes a compressed database dump to `./backups` every day. Old dumps are not deleted automatically.

## Local development

Start MySQL with `docker compose up -d mysql`, or use any MySQL 8 server with a `tutornest` database and user.

Backend (Python 3.12+):

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env
alembic upgrade head
python -m app.scripts.create_admin --email you@yourdomain.in --name "Your Name"
uvicorn app.main:app --reload
```

In a second terminal, still in `backend` with the virtual environment active, start the background jobs: `python -m app.jobs`.

Frontend (Node.js 20.9+), in a third terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. Next.js forwards `/api/*` to the API at `http://127.0.0.1:8000`; to use another address, set `BACKEND_URL` in `frontend/.env.local`.

In development, payments use a fake gateway: the fees page shows a "Simulate payment (development)" button and no money moves.

## Windows with XAMPP (no Docker)

XAMPP's "MySQL" is MariaDB; version 10.4 or newer works. The app sets MySQL 8's strict SQL mode on every connection, so it behaves the same as on MySQL 8.

1. Start MySQL in the XAMPP Control Panel. You don't need Apache.
2. Create the database and a user, in phpMyAdmin (SQL tab) or with `C:\xampp\mysql\bin\mysql.exe -u root`:

   ```sql
   CREATE DATABASE tutornest CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'tutornest'@'localhost' IDENTIFIED BY 'choose-a-password';
   CREATE USER 'tutornest'@'127.0.0.1' IDENTIFIED BY 'choose-a-password';
   GRANT ALL PRIVILEGES ON tutornest.* TO 'tutornest'@'localhost';
   GRANT ALL PRIVILEGES ON tutornest.* TO 'tutornest'@'127.0.0.1';
   ```

3. Copy `backend\.env.example` to `backend\.env`. Set `MYSQL_HOST=127.0.0.1`, set `MYSQL_PASSWORD` to the password above, and set `PUBLIC_APP_URL=http://localhost:3005`.
4. Install the dependencies once:

   ```powershell
   cd backend; python -m venv .venv; .venv\Scripts\pip install -r requirements-dev.txt; cd ..
   cd frontend; npm ci; cd ..
   ```

5. Start everything: double-click `start-dev.cmd`, or run `.\start-dev.ps1`. It checks the prerequisites, then opens three windows:
   - **TutorNest - API:** applies migrations, then runs on port 8001.
   - **TutorNest - Jobs:** the background scheduler.
   - **TutorNest - Web:** the web app at http://localhost:3005.

   These ports avoid the common 3000 and 8000. Change them with `-ApiPort` and `-WebPort`, and keep `PUBLIC_APP_URL` in step.
6. Create your admin account once: `cd backend; .venv\Scripts\python -m app.scripts.create_admin --email you@yourdomain.in --name "Your Name"`.

Stop a part by closing its window. To browse the data, open phpMyAdmin from the XAMPP Control Panel and pick the `tutornest` database.

## Demo data

To see the site as families and tutors will, fill it with made-up tutors and students:

```bash
cd backend
python -m app.scripts.seed_demo        # Windows: .venv\Scripts\python -m app.scripts.seed_demo
```

This adds 25 verified tutors in 14 cities, 3 tutors awaiting verification and 18 students. They come with finished tuitions and reviews, ongoing tuitions that the fee job bills every month, and new booking requests. Every demo account uses the password `Demo@2026`: log in as the tutor `demo.ananya.sharma@example.com` or the student `demo.aarav.gupta@example.com`, for example. Running it twice adds nothing.

- Demo accounts get in-app notifications but never email or SMS, because their phone numbers are made up and could belong to real people.
- Remove the demo data before launch, and before real tutors join: `python -m app.scripts.seed_demo --remove` deletes every demo account (the emails starting with `demo.` at `example.com`) with its bookings, reviews, fees, classes and uploaded files. A live site must not show fake tutors or reviews.
- The script will not run when `ENVIRONMENT=production`.

## Free hosting

To put the app online at no cost with Render and TiDB Cloud, follow [docs/DEPLOY_FREE.md](docs/DEPLOY_FREE.md).

## Connecting real services

All keys go in `backend/.env`; [backend/.env.example](backend/.env.example) lists them. Each service is optional and stays off until configured.

| Service | Settings | Notes |
| --- | --- | --- |
| Razorpay payments | `PAYMENT_GATEWAY=razorpay`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | Register the webhook `{PUBLIC_APP_URL}/api/v1/fees/payments/webhook` for `payment.captured`, `payment.failed`, `refund.processed` and `refund.failed`. The payment page loads `checkout.razorpay.com/v1/checkout.js`. |
| Email | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` | Any SMTP provider. Sent by the scheduler. |
| SMS | `SMS_PROVIDER=twilio` and the `TWILIO_*` keys, or `console` to only log | Indian SMS routes also need DLT-registered templates. |
| Zoom links and reports | `ZOOM_ACCOUNT_ID`, `ZOOM_CLIENT_ID`, `ZOOM_CLIENT_SECRET` | A Server-to-Server OAuth app on your Zoom account, with scopes `meeting:write:meeting:admin` and `report:read:list_meeting_participants:admin`. Participant reports need a paid Zoom plan. |
| Google Meet links | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Enable the Calendar API and the Meet REST API. Create a Web OAuth client with redirect URI `{PUBLIC_APP_URL}/api/v1/integrations/google/callback`. Each teacher connects their own account at `/teacher/integrations`. |

For production also set `ENVIRONMENT=production`, `COOKIE_SECURE=true`, a 32+ character `JWT_SECRET`, `DATA_ENCRYPTION_KEY` (it encrypts bank details and OAuth tokens), and `PUBLIC_APP_URL` (used in emails, QR codes and OAuth redirects). The API refuses to start in production without them, or with the fake payment gateway.

## Tests and checks

```bash
cd backend && pytest && ruff check .                   # in-memory SQLite, no MySQL needed
cd frontend && npm run typecheck && npm run build
```

`qa/system_tests.py` runs the spec's testing checklist (Section 12) against a running copy of the app and writes an Excel report to `qa/reports/`. Point it at a throwaway database only: it creates test users and moves class and test times into the past. Its docstring has the command.

## Database changes

Change the models, then generate and apply a migration:

```bash
cd backend
alembic revision --autogenerate -m "describe the change"
alembic upgrade head
```

Read the generated file in `backend/alembic/versions/` before committing it. Autogenerate does not add defaults for new NOT NULL columns on tables that may already hold rows; add `server_default` yourself, as the second migration does.

## Known limitations

- Razorpay, Zoom, Google, SMTP and Twilio are tested only against mocked responses. Test each one with your real accounts before launch.
- Certificate PDFs use a Latin-only font, so names written in Indic scripts print as boxes.
- Payouts to teachers are recorded by hand after the admin transfers the money.
- Course sales (Section 18) has database tables but no screens or API yet.
- Uploaded files are stored on the server's disk, or in the database with `UPLOAD_STORE=database`; there is no S3 or other cloud storage connector.
