from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.deps import UserContext, require
from app.services import ai

router = APIRouter(prefix="/ai", tags=["AI Assist"])


class DocumentRef(BaseModel):
    document_id: int


class VerifyIn(DocumentRef):
    expected: dict[str, str | None] = Field(default_factory=dict)


@router.get("/status")
def ai_status(ctx: UserContext = Depends(require("ai:use"))):
    return ai.status()


@router.post("/extract/licence")
def extract_licence(data: DocumentRef, ctx: UserContext = Depends(require("ai:use"))):
    return ai.extract(ctx.db, ctx, data.document_id, "licence")


@router.post("/extract/employee")
def extract_employee(data: DocumentRef, ctx: UserContext = Depends(require("ai:use"))):
    return ai.extract(ctx.db, ctx, data.document_id, "employee")


@router.post("/verify-document")
def verify_document(data: VerifyIn, ctx: UserContext = Depends(require("ai:use", "document:view"))):
    return ai.verify_document(ctx.db, ctx, data.document_id, data.expected)


@router.get("/compliance-summary")
def compliance_summary(contractor_id: int | None = None, ctx: UserContext = Depends(require("ai:use"))):
    return ai.compliance_summary(ctx.db, ctx, contractor_id)
