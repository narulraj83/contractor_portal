---
name: cssp-portal-dev
description: Conventions, commands and verification steps for the CLMS Contractor Self-Service Portal (CSSP) — FastAPI + SQLAlchemy + Alembic backend, React + TypeScript + Vite + MUI frontend, SQLite (MySQL-ready). Use when adding or changing any portal module (registration, licences, work orders, employees, documents, dashboards, notifications, reports, masters, users, audit), fixing a bug in it, or verifying it.
---

# CLMS Contractor Self-Service Portal — development playbook

Project root: `clms_contractor_portal/` (`backend/`, `frontend/`, `scripts/`, `docs/`, `README.md`).
Read `README.md` for setup and `docs/IMPLEMENTATION_PLAN.md` for the module scope before larger changes.

## Hard rules (from the project brief — never break)

- Never hardcode passwords, secret keys or credentials. Secrets live only in `backend/.env` (created by `scripts/init_env.py`); never print or copy them.
- Never hardcode dashboard data — every number comes from the database.
- Sensitive identity data (Aadhaar, PAN, bank account, UAN, ESIC) is Fernet-encrypted at rest, duplicate-checked through an HMAC hash, and shown masked unless the user has `employee:view_sensitive`.
- Uploaded files are stored outside public directories under unique names, through `app/services/storage.py`; never store binaries in the database; reject path traversal and spoofed file types.
- Do not modify sibling CLMS applications (`clms-automail`, `clms-OCR`, the Auto Mail migration project) without explicit approval. Do not delete or overwrite existing files, or duplicate tables or components.
- A module is "done" only when its backend, frontend, database migration and tests are all verified.

## Backend (`backend/app`)

| Layer | Where | Notes |
|---|---|---|
| Routes | `api/v1/<module>.py`, registered in `api/v1/router.py` | Thin: validate, call a service, return a schema |
| Auth / RBAC | `core/deps.py` (`UserContext`, `require(...)`, `require_any(...)`), `core/permissions.py` (`ROLE_PERMISSIONS`) | Add new permissions to `ROLE_PERMISSIONS`; never check role names in services |
| Data isolation | `UserContext.scope_contractor_column(stmt, contractor_col, unit_col)` | Contractor users see only their contractor; CLMS users only their units. Apply on every list or get query |
| Business logic | `services/*_service.py` | Raise `core/exceptions.py` errors (`ValidationFailed`, `NotFound`, `Forbidden`, `Conflict`, `BusinessRuleViolation`) |
| Error envelope | `{"error": {code, message, details}}` | `details` = `[{"field", "message"}]` so the frontend can mark form fields |
| Audit | `audit_service.log(db, ctx, action, entity, id, summary, diff)` | Every create, update or status change; use `snapshot()` + `diff()` |
| Notifications | `notification_service.notify(...)` | Email is sent after commit (written to `data/outbox` when no SMTP) |
| Lookups | `LookupValue` (Masters → Reference lists) | Department, designation, category, shift, licence/WO/company type store the **code**. State stores the **label**, validated by `lookup_service.ensure_state` |
| Settings | `settings_service.get_setting` | Alert intervals and rules are configurable, never constants |
| Scheduler | `services/scheduler.py` (APScheduler) | Run it in exactly one process in production |
| AI | `services/ai/` (`rules_provider.py`) | Rule-based and provider-swappable; output is always "verify before acting" |
| Schema changes | `models/` + a new Alembic revision in `migrations/` (batch mode for SQLite) | Never edit an applied revision |

## Frontend (`frontend/src`)

- API calls only through `api/services.ts` (shared axios client `api/client.ts`, with refresh-token rotation). Types live in `types/index.ts`.
- Pages are lazy routes in `routes/AppRouter.tsx`, guarded by permission; menu entries come from `routes/navigation.tsx`.
- Forms: React Hook Form + Zod (`utils/validation.ts`, module `schema.ts`), `RHFText` / `RHFSelect`, and `applyServerErrors` for 422 details.
- Lookup dropdowns come from `useMasters()` (`options(cat)`, `label(cat, code)`) — never hardcode lists.
- Lists use `usePagedList` + `DataTable` + `FilterBar`; dates use `utils/format.ts` (`DD-Mon-YYYY`).
- MUI 9: no Typography system props (use `sx`), Grid uses `size`, TextField uses `slotProps`. Charts (Recharts) use `isAnimationActive={false}` and the palette in `components/Charts.tsx`.

## Commands (Windows)

```powershell
scripts\setup_backend.ps1 -Sample   # venv, .env, migrate, seed demo data
scripts\setup_frontend.ps1
scripts\start_all.ps1               # API on 8010, UI on 5180 (/api is proxied)
scripts\run_tests.ps1
```

- Backend tests: `backend\.venv\Scripts\python -m pytest -q`
- Frontend: `npx tsc -b` and `npx vitest run`, run **from PowerShell on `D:\...`**. A lowercase `d:` path (Git Bash) loads Vitest twice and fails with "failed to find the current suite".
- Reset demo data: `python scripts/init_db.py --reset --sample` (backend folder, server stopped).
- Ports 8000 and 5173 belong to other applications — do not use or stop them.

## Definition of done for a change

1. Backend: service + route + permission + data-isolation scope + audit entry; a pytest that covers the rule, including a forbidden or other-contractor case.
2. Database: model + Alembic revision; `alembic upgrade head` and `alembic check` clean.
3. Frontend: `tsc -b` clean, Vitest passing, and the screen checked in a browser (no console errors, no HTTP ≥ 400), desktop and 390 px mobile.
4. Report what was verified and what was not, plainly.
