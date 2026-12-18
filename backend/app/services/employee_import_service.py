"""Bulk employee upload: Excel template → column mapping → row validation (format, duplicates in
file and DB, work order / manpower / licence rules) → preview → import of valid rows → error report.
Preview sessions are stored as JSON next to the uploads (never in a public folder)."""

from __future__ import annotations

import io
import json
import re
import uuid
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import UserContext
from app.core.exceptions import AppError, Forbidden, NotFound, ValidationFailed
from app.core.security import utcnow
from app.models import LookupValue, WorkOrder
from app.models.enums import LookupCategory
from app.schemas.employee import ID_PROOF_TYPES, EmployeeIn
from app.services import audit_service, employee_service, notification_service
from app.services.contractor_service import require_active
from app.services.notification_service import Event
from app.utils.files import validate_upload

MAX_ROWS = 2000

# key, header, required, aliases
COLUMNS: list[tuple[str, str, bool, tuple[str, ...]]] = [
    ("employee_code", "Employee Code", True, ("emp code", "code", "employee id", "emp id")),
    ("name", "Employee Name", True, ("name", "full name")),
    ("date_of_birth", "Date of Birth", True, ("dob", "birth date")),
    ("gender", "Gender", True, ("sex",)),
    ("father_spouse_name", "Father / Spouse Name", False, ("father name", "spouse name", "father/spouse name")),
    ("mobile", "Mobile", False, ("mobile number", "phone", "mobile no")),
    ("email", "Email", False, ("email address", "e-mail")),
    ("address", "Address", False, ()),
    ("emergency_contact_name", "Emergency Contact Name", False, ()),
    ("emergency_contact_number", "Emergency Contact Number", False, ("emergency contact", "emergency number")),
    ("date_of_joining", "Date of Joining", True, ("doj", "joining date")),
    ("work_order_number", "Work Order Number", False, ("work order", "wo number", "wo no")),
    ("department", "Department", False, ("dept",)),
    ("designation", "Designation", False, ()),
    ("category", "Category", False, ("skill category", "skill")),
    ("shift", "Shift", False, ()),
    ("uan", "UAN", False, ("uan number", "pf uan")),
    ("esi_number", "ESI Number", False, ("esi", "esic number", "esi no")),
    ("id_proof_type", "ID Proof Type", False, ()),
    ("id_proof_number", "ID Proof Number", False, ("id number",)),
]
KEYS = [c[0] for c in COLUMNS]
REQUIRED = {c[0] for c in COLUMNS if c[2]}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower().replace("*", "")).strip()


def auto_map(headers: list[str]) -> dict[str, str | None]:
    lookup = {}
    for key, header, _, aliases in COLUMNS:
        for name in (key.replace("_", " "), header, *aliases):
            lookup.setdefault(_norm(name), key)
    mapping: dict[str, str | None] = dict.fromkeys(KEYS)
    for h in headers:
        key = lookup.get(_norm(h))
        if key and mapping[key] is None:
            mapping[key] = h
    return mapping


# ---------- template ----------
def build_template(db: Session, ctx: UserContext) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Employees"
    bold, fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E79")
    for i, (_, header, req, _) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=i, value=header + (" *" if req else ""))
        cell.font, cell.fill = bold, fill
        ws.column_dimensions[cell.column_letter].width = max(14, len(header) + 4)
    ws.freeze_panes = "A2"
    gender_dv = DataValidation(type="list", formula1='"Male,Female,Other"', allow_blank=False)
    ws.add_data_validation(gender_dv)
    gender_dv.add("D2:D2000")
    idp = DataValidation(type="list", formula1='"' + ",".join(ID_PROOF_TYPES) + '"', allow_blank=True)
    ws.add_data_validation(idp)
    idp.add("S2:S2000")
    for col in ("C", "K"):
        for r in range(2, 2001):
            ws[f"{col}{r}"].number_format = "yyyy-mm-dd"
    for col in ("A", "F", "J", "Q", "R", "T"):
        for r in range(2, 2001):
            ws[f"{col}{r}"].number_format = "@"

    ref = wb.create_sheet("Reference")
    ref.append(["Instructions"])
    ref["A1"].font = Font(bold=True)
    for line in [
        "Fill one employee per row on the 'Employees' sheet. Columns marked * are mandatory.",
        "Dates: YYYY-MM-DD (DD-MM-YYYY and DD/MM/YYYY are also accepted).",
        "Gender: Male / Female / Other. Mobile: 10-digit Indian number. UAN: 12 digits. ESI: 10-17 digits.",
        "Work Order Number must be an active work order assigned to you. Leave blank to register without deployment.",
        "Do not change the header row. Maximum rows per upload: 2000.",
    ]:
        ref.append([line])
    ref.append([])
    wos = list(db.scalars(select(WorkOrder).where(WorkOrder.contractor_id == ctx.contractor_id,
                                                  WorkOrder.is_deleted.is_(False))))
    ref.append(["Your work orders", "Unit", "Status", "End date", "Approved manpower"])
    for wo in wos:
        ref.append([wo.work_order_number, wo.unit_name, wo.status, wo.end_date, wo.approved_manpower])
    ref.append([])
    for cat in (LookupCategory.DEPARTMENT, LookupCategory.DESIGNATION, LookupCategory.EMPLOYEE_CATEGORY,
                LookupCategory.SHIFT):
        vals = db.scalars(select(LookupValue.code).where(LookupValue.category == cat, LookupValue.is_active.is_(True)))
        ref.append([cat.title().replace("_", " ") + " codes", ", ".join(vals)])
    ref.column_dimensions["A"].width = 60
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------- parsing ----------
def _cell(v) -> str | None:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return v.date().isoformat()
    if isinstance(v, (datetime, date)):
        return (v.date() if isinstance(v, datetime) else v).isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    s = str(v).strip()
    return s or None


def _date(v: str | None) -> str | None:
    if not v:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(v, fmt).date().isoformat()  # noqa: DTZ007
        except ValueError:
            continue
    return v  # let pydantic report it


def read_workbook(content: bytes) -> tuple[list[str], list[dict]]:
    try:
        df = pd.read_excel(io.BytesIO(content), sheet_name=0, dtype=object)
    except Exception as exc:
        raise ValidationFailed("The file could not be read as an Excel workbook.") from exc
    headers = [str(c) for c in df.columns]
    if len(df) > MAX_ROWS:
        raise ValidationFailed(f"A maximum of {MAX_ROWS} rows can be uploaded at once.")
    rows = []
    for idx, rec in enumerate(df.to_dict(orient="records"), start=2):
        values = {str(k): _cell(v) for k, v in rec.items()}
        if any(values.values()):
            rows.append({"row_number": idx, "raw": values})
    return headers, rows


def _session_dir() -> Path:
    d = get_settings().upload_dir / "imports"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------- validation ----------
def _validate_rows(db: Session, ctx: UserContext, rows: list[dict], mapping: dict[str, str | None]) -> list[dict]:
    contractor_id = ctx.contractor_id
    wo_by_number = {w.work_order_number.upper(): w for w in db.scalars(select(WorkOrder).where(
        WorkOrder.contractor_id == contractor_id, WorkOrder.is_deleted.is_(False)))}
    codes = Counter((r["raw"].get(mapping["employee_code"] or "") or "").upper() for r in rows)
    seen_ident: set[str] = set()
    seen_uan: set[str] = set()
    pending_wo: Counter = Counter()
    pending_unit: Counter = Counter()
    out = []
    for r in rows:
        data = {k: r["raw"].get(col) if col else None for k, col in mapping.items()}
        for k in ("date_of_birth", "date_of_joining"):
            data[k] = _date(data.get(k))
        errors: list[dict] = []
        wo = None
        wo_num = data.pop("work_order_number", None)
        if wo_num:
            wo = wo_by_number.get(wo_num.upper())
            if wo is None:
                errors.append({"field": "work_order_number", "message": f"Work order '{wo_num}' not found"})
        try:
            emp = EmployeeIn(**{k: v for k, v in data.items() if v is not None}, work_order_id=wo.id if wo else None)
        except ValidationError as exc:
            errors += [{"field": ".".join(str(p) for p in e["loc"]) or "row", "message": e["msg"].replace("Value error, ", "")}
                       for e in exc.errors()]
            emp = None
        if emp is not None:
            errors += employee_service.validate_dates(db, emp.date_of_birth, emp.date_of_joining)
            ident = employee_service.identity_hash(emp.name, emp.date_of_birth, emp.mobile, emp.father_spouse_name)
            uh = employee_service.uan_hash(emp.uan)
            errors += employee_service.find_duplicates(db, contractor_id, emp.employee_code, ident, uh)
            if codes[emp.employee_code.upper()] > 1:
                errors.append({"field": "employee_code", "message": "Employee code is repeated in the file"})
            if ident in seen_ident:
                errors.append({"field": "name", "message": "Same employee appears more than once in the file"})
            if uh and uh in seen_uan:
                errors.append({"field": "uan", "message": "UAN is repeated in the file"})
            if wo is not None and not errors:
                try:
                    from app.services import work_order_service
                    work_order_service.check_deployment(db, contractor_id, wo, emp.date_of_joining, 1,
                                                        pending_wo[wo.id], pending_unit[wo.unit_id])
                except AppError as exc:
                    errors.append({"field": "work_order_number", "message": exc.message})
            if not errors:
                seen_ident.add(ident)
                if uh:
                    seen_uan.add(uh)
                if wo is not None:
                    pending_wo[wo.id] += 1
                    pending_unit[wo.unit_id] += 1
        out.append({"row_number": r["row_number"], "data": {**data, "work_order_number": wo_num},
                    "work_order_id": wo.id if wo else None, "errors": errors, "valid": not errors})
    return out


def preview(db: Session, ctx: UserContext, filename: str | None, content: bytes,
            mapping_override: dict[str, str] | None = None) -> dict:
    if not ctx.is_contractor:
        raise Forbidden("Bulk upload is available to contractor users.")
    require_active(db, ctx.contractor_id)
    validate_upload(filename, content, get_settings().max_upload_mb, ["xlsx", "xls"])
    headers, rows = read_workbook(content)
    if not rows:
        raise ValidationFailed("The file contains no employee rows.")
    mapping = auto_map(headers)
    if mapping_override:
        for k, col in mapping_override.items():
            if k in mapping:
                if col and col not in headers:
                    raise ValidationFailed(f"Column '{col}' is not present in the file.")
                mapping[k] = col or None
    unmapped = [k for k in REQUIRED if not mapping.get(k)]
    if unmapped:
        labels = {c[0]: c[1] for c in COLUMNS}
        raise ValidationFailed("Map the mandatory columns: " + ", ".join(labels[k] for k in unmapped) + ".",
                               details={"headers": headers, "mapping": mapping, "fields": _fields()})
    results = _validate_rows(db, ctx, rows, mapping)
    import_id = uuid.uuid4().hex
    session = {"import_id": import_id, "user_id": ctx.id, "contractor_id": ctx.contractor_id,
               "filename": filename, "created_at": utcnow().isoformat(), "mapping": mapping, "rows": results,
               "committed": False}
    (_session_dir() / f"{import_id}.json").write_text(json.dumps(session, default=str), encoding="utf-8")
    valid = sum(1 for r in results if r["valid"])
    return {"import_id": import_id, "headers": headers, "mapping": mapping, "fields": _fields(),
            "total": len(results), "valid": valid, "invalid": len(results) - valid, "rows": results}


def _fields() -> list[dict]:
    return [{"key": k, "label": h, "required": r} for k, h, r, _ in COLUMNS]


def _load(ctx: UserContext, import_id: str) -> dict:
    if not re.fullmatch(r"[a-f0-9]{32}", import_id):
        raise NotFound("Import session not found.")
    path = _session_dir() / f"{import_id}.json"
    if not path.is_file():
        raise NotFound("Import session not found or expired. Upload the file again.")
    session = json.loads(path.read_text(encoding="utf-8"))
    if session["user_id"] != ctx.id:
        raise NotFound("Import session not found.")
    return session


def commit(db: Session, ctx: UserContext, import_id: str) -> dict:
    session = _load(ctx, import_id)
    if session.get("committed"):
        raise ValidationFailed("This upload has already been imported.")
    require_active(db, ctx.contractor_id)
    # Re-validate against the current database state before writing.
    raw_rows = [{"row_number": r["row_number"],
                 "raw": {k: v for k, v in r["data"].items()}} for r in session["rows"] if r["valid"]]
    identity = {k: k for k in KEYS}
    results = _validate_rows(db, ctx, raw_rows, identity)
    imported, failed = 0, []
    for r in results:
        if not r["valid"]:
            failed.append(r)
            continue
        data = {k: v for k, v in r["data"].items() if v is not None and k != "work_order_number"}
        emp_in = EmployeeIn(**data, work_order_id=r["work_order_id"])
        sp = db.begin_nested()
        try:
            employee_service.create(db, ctx, emp_in, commit=False)
            db.flush()  # make this row's deployment visible to the next row's manpower checks
            sp.commit()
            imported += 1
        except AppError as exc:
            sp.rollback()
            r["errors"] = [{"field": "row", "message": exc.message}]
            r["valid"] = False
            failed.append(r)
    invalid_before = [r for r in session["rows"] if not r["valid"]]
    session["committed"] = True
    session["result_rows"] = invalid_before + failed
    audit_service.log(db, ctx, "BULK_IMPORT", "employee", None,
                      f"Bulk upload '{session.get('filename')}': {imported} imported, "
                      f"{len(invalid_before) + len(failed)} rejected", contractor_id=ctx.contractor_id)
    if imported:
        notification_service.notify(
            db, notification_service.contractor_users(db, ctx.contractor_id), Event.EMPLOYEE_REGISTERED,
            "Bulk employee upload completed", f"{imported} employee(s) were registered from {session.get('filename')}.",
            severity="success", entity_type="employee", link="/employees", contractor_id=ctx.contractor_id)
    db.commit()
    (_session_dir() / f"{import_id}.json").write_text(json.dumps(session, default=str), encoding="utf-8")
    return {"import_id": import_id, "imported": imported, "failed": len(invalid_before) + len(failed),
            "errors": [{"row_number": r["row_number"], "errors": r["errors"]} for r in invalid_before + failed]}


def error_report(ctx: UserContext, import_id: str) -> bytes:
    session = _load(ctx, import_id)
    rows = session.get("result_rows") if session.get("committed") else [r for r in session["rows"] if not r["valid"]]
    wb = Workbook()
    ws = wb.active
    ws.title = "Errors"
    headers = ["Row", *[h for _, h, _, _ in COLUMNS], "Errors"]
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="C00000")
    for r in rows or []:
        ws.append([r["row_number"], *[r["data"].get(k) for k in KEYS],
                   "; ".join(f"{e['field']}: {e['message']}" for e in r["errors"])])
    ws.column_dimensions[ws.cell(row=1, column=len(headers)).column_letter].width = 80
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()

