from __future__ import annotations

from datetime import date
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import UserContext, get_current_context, require
from app.core.exceptions import ValidationFailed
from app.models import ContractorDocument, DocumentCategory
from app.schemas.common import Message, Page, RemarksIn, RequiredRemarksIn
from app.schemas.document import DocumentApprovalOut, DocumentCategoryOut, DocumentOut, RequirementStatus
from app.services import audit_service
from app.services import document_service as svc
from app.services.storage import get_storage
from app.utils.pagination import PageParams, page_params, page_response, paginate

router = APIRouter(prefix="/documents", tags=["Documents"])

_INLINE = {"application/pdf", "image/jpeg", "image/png"}


async def _read(file: UploadFile) -> bytes:
    limit = get_settings().max_upload_mb * 1024 * 1024
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise ValidationFailed(f"File exceeds the maximum size of {get_settings().max_upload_mb} MB.",
                               details=[{"field": "file", "message": "File too large"}])
    return content


@router.get("/categories", response_model=list[DocumentCategoryOut])
def categories(entity_type: str | None = None, ctx: UserContext = Depends(get_current_context)):
    stmt = select(DocumentCategory).where(DocumentCategory.is_active.is_(True)).order_by(DocumentCategory.sort_order)
    if entity_type:
        stmt = stmt.where(DocumentCategory.entity_type.in_(entity_type.split(",")))
    return list(ctx.db.scalars(stmt))


@router.get("", response_model=Page[DocumentOut])
def list_documents(
    entity_type: str | None = None, entity_id: int | None = None, category_id: int | None = None,
    group_name: str | None = None, status: str | None = None, contractor_id: int | None = None,
    unit_id: int | None = None, current_only: bool = True, expiring_within: int | None = None,
    params: PageParams = Depends(page_params), ctx: UserContext = Depends(require("document:view")),
):
    stmt = svc.list_stmt(ctx, entity_type=entity_type, entity_id=entity_id, category_id=category_id,
                         status=status, contractor_id=contractor_id, unit_id=unit_id, current_only=current_only,
                         expiring_within=expiring_within, search=params.search, group_name=group_name)
    rows, total = paginate(ctx.db, stmt, params, {
        "created_at": ContractorDocument.created_at, "expiry_date": ContractorDocument.expiry_date,
        "status": ContractorDocument.status, "original_filename": ContractorDocument.original_filename,
    }, ContractorDocument.id.desc())
    return page_response([svc.to_out(d, ctx.db) for d in rows], total, params)


@router.get("/requirements", response_model=list[RequirementStatus])
def requirements(entity_type: str, entity_id: int | None = None, ctx: UserContext = Depends(require("document:view"))):
    return svc.requirements(ctx.db, ctx, entity_type, entity_id)


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload(
    file: UploadFile = File(...),
    entity_type: str = Form(...),
    entity_id: int | None = Form(None),
    category_id: int | None = Form(None),
    category_code: str | None = Form(None),
    title: str | None = Form(None, max_length=200),
    document_number: str | None = Form(None, max_length=80),
    issue_date: date | None = Form(None),
    expiry_date: date | None = Form(None),
    ctx: UserContext = Depends(get_current_context),
):
    content = await _read(file)
    return svc.upload(ctx.db, ctx, content=content, filename=file.filename, category_id=category_id,
                      category_code=category_code, entity_type=entity_type, entity_id=entity_id, title=title,
                      document_number=document_number, issue_date=issue_date, expiry_date=expiry_date)


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: int, ctx: UserContext = Depends(require("document:view"))):
    return svc.to_out(svc.get_document(ctx.db, ctx, doc_id), ctx.db)


@router.get("/{doc_id}/download")
def download(doc_id: int, inline: bool = False, ctx: UserContext = Depends(get_current_context)):
    if not (ctx.has("document:download") or ctx.has("licence:download") or ctx.has("work_order:download")):
        ctx.require("document:download")
    doc = svc.get_document(ctx.db, ctx, doc_id)
    path = get_storage().path(doc.storage_key)
    audit_service.log(ctx.db, ctx, "DOWNLOADED" if not inline else "PREVIEWED", "document", doc.id,
                      doc.original_filename, contractor_id=doc.contractor_id)
    ctx.db.commit()
    disposition = "inline" if inline and doc.content_type in _INLINE else "attachment"
    return FileResponse(
        path, media_type=doc.content_type,
        headers={"Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(doc.original_filename)}",
                 "Cache-Control": "private, no-store"},
    )


@router.post("/{doc_id}/resubmit", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def resubmit(
    doc_id: int,
    file: UploadFile = File(...),
    title: str | None = Form(None, max_length=200),
    document_number: str | None = Form(None, max_length=80),
    issue_date: date | None = Form(None),
    expiry_date: date | None = Form(None),
    ctx: UserContext = Depends(get_current_context),
):
    content = await _read(file)
    return svc.resubmit(ctx.db, ctx, doc_id, content=content, filename=file.filename, title=title,
                        document_number=document_number, issue_date=issue_date, expiry_date=expiry_date)


@router.post("/{doc_id}/approve", response_model=DocumentOut)
def approve(doc_id: int, data: RemarksIn, ctx: UserContext = Depends(require("document:approve"))):
    return svc.to_out(svc.review(ctx.db, ctx, doc_id, True, data.remarks), ctx.db)


@router.post("/{doc_id}/reject", response_model=DocumentOut)
def reject(doc_id: int, data: RequiredRemarksIn, ctx: UserContext = Depends(require("document:reject"))):
    return svc.to_out(svc.review(ctx.db, ctx, doc_id, False, data.remarks), ctx.db)


@router.delete("/{doc_id}", response_model=Message)
def delete(doc_id: int, ctx: UserContext = Depends(require("document:delete"))):
    svc.delete(ctx.db, ctx, doc_id)
    return Message(message="Document deleted.")


@router.get("/{doc_id}/versions", response_model=list[DocumentOut])
def versions(doc_id: int, ctx: UserContext = Depends(require("document:view"))):
    return [svc.to_out(d, ctx.db) for d in svc.versions(ctx.db, ctx, doc_id)]


@router.get("/{doc_id}/history", response_model=list[DocumentApprovalOut])
def history(doc_id: int, ctx: UserContext = Depends(require("document:view"))):
    return svc.history(ctx.db, ctx, doc_id)
