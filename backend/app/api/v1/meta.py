from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.models.enums import (
    ApprovalStatus,
    ContractorStatus,
    DocumentEntity,
    DocumentStatus,
    EmployeeStatus,
    WorkOrderStatus,
)
from app.schemas.employee import ID_PROOF_TYPES
from app.utils.files import ALLOWED

router = APIRouter(prefix="/meta", tags=["Meta"])


@router.get("/config")
def public_config():
    """Non-sensitive configuration the UI needs before sign-in."""
    s = get_settings()
    return {
        "app_name": s.app_name,
        "timezone": s.app_timezone,
        "max_upload_mb": s.max_upload_mb,
        "allowed_extensions": sorted(ALLOWED),
        "self_registration": s.allow_self_registration,
        "ai_provider": s.ai_provider,
        "enums": {
            "contractor_status": [e.value for e in ContractorStatus],
            "approval_status": [e.value for e in ApprovalStatus],
            "work_order_status": [e.value for e in WorkOrderStatus],
            "employee_status": [e.value for e in EmployeeStatus],
            "document_status": [e.value for e in DocumentStatus],
            "document_entity": [e.value for e in DocumentEntity],
            "id_proof_types": ID_PROOF_TYPES,
        },
    }
