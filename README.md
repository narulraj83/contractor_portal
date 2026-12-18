# CLMS – Contractor Self-Service Portal (CSSP)

A web portal where contractors register their company, maintain labour licences, acknowledge work orders,
manage their workforce and upload compliance documents, and where the CLMS team reviews, approves and
monitors all of it.

| Layer | Stack |
|---|---|
| Frontend | React 19, TypeScript, Vite, Material UI, React Router, Axios, React Hook Form + Zod, Recharts |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2, Pydantic 2, Alembic, PyJWT, Argon2, APScheduler, Pandas/OpenPyXL, ReportLab |
| Database | SQLite (default). The schema and queries are portable to MySQL, but MySQL has not been tested yet. |

Design, data model and workflow details: [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md).

---

## Quick start on Windows 11

### 1. Prerequisites

| Tool | Version | Check with |
|---|---|---|
| Python | 3.11 or newer | `py -3.11 --version` |
| Node.js | 20 or newer (tested on 24) | `node --version` |
| Git (optional) | any | `git --version` |

Install Python from python.org and tick **"Add python.exe to PATH"**. Install Node.js LTS from nodejs.org.

### 2. Set up (once)

Open **PowerShell** in the `clms_contractor_portal` folder:

```powershell
scripts\setup_backend.bat -Sample   # venv, packages, backend\.env with generated secrets, database + demo data
scripts\setup_frontend.bat          # npm packages, frontend\.env
```

`setup_backend` creates `backend\.env` with a random `SECRET_KEY` and `PII_ENCRYPTION_KEYS`.
**Back up `PII_ENCRYPTION_KEYS`.** Without it, the encrypted bank account, UAN, ESI and ID numbers can't be read.

Leave out `-Sample` for an empty database that holds only the reference data: roles, document categories
and lookups.

### 3. Run

```powershell
scripts\start_all.bat               # opens two windows: API (8010) and web (5180)
```

Or start each part on its own with `scripts\start_backend.bat` and `scripts\start_frontend.bat`.

* Portal: <http://127.0.0.1:5180>
* API health check: <http://127.0.0.1:8010/api/v1/health>
* API docs (non-production only): <http://127.0.0.1:8010/api/v1/docs>

The default ports are 8010 and 5180, not 8000 and 5173, so the portal can run next to other local
projects. To change them, edit `VITE_PORT` and `VITE_BACKEND_URL` in `frontend\.env`, start the API with
`start_backend.ps1 -Port <n>`, and update `CORS_ORIGINS` in `backend\.env`.

### 4. Demo accounts (with `-Sample`)

All demo users share one password: the `SEED_USER_PASSWORD` value in `backend\.env`. If you left it empty,
setup generated a password and printed it once. All companies and people in the demo data are fictional.

| Username | Role | Notes |
|---|---|---|
| `clms.admin` | CLMS Admin | All units; users, masters, settings, audit |
| `clms.approver` | CLMS Approver | Sunrise Manufacturing units only |
| `compliance` | Compliance Officer | All units |
| `clms.viewer` | CLMS Viewer | Hyderabad Plant only (read-only) |
| `lakshmi.admin` | Contractor Admin | Sri Lakshmi Facility Services (active, full data set) |
| `lakshmi.hr` | Contractor HR Executive | Employees and bulk upload |
| `lakshmi.docs` | Contractor Document Coordinator | Licences and documents; sensitive employee fields masked |
| `metro.admin` | Contractor Admin | Licence lapsed, so new deployments are blocked |
| `greenleaf.admin` | Contractor Admin | Registration submitted (in the review queue) |
| `apex.admin` | Contractor Admin | Registration still in draft |
| `coastal.admin` | Contractor Admin | Registration rejected (resubmission flow) |

To reset the demo database: `backend\.venv\Scripts\python backend\scripts\init_db.py --reset --sample`
(development only; it deletes `backend\data\cssp.db`).

---

## What's included

* **Registration and approval:** self-registration; draft, submit, review, approve or reject, then activate.
  Reference numbers look like `CSP-YYYY-NNNNN`. The portal blocks duplicate PAN, GSTIN and registration
  numbers, checks completeness before submission, and records the approval history.
* **Licences and renewals:** licence register with validity status and deployed vs approved manpower.
  Renewal applications are prefilled from the current licence, and the licence stays valid while its
  renewal is reviewed. Expiry alerts go out at configurable intervals (90/60/30/15/7/0 days by default).
* **Work orders:** create, assign, acknowledge, activate, extend, then complete or close. The portal
  enforces the manpower cap, mandatory licences and validity periods when employees are deployed.
* **Employees:** create, edit, transfer, exit, activate or deactivate, with deployment history.
  Sensitive identifiers are encrypted and masked by role. Bulk Excel upload covers the template download,
  column mapping, row validation, preview, import of the valid rows and an error report.
* **Documents:** each entity has a requirement checklist. Supported files are PDF, JPG, PNG, XLS and XLSX,
  with file types checked by content (magic bytes). Documents are versioned, reviewed (approve or reject
  with remarks), flagged as possible duplicates by SHA-256, previewed in the portal and tracked for expiry.
* **Dashboards:** a contractor dashboard (11 cards, pending tasks, charts, expiry calendar, notifications)
  and a CLMS dashboard (client, unit, contractor and date filters, approval queue, distributions,
  registration trend). All figures come from the database.
* **Notifications:** in-app notifications with read and unread state, plus email. Without SMTP settings,
  emails are written to `backend\data\outbox\*.eml`. A daily scheduler sends expiry alerts and avoids
  duplicates.
* **Reports:** 14 reports with search, filters, sorting and pagination, exportable to Excel and PDF.
* **Administration:** users with roles and client, legal-entity or unit scopes; client, legal-entity, unit
  and lookup masters; alert intervals and rule switches; document categories; audit log and login history.
* **Optional assistant:** rule-based extraction of licence and employee fields from PDFs, document checks
  and a compliance summary. It runs locally (`AI_PROVIDER=rules`) with no external service, never changes
  records on its own, and you can switch it off with `AI_PROVIDER=none`.

### Roles

Contractor roles: Contractor Admin, HR Executive, Document Coordinator.
CLMS roles: CLMS Admin, Approver, Compliance Officer, Viewer.

The API enforces every permission, contractor data isolation and unit scoping. The UI only hides
navigation the user can't use. The full matrix is in [backend/app/core/permissions.py](backend/app/core/permissions.py).

---

## Configuration (`backend\.env`)

| Key | Purpose |
|---|---|
| `ENVIRONMENT` | `development` / `production`. Production requires a strong `SECRET_KEY`, `COOKIE_SECURE=true`, and disables API docs. |
| `SECRET_KEY` | JWT signing key (≥ 32 chars). Generated by setup. |
| `PII_ENCRYPTION_KEYS` | Fernet key(s), newest first, comma-separated (allows key rotation). Generated by setup. |
| `DATABASE_URL` | Default `sqlite:///./data/cssp.db`. |
| `UPLOAD_DIR`, `MAX_UPLOAD_MB` | Upload storage folder, outside any web-served directory, and size limit. |
| `APP_TIMEZONE` | Used for "today", validity and expiry calculations (default `Asia/Kolkata`). |
| `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` | Session lifetimes. The access token lives only in browser memory; the refresh token is an httpOnly cookie that rotates on use. |
| `MAX_FAILED_LOGINS`, `LOCKOUT_MINUTES` | Account lockout. |
| `CORS_ORIGINS` | Allowed browser origins. |
| `ALLOW_SELF_REGISTRATION` | Show or hide contractor self-registration. |
| `SMTP_*`, `MAIL_FROM` | Email delivery. Leave `SMTP_HOST` empty to use the outbox folder instead. |
| `SCHEDULER_ENABLED`, `EXPIRY_JOB_HOUR` | Daily expiry-alert job. A catch-up run also happens shortly after startup. |
| `AI_PROVIDER` | `rules` (local) or `none`. |
| `SEED_USER_PASSWORD` | Demo-data password, used only by `init_db.py --sample`. |

Alert intervals, the expiring-soon window, email events, the minimum employee age and the
document-blocking rule are changed at runtime under **Administration → Settings**.

---

## Tests

```powershell
scripts\run_tests.bat
```

This runs:

* **Backend:** `pytest`, 52 tests covering auth, lockout and refresh-token reuse, RBAC and scoping,
  registration workflow, licences and renewals, work orders and manpower rules, employees and bulk import,
  documents (validation, versions, path safety), notifications, reports and settings.
* **Frontend:** `tsc -b` type check, then `vitest`, 27 tests covering form validation, the API client
  (token refresh, error mapping), components, role-based navigation and page guards, and the sign-in to
  dashboard workflow.

---

## Project layout

```
clms_contractor_portal/
├─ .claude/             Claude Code project skill + agent (index: Skills.md, Agents.md)
├─ backend/
│  ├─ app/
│  │  ├─ api/v1/        REST endpoints (one module per area)
│  │  ├─ core/          config, security, permissions, dependencies, errors
│  │  ├─ db/            base classes, session, reference + sample seed
│  │  ├─ models/        SQLAlchemy models (30 tables)
│  │  ├─ schemas/       Pydantic request/response models
│  │  ├─ services/      business rules, scheduler, email, storage, reports, ai/
│  │  └─ utils/         validators, dates, files, export, pagination
│  ├─ migrations/       Alembic
│  ├─ scripts/          init_env.py, init_db.py
│  ├─ tests/            pytest suite
│  ├─ uploads/          uploaded files (git-ignored; never served directly)
│  └─ data/             SQLite DB, email outbox (git-ignored)
├─ frontend/
│  └─ src/
│     ├─ api/           axios client + typed services
│     ├─ components/    shared UI (tables, dialogs, documents, charts…)
│     ├─ contexts/      auth, toast, masters cache
│     ├─ layouts/ routes/ pages/ hooks/ utils/ types/
│     ├─ modules/       feature screens (auth, dashboard, contractors, licences, workOrders,
│     │                 employees, documents, notifications, reports, admin)
│     └─ test/          vitest suites
├─ docs/
└─ scripts/             Windows setup / start / test scripts
```

---

## Going to production

1. Set `ENVIRONMENT=production`, `COOKIE_SECURE=true` and the real `CORS_ORIGINS`, and serve over HTTPS.
2. Build the UI with `cd frontend; npm run build`. Serve `frontend\dist` from a web server and
   reverse-proxy `/api` to the API, so both share one origin. Otherwise set `VITE_API_BASE` before building.
3. Run the API behind the proxy: `.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8010`.
   Each process starts its own scheduler. If you run several processes, set `SCHEDULER_ENABLED=true` on
   exactly one of them.
4. Configure SMTP, back up `backend\data` and `backend\uploads` together with `PII_ENCRYPTION_KEYS`, and
   restrict file-system access to the uploads folder.
5. For MySQL, set `DATABASE_URL=mysql+pymysql://…`, install a driver (`pip install pymysql`) and run
   `alembic upgrade head`. Test this before relying on it.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Port 5180 is already in use` | Another program holds the port. Change `VITE_PORT` in `frontend\.env`. |
| Login works but the page shows *Cannot reach the server* | The API isn't running, or `VITE_BACKEND_URL` points to the wrong port. |
| `PowerShell … running scripts is disabled` | Use the `.bat` wrappers, or run `powershell -ExecutionPolicy Bypass -File scripts\<name>.ps1`. |
| Vitest reports *failed to find the current suite* | Run it from a path with the real drive-letter case (`D:\…`). A lowercase `d:` (for example from Git Bash) makes Vitest load two copies of itself. `run_tests.ps1` handles this. |
| Emails don't arrive | Without `SMTP_HOST`, look in `backend\data\outbox`. Otherwise check the notification's email status on the Notifications page. |

## Constraints respected

* Existing CLMS applications (`clms-automail`, `clms-OCR`) were not modified.
* No credentials are hard-coded. Secrets live only in the git-ignored `.env`.
* Uploaded files are stored outside public folders under random names, and the database holds only their
  metadata.
* Sensitive identifiers are encrypted at rest, masked by role, and masked in audit logs.
