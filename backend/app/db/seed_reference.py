"""Idempotent reference data: roles, permissions, document categories, lookups.
Safe to run repeatedly — it adds what is missing and refreshes role→permission grants."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import PERMISSIONS, ROLE_META, ROLE_PERMISSIONS
from app.models import DocumentCategory, LookupValue, Permission, Role
from app.models.enums import DocumentEntity as DE
from app.models.enums import LookupCategory as LC

IMG = ["jpg", "jpeg", "png"]
DOCS = ["pdf", "jpg", "jpeg", "png"]
ALL = ["pdf", "jpg", "jpeg", "png", "xls", "xlsx"]

# code, name, entity, group, mandatory, requires_expiry, requires_number, exts
DOCUMENT_CATEGORIES = [
    ("COMPANY_REG", "Company Registration Certificate", DE.CONTRACTOR, "Contractor Documents", True, False, True, DOCS),
    ("PAN", "PAN Document", DE.CONTRACTOR, "Contractor Documents", True, False, True, DOCS),
    ("GST", "GST Certificate", DE.CONTRACTOR, "Contractor Documents", True, False, True, DOCS),
    ("BANK_PROOF", "Bank Proof (Cancelled Cheque / Statement)", DE.CONTRACTOR, "Contractor Documents", True, False, False, DOCS),
    ("CONTRACTOR_OTHER", "Other Statutory Document", DE.CONTRACTOR, "Contractor Documents", False, False, False, ALL),
    ("CONTRACTOR_LICENCE", "Contractor Licence", DE.LICENCE, "Licence Documents", True, True, True, DOCS),
    ("LICENCE_RENEWAL_APP", "Licence Renewal Application", DE.LICENCE_RENEWAL, "Licence Documents", False, False, False, DOCS),
    ("RENEWED_LICENCE", "Renewed Licence", DE.LICENCE_RENEWAL, "Licence Documents", True, True, True, DOCS),
    ("WORK_ORDER_COPY", "Work Order Copy", DE.WORK_ORDER, "Work Order Documents", False, False, True, DOCS),
    ("WORK_ORDER_EXTENSION", "Work Order Extension", DE.WORK_ORDER, "Work Order Documents", False, False, True, DOCS),
    ("WORK_ORDER_SUPPORTING", "Work Order Supporting Document", DE.WORK_ORDER, "Work Order Documents", False, False, False, ALL),
    ("EMP_PHOTO", "Photograph", DE.EMPLOYEE, "Employee Documents", True, False, False, IMG),
    ("EMP_ID_PROOF", "Identity Proof", DE.EMPLOYEE, "Employee Documents", True, False, True, DOCS),
    ("EMP_ADDRESS_PROOF", "Address Proof", DE.EMPLOYEE, "Employee Documents", True, False, False, DOCS),
    ("EMP_QUALIFICATION", "Qualification Certificate", DE.EMPLOYEE, "Employee Documents", False, False, False, DOCS),
    ("EMP_MEDICAL", "Medical Fitness Certificate", DE.EMPLOYEE, "Employee Documents", False, True, False, DOCS),
    ("EMP_OTHER", "Other Employee Document", DE.EMPLOYEE, "Employee Documents", False, False, False, ALL),
    ("PF_DOC", "PF Challan / ECR", DE.STATUTORY, "Statutory Compliance", False, False, True, ALL),
    ("ESI_DOC", "ESI Challan / Return", DE.STATUTORY, "Statutory Compliance", False, False, True, ALL),
    ("INSURANCE", "Insurance Policy (WC / EC)", DE.STATUTORY, "Statutory Compliance", False, True, True, DOCS),
    ("STAT_RETURN", "Statutory Return", DE.STATUTORY, "Statutory Compliance", False, False, False, ALL),
    ("STAT_OTHER", "Other Statutory Supporting Document", DE.STATUTORY, "Statutory Compliance", False, False, False, ALL),
]

STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands",
    "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh",
    "Lakshadweep", "Puducherry",
]

LOOKUPS: dict[str, list[tuple[str, str, dict | None]]] = {
    LC.COMPANY_TYPE: [(c, lbl, None) for c, lbl in [
        ("PROPRIETORSHIP", "Proprietorship"), ("PARTNERSHIP", "Partnership"), ("LLP", "Limited Liability Partnership"),
        ("PVT_LTD", "Private Limited Company"), ("PUBLIC_LTD", "Public Limited Company"), ("OTHER", "Other")]],
    LC.CONTRACTOR_CATEGORY: [(c, lbl, None) for c, lbl in [
        ("MANPOWER", "Manpower Supply"), ("JOB_WORK", "Job Work"), ("SERVICE", "Service Contract"),
        ("CIVIL", "Civil / Construction Works")]],
    LC.SERVICE_TYPE: [(c, lbl, None) for c, lbl in [
        ("HOUSEKEEPING", "Housekeeping"), ("SECURITY", "Security"), ("PRODUCTION", "Production Support"),
        ("MAINTENANCE", "Maintenance"), ("CANTEEN", "Canteen"), ("LOADING", "Loading & Unloading")]],
    LC.LICENCE_TYPE: [
        ("CLRA", "CLRA Contractor Licence (Form VI)", {"mandatory": True}),
        ("BOCW", "BOCW Registration", {"mandatory": False}),
        ("ISMW", "Inter-State Migrant Workmen Licence", {"mandatory": False}),
        ("SHOPS", "Shops & Establishment Registration", {"mandatory": False}),
        ("FACTORY", "Factory Licence", {"mandatory": False}),
    ],
    LC.DEPARTMENT: [(c, c.title(), None) for c in ["PRODUCTION", "MAINTENANCE", "STORES", "QUALITY", "ADMIN", "LOGISTICS"]],
    LC.DESIGNATION: [(c, lbl, None) for c, lbl in [
        ("HELPER", "Helper"), ("OPERATOR", "Operator"), ("TECHNICIAN", "Technician"), ("SUPERVISOR", "Supervisor"),
        ("SECURITY_GUARD", "Security Guard"), ("HOUSEKEEPER", "Housekeeper"), ("ELECTRICIAN", "Electrician")]],
    LC.EMPLOYEE_CATEGORY: [(c, lbl, None) for c, lbl in [
        ("UNSKILLED", "Unskilled"), ("SEMI_SKILLED", "Semi-skilled"), ("SKILLED", "Skilled"),
        ("HIGHLY_SKILLED", "Highly skilled")]],
    LC.SHIFT: [(c, lbl, None) for c, lbl in [
        ("GEN", "General (09:00-17:30)"), ("A", "Shift A (06:00-14:00)"), ("B", "Shift B (14:00-22:00)"),
        ("C", "Shift C (22:00-06:00)")]],
    LC.WORK_ORDER_TYPE: [(c, lbl, None) for c, lbl in [
        ("MANPOWER", "Manpower Supply"), ("JOB_WORK", "Job Work"), ("AMC", "Annual Maintenance Contract"),
        ("PROJECT", "Project")]],
    LC.STATE: [(s.upper().replace(" ", "_"), s, None) for s in STATES],
}


def seed_reference(db: Session) -> None:
    perms = {p.code: p for p in db.scalars(select(Permission))}
    for code, desc in PERMISSIONS.items():
        if code not in perms:
            module, action = code.split(":", 1)
            perms[code] = Permission(code=code, module=module, action=action, description=desc)
            db.add(perms[code])
    db.flush()

    roles = {r.code: r for r in db.scalars(select(Role))}
    for code, (name, user_type) in ROLE_META.items():
        role = roles.get(code)
        if role is None:
            role = Role(code=code, name=name, user_type=user_type)
            db.add(role)
        role.name = name
        role.permissions = [perms[p] for p in sorted(ROLE_PERMISSIONS[code])]
    db.flush()

    cats = {c.code for c in db.scalars(select(DocumentCategory.code))}
    for i, (code, name, entity, group, mand, exp, num, exts) in enumerate(DOCUMENT_CATEGORIES):
        if code not in cats:
            db.add(DocumentCategory(
                code=code, name=name, entity_type=entity, group_name=group, is_mandatory=mand,
                requires_expiry=exp, requires_number=num, allowed_extensions=exts, sort_order=i,
            ))

    existing = {(c, k) for c, k in db.execute(select(LookupValue.category, LookupValue.code))}
    for category, values in LOOKUPS.items():
        for i, (code, label, attrs) in enumerate(values):
            if (category, code) not in existing:
                db.add(LookupValue(category=category, code=code, label=label, sort_order=i, attributes=attrs))
    db.commit()
