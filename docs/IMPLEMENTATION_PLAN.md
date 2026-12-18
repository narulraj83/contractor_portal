# CLMS Contractor Self-Service Portal — Implementation Plan

## 1. Analysis of the environment

| Item | Finding |
|---|---|
| Working directory | Empty — greenfield build in `clms_contractor_portal/` |
| Python | 3.11.3 (`C:\Program Files\Python311`) |
| Node / npm | 24.x / 11.x |
| Existing CLMS DB | Not accessible from here. The sibling `clms-automail` app (read-only reference) uses `contractor.code`, `employee.emp_code`, `department`, `designation`, `category` — the portal keeps the same vocabulary and exposes `external_code` columns on clients / units / contractors / employees so records can be matched to CLMS master data later. |
| Existing CLMS apps | Not modified. |

## 2. Architecture

```
React 19 + TS + MUI  ──Axios (JWT in memory, refresh in httpOnly cookie)──▶  FastAPI /api/v1
                                                                              │ deps: auth → permission → data scope
                                                                              ▼
                                                                       services/  (business rules, workflows, audit, notifications)
                                                                              ▼
                                                                       repositories/ + SQLAlchemy 2.0 ORM
                                                                              ▼
                                                                       SQLite (MySQL-ready)   uploads/ (files outside web root)
APScheduler (in-process) ──▶ expiry jobs (licences, work orders, documents) ──▶ notifications (in-app + SMTP/outbox)
```

* **Routers** only parse input, resolve the current user and call a service.
* **Services** own validation, state transitions, audit logging and notifications; they raise typed `AppError`s that map to one error envelope: `{"error": {"code", "message", "details"}}`.
* **Data scope** (`core/scope.py`): contractor users see only `contractor_id == user.contractor_id`; CLMS users see units granted through `user_scopes` (client / legal entity / unit level) or everything if `all_units_access`.
* **PII**: bank account numbers, UAN, ESI numbers and ID-proof numbers are Fernet-encrypted at rest and masked in API responses unless the caller has `employee:view_sensitive` / `contractor:view_sensitive`.
* **AI-ready**: `services/ai/` defines an `AIProvider` interface. `none` (default) and `rules` (local PDF-text + regex extraction, rule-based compliance assistant) ship; LLM providers plug in without touching the core. All AI output is a *suggestion* requiring human confirmation.

## 3. Database schema (SQLAlchemy models)

All tables have integer PKs, `created_at/updated_at` (UTC), `created_by/updated_by` (FK users) and, where relevant, `is_active` and `is_deleted/deleted_at` (soft delete). Constraint naming convention + Alembic batch mode keep migrations portable to MySQL.

| Area | Tables |
|---|---|
| Identity | `users`, `roles`, `permissions`, `role_permissions`, `user_roles`, `user_scopes`, `refresh_tokens`, `login_history` |
| Masters | `clients`, `legal_entities`, `units`, `lookup_values` (company types, contractor categories, service types, licence types, departments, designations, shifts, employee categories) |
| Contractor | `contractors`, `contractor_contacts`, `contractor_client_mapping`, `contractor_approvals` |
| Licence | `contractor_licences`, `licence_renewals` (holds the previous licence snapshot → history) |
| Work order | `work_orders`, `work_order_assignments`, `work_order_extensions` |
| Employee | `employees`, `employee_work_order_mapping`, `employee_documents` |
| Documents | `document_categories` (configurable requirements), `contractor_documents` (central versioned store), `document_approvals` |
| System | `notifications` (unique `user_id + dedup_key` prevents duplicate scheduled alerts), `audit_logs`, `system_settings` |

## 4. Workflows

* **Contractor**: `DRAFT → SUBMITTED → UNDER_REVIEW → APPROVED | REJECTED → ACTIVE ⇄ INACTIVE`; `REJECTED → (edit) → SUBMITTED`. Reference `CSP-YYYY-NNNNN`. Duplicate check on PAN / GSTIN / registration number (configurable).
* **Licence**: `DRAFT → SUBMITTED → APPROVED | REJECTED`; validity computed (`VALID / EXPIRING / EXPIRED`). Renewal: `DRAFT → SUBMITTED → APPROVED | REJECTED`; approval copies new dates/number onto the licence and keeps the old values in the renewal row.
* **Work order**: `CREATED → ASSIGNED → ACKNOWLEDGED → ACTIVE → COMPLETED | CLOSED`; extensions logged.
* **Deployment rules**: work order ACTIVE and within dates; contractor ACTIVE; mandatory licence types valid at the unit; work order manpower and licence manpower not exceeded; no duplicate active deployment.
* **Documents**: `SUBMITTED → APPROVED | REJECTED`; resubmission creates version n+1 and supersedes the previous one.

## 5. API (prefix `/api/v1`)

auth (`login, refresh, logout, me, register, change-password`), users, masters, contractors (+ `submit, start-review, approve, reject, activate, deactivate, history, mappings`), licences (+ `submit, approve, reject, renew, renewals, approve-renewal, reject-renewal, history`), work-orders (+ `assign, acknowledge, extend, activate, complete, close, documents`), employees (+ `transfer, exit, activate, deactivate, history, import/template, import/preview, import, import/{id}/errors`), documents (+ `upload, download, preview, approve, reject, resubmit, versions, history`), dashboard (`contractor, admin`), notifications (+ `read, read-all, unread-count`), reports (`/reports`, `/reports/{key}?format=json|xlsx|pdf`), admin (`settings, document-categories, audit-logs, login-history, jobs/run-expiry-check`), ai (`status, extract/licence, extract/employee, verify-document, compliance-summary`).

## 6. Screens

**Contractor menu**: Dashboard · Company Registration · Licences · Work Orders · Employees (list, add/edit, bulk upload) · Documents · Notifications · Reports · Users (contractor admin).

**CLMS menu**: Admin Dashboard · Contractors (review queue, detail, approve/reject/activate) · Licences & Renewals · Work Orders (create/assign/extend/close) · Employees · Document Review · Reports · Notifications · Masters · Settings (alert intervals, document requirements) · Users · Audit Logs.

## 7. Phase plan

1. Project init, DB models + Alembic, auth (JWT, refresh, lockout, login history), RBAC, layouts.
2. Contractor registration, approval workflow, contractor dashboard.
3. Licences, renewals, expiry scheduler and alerts.
4. Work orders, acknowledgement, validation.
5. Employees, bulk upload, work-order mapping.
6. Documents: upload, preview, approval, versions.
7. Admin dashboard, reports (xlsx/pdf), notifications, audit logs.
8. AI-ready services, tests, docs, Windows scripts.

Each phase ends with: run the app, run tests, verify API + DB, fix, document.
