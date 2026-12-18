"""Role / permission catalogue. Seeded into roles, permissions and role_permissions."""

from __future__ import annotations

from app.models.enums import RoleCode, UserType

PERMISSIONS: dict[str, str] = {
    # contractor
    "contractor:view": "View contractor registrations",
    "contractor:create": "Create contractor registration",
    "contractor:edit": "Edit contractor registration",
    "contractor:submit": "Submit contractor registration",
    "contractor:approve": "Approve contractor registration",
    "contractor:reject": "Reject contractor registration",
    "contractor:activate": "Activate / deactivate contractors",
    "contractor:view_sensitive": "View unmasked bank details",
    # licence
    "licence:view": "View licences",
    "licence:create": "Add licences / apply for renewal",
    "licence:edit": "Edit licences",
    "licence:submit": "Submit licences and renewals",
    "licence:approve": "Approve licences and renewals",
    "licence:reject": "Reject licences and renewals",
    "licence:download": "Download licence documents",
    "licence:delete": "Delete draft licences",
    # work order
    "work_order:view": "View work orders",
    "work_order:create": "Create / assign work orders",
    "work_order:edit": "Edit, extend, close work orders",
    "work_order:acknowledge": "Acknowledge assigned work orders",
    "work_order:download": "Download work order copies",
    "work_order:delete": "Delete unassigned work orders",
    # employee
    "employee:view": "View employees",
    "employee:create": "Register employees",
    "employee:edit": "Edit / transfer / exit employees",
    "employee:delete": "Delete employees",
    "employee:import": "Bulk upload employees",
    "employee:view_sensitive": "View unmasked statutory identifiers",
    # document
    "document:view": "View documents",
    "document:create": "Upload documents",
    "document:submit": "Resubmit documents",
    "document:approve": "Approve documents",
    "document:reject": "Reject documents",
    "document:download": "Download / preview documents",
    "document:delete": "Delete documents",
    # other
    "dashboard:contractor": "Contractor dashboard",
    "dashboard:admin": "CLMS administration dashboard",
    "report:view": "View and export reports",
    "user:manage": "Manage users",
    "master:manage": "Manage master data",
    "settings:view": "View system settings",
    "settings:manage": "Manage system settings, notification rules, document requirements",
    "audit:view": "View audit logs and login history",
    "ai:use": "Use AI-assisted features",
}

_CONTRACTOR_COMMON = {"contractor:view", "dashboard:contractor", "report:view", "ai:use"}

ROLE_PERMISSIONS: dict[RoleCode, set[str]] = {
    RoleCode.CONTRACTOR_ADMIN: _CONTRACTOR_COMMON
    | {
        "contractor:create", "contractor:edit", "contractor:submit", "contractor:view_sensitive",
        "licence:view", "licence:create", "licence:edit", "licence:submit", "licence:download",
        "licence:delete",
        "work_order:view", "work_order:acknowledge", "work_order:download",
        "employee:view", "employee:create", "employee:edit", "employee:delete", "employee:import",
        "employee:view_sensitive",
        "document:view", "document:create", "document:submit", "document:download",
        "document:delete",
        "user:manage",
    },
    RoleCode.CONTRACTOR_HR: _CONTRACTOR_COMMON
    | {
        "licence:view", "work_order:view", "work_order:download",
        "employee:view", "employee:create", "employee:edit", "employee:import",
        "employee:view_sensitive",
        "document:view", "document:create", "document:submit", "document:download",
    },
    RoleCode.CONTRACTOR_DOC: _CONTRACTOR_COMMON
    | {
        "licence:view", "licence:create", "licence:edit", "licence:submit", "licence:download",
        "work_order:view", "work_order:download", "employee:view",
        "document:view", "document:create", "document:submit", "document:download",
        "document:delete",
    },
    RoleCode.CLMS_ADMIN: {
        "contractor:view", "contractor:edit", "contractor:approve", "contractor:reject",
        "contractor:activate", "contractor:view_sensitive",
        "licence:view", "licence:approve", "licence:reject", "licence:download",
        "work_order:view", "work_order:create", "work_order:edit", "work_order:download",
        "work_order:delete",
        "employee:view", "employee:view_sensitive",
        "document:view", "document:approve", "document:reject", "document:download",
        "dashboard:admin", "report:view", "user:manage", "master:manage",
        "settings:view", "settings:manage", "audit:view", "ai:use",
    },
    RoleCode.CLMS_APPROVER: {
        "contractor:view", "contractor:approve", "contractor:reject",
        "licence:view", "licence:approve", "licence:reject", "licence:download",
        "work_order:view", "work_order:download", "employee:view",
        "document:view", "document:approve", "document:reject", "document:download",
        "dashboard:admin", "report:view", "ai:use",
    },
    RoleCode.COMPLIANCE_OFFICER: {
        "contractor:view", "licence:view", "licence:approve", "licence:reject",
        "licence:download", "work_order:view", "work_order:download", "employee:view",
        "document:view", "document:approve", "document:reject", "document:download",
        "dashboard:admin", "report:view", "audit:view", "settings:view", "ai:use",
    },
    RoleCode.CLMS_VIEWER: {
        "contractor:view", "licence:view", "work_order:view", "employee:view",
        "document:view", "document:download", "dashboard:admin", "report:view",
    },
}

ROLE_META: dict[RoleCode, tuple[str, UserType]] = {
    RoleCode.CONTRACTOR_ADMIN: ("Contractor Administrator", UserType.CONTRACTOR),
    RoleCode.CONTRACTOR_HR: ("Contractor HR Executive", UserType.CONTRACTOR),
    RoleCode.CONTRACTOR_DOC: ("Contractor Document Coordinator", UserType.CONTRACTOR),
    RoleCode.CLMS_ADMIN: ("CLMS Administrator", UserType.CLMS),
    RoleCode.CLMS_APPROVER: ("CLMS Approver", UserType.CLMS),
    RoleCode.COMPLIANCE_OFFICER: ("Compliance Officer", UserType.CLMS),
    RoleCode.CLMS_VIEWER: ("CLMS Viewer", UserType.CLMS),
}
