"""Import every model so Base.metadata is complete (Alembic autogenerate, create_all)."""

from app.db.base import Base
from app.models.auth import (
    LoginHistory,
    Permission,
    RefreshToken,
    Role,
    RolePermission,
    User,
    UserRole,
    UserScope,
)
from app.models.contractor import (
    Contractor,
    ContractorApproval,
    ContractorClientMapping,
    ContractorContact,
)
from app.models.document import ContractorDocument, DocumentApproval, DocumentCategory
from app.models.employee import Employee, EmployeeDocument, EmployeeWorkOrderMapping
from app.models.licence import ContractorLicence, LicenceRenewal
from app.models.masters import Client, LegalEntity, LookupValue, Unit
from app.models.system import AuditLog, Notification, SystemSetting
from app.models.work_order import WorkOrder, WorkOrderAssignment, WorkOrderExtension

__all__ = [
    "AuditLog",
    "Base",
    "Client",
    "Contractor",
    "ContractorApproval",
    "ContractorClientMapping",
    "ContractorContact",
    "ContractorDocument",
    "ContractorLicence",
    "DocumentApproval",
    "DocumentCategory",
    "Employee",
    "EmployeeDocument",
    "EmployeeWorkOrderMapping",
    "LegalEntity",
    "LicenceRenewal",
    "LoginHistory",
    "LookupValue",
    "Notification",
    "Permission",
    "RefreshToken",
    "Role",
    "RolePermission",
    "SystemSetting",
    "Unit",
    "User",
    "UserRole",
    "UserScope",
    "WorkOrder",
    "WorkOrderAssignment",
    "WorkOrderExtension",
]
