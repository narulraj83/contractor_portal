from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi import status as http
from fastapi.responses import Response
from pydantic import BaseModel

from app.core.deps import UserContext, require
from app.core.exceptions import ValidationFailed
from app.models import Employee
from app.schemas.common import Message, Page, RemarksIn
from app.schemas.employee import (
    DeploymentOut,
    EmployeeIn,
    EmployeeOut,
    EmployeeUpdate,
    ExitIn,
    ImportCommitIn,
    TransferIn,
)
from app.services import employee_import_service as imp
from app.services import employee_service as svc
from app.utils.pagination import PageParams, page_params, page_response, paginate

router = APIRouter(prefix="/employees", tags=["Employees"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class HistoryOut(BaseModel):
    deployments: list[DeploymentOut]
    events: list[dict]


@router.get("", response_model=Page[EmployeeOut])
def list_employees(
    status: str | None = None, contractor_id: int | None = None, client_id: int | None = None,
    legal_entity_id: int | None = None, unit_id: int | None = None, work_order_id: int | None = None,
    department: str | None = None, designation: str | None = None,
    params: PageParams = Depends(page_params), ctx: UserContext = Depends(require("employee:view")),
):
    stmt = svc.list_stmt(ctx, status=status, contractor_id=contractor_id, client_id=client_id,
                         legal_entity_id=legal_entity_id, unit_id=unit_id, work_order_id=work_order_id,
                         department=department, designation=designation, search=params.search)
    rows, total = paginate(ctx.db, stmt, params, {
        "employee_code": Employee.employee_code, "name": Employee.name, "date_of_joining": Employee.date_of_joining,
        "status": Employee.status, "created_at": Employee.created_at,
    }, Employee.id.desc())
    return page_response([svc.to_out(ctx.db, ctx, e) for e in rows], total, params)


@router.post("", response_model=EmployeeOut, status_code=http.HTTP_201_CREATED)
def create(data: EmployeeIn, ctx: UserContext = Depends(require("employee:create"))):
    e, warnings = svc.create(ctx.db, ctx, data)
    return svc.to_out(ctx.db, ctx, e, warnings)


@router.get("/import/template")
def import_template(ctx: UserContext = Depends(require("employee:import"))):
    return Response(imp.build_template(ctx.db, ctx), media_type=XLSX,
                    headers={"Content-Disposition": 'attachment; filename="employee_upload_template.xlsx"'})


@router.post("/import/preview")
async def import_preview(file: UploadFile = File(...), mapping: str | None = Form(None),
                         ctx: UserContext = Depends(require("employee:import"))):
    override = None
    if mapping:
        try:
            override = json.loads(mapping)
            assert isinstance(override, dict)
        except Exception as exc:
            raise ValidationFailed("Column mapping must be a JSON object.") from exc
    content = await file.read()
    return imp.preview(ctx.db, ctx, file.filename, content, override)


@router.post("/import")
def import_commit(data: ImportCommitIn, ctx: UserContext = Depends(require("employee:import"))):
    return imp.commit(ctx.db, ctx, data.import_id)


@router.get("/import/{import_id}/errors")
def import_errors(import_id: str, ctx: UserContext = Depends(require("employee:import"))):
    return Response(imp.error_report(ctx, import_id), media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="employee_upload_errors_{import_id[:8]}.xlsx"'})


@router.get("/{employee_id}", response_model=EmployeeOut)
def get_employee(employee_id: int, ctx: UserContext = Depends(require("employee:view"))):
    return svc.to_out(ctx.db, ctx, svc.get_employee(ctx.db, ctx, employee_id))


@router.put("/{employee_id}", response_model=EmployeeOut)
def update(employee_id: int, data: EmployeeUpdate, ctx: UserContext = Depends(require("employee:edit"))):
    return svc.to_out(ctx.db, ctx, svc.update(ctx.db, ctx, employee_id, data))


@router.delete("/{employee_id}", response_model=Message)
def delete(employee_id: int, ctx: UserContext = Depends(require("employee:delete"))):
    svc.delete(ctx.db, ctx, employee_id)
    return Message(message="Employee deleted.")


@router.post("/{employee_id}/transfer", response_model=EmployeeOut)
def transfer(employee_id: int, data: TransferIn, ctx: UserContext = Depends(require("employee:edit"))):
    e, warnings = svc.transfer(ctx.db, ctx, employee_id, data.work_order_id, data.from_date, data.remarks)
    return svc.to_out(ctx.db, ctx, e, warnings)


@router.post("/{employee_id}/exit", response_model=EmployeeOut)
def exit_employee(employee_id: int, data: ExitIn, ctx: UserContext = Depends(require("employee:edit"))):
    return svc.to_out(ctx.db, ctx, svc.exit_employee(ctx.db, ctx, employee_id, data.exit_date, data.reason))


@router.post("/{employee_id}/activate", response_model=EmployeeOut)
def activate(employee_id: int, data: RemarksIn, ctx: UserContext = Depends(require("employee:edit"))):
    return svc.to_out(ctx.db, ctx, svc.set_active(ctx.db, ctx, employee_id, True, data.remarks))


@router.post("/{employee_id}/deactivate", response_model=EmployeeOut)
def deactivate(employee_id: int, data: RemarksIn, ctx: UserContext = Depends(require("employee:edit"))):
    return svc.to_out(ctx.db, ctx, svc.set_active(ctx.db, ctx, employee_id, False, data.remarks))


@router.get("/{employee_id}/history", response_model=HistoryOut)
def history(employee_id: int, ctx: UserContext = Depends(require("employee:view"))):
    return svc.history(ctx.db, ctx, employee_id)
