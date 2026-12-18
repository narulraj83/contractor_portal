from fastapi import APIRouter

from app.api.v1 import (
    admin,
    ai,
    auth,
    contractors,
    dashboard,
    documents,
    employees,
    licences,
    masters,
    meta,
    notifications,
    reports,
    users,
    work_orders,
)

api_router = APIRouter()
for module in (meta, auth, users, masters, contractors, documents, licences, work_orders, employees,
               dashboard, notifications, reports, admin, ai):
    api_router.include_router(module.router)
