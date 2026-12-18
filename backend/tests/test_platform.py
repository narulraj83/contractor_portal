"""Dashboards, notifications, reports, administration and AI-ready services."""

from datetime import date, timedelta

from app.models import AuditLog
from app.models.enums import RoleCode
from tests.conftest import login, make_user
from tests.helpers import (
    active_contractor,
    active_work_order,
    approved_licence,
    employee_payload,
    upload,
)


def _world(client, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    approved_licence(client, org, h, admin_h, approved_manpower=10,
                     expiry_date=str(date.today() + timedelta(days=20)))
    wid = active_work_order(client, org, h, admin_h, cid, approved_manpower=5)
    for n in (1, 2):
        assert client.post("/api/v1/employees", headers=h, json=employee_payload(n, wid)).status_code == 201
    return h, cid, wid


def test_contractor_dashboard_is_dynamic(client, org, admin_h):
    h, cid, wid = _world(client, org, admin_h)
    d = client.get("/api/v1/dashboard/contractor", headers=h).json()
    c = d["cards"]
    assert c["total_work_orders"] == 1 and c["active_work_orders"] == 1
    assert c["active_employees"] == 2 and c["expiring_licences"] == 1 and c["expired_licences"] == 0
    assert c["approved_documents"] >= 5
    assert d["employee_strength"][0] == {"work_order_number": "WO-2026-001", "unit_name": "Unit 1",
                                         "approved": 5, "deployed": 2}
    assert any(i["type"] == "LICENCE" for i in d["expiry_calendar"])
    assert any("renewal" in t["title"] for t in d["pending_tasks"])
    assert d["recent_activities"]
    # a new employee changes the figures
    client.post("/api/v1/employees", headers=h, json=employee_payload(3, wid))
    assert client.get("/api/v1/dashboard/contractor", headers=h).json()["cards"]["active_employees"] == 3
    assert client.get("/api/v1/dashboard/admin", headers=h).status_code == 403


def test_admin_dashboard_filters_and_scope(client, db, org, admin_h):
    _world(client, org, admin_h)
    d = client.get("/api/v1/dashboard/admin", headers=admin_h).json()
    assert d["cards"]["active_contractors"] == 1 and d["cards"]["active_employees"] == 2
    assert d["employees_by_unit"] == [{"name": "Unit 1", "count": 2}]
    d = client.get(f"/api/v1/dashboard/admin?unit_id={org['u2'].id}", headers=admin_h).json()
    assert d["cards"]["active_employees"] == 0
    make_user(db, "b_viewer", RoleCode.CLMS_VIEWER, scopes=[{"client_id": org["cb"].id}])
    d = client.get("/api/v1/dashboard/admin", headers=login(client, "b_viewer")).json()
    assert d["cards"]["total_contractors"] == 0 and d["cards"]["active_employees"] == 0


def test_notifications_read_unread(client, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    lst = client.get("/api/v1/notifications", headers=h).json()
    assert lst["total"] >= 2  # submitted + approved
    n = client.get("/api/v1/notifications/unread-count", headers=h).json()["count"]
    nid = lst["items"][0]["id"]
    assert client.put(f"/api/v1/notifications/{nid}/read", headers=h).json()["is_read"] is True
    assert client.get("/api/v1/notifications/unread-count", headers=h).json()["count"] == n - 1
    assert client.put(f"/api/v1/notifications/{nid}/read", headers=admin_h).status_code == 404  # not theirs
    client.put("/api/v1/notifications/read-all", headers=h)
    assert client.get("/api/v1/notifications?unread=true", headers=h).json()["total"] == 0


def test_all_reports_json_and_exports(client, org, admin_h):
    h, cid, wid = _world(client, org, admin_h)
    cat = client.get("/api/v1/reports", headers=admin_h).json()
    assert len(cat) == 14
    for rep in cat:
        r = client.get(f"/api/v1/reports/{rep['key']}?page_size=5", headers=admin_h)
        assert r.status_code == 200, (rep["key"], r.text)
        assert set(r.json()) >= {"columns", "items", "total"}
    r = client.get("/api/v1/reports/licence-register", headers=admin_h).json()
    assert r["total"] == 1 and r["items"][0]["validity"] == "EXPIRING"
    x = client.get("/api/v1/reports/employee-register?format=xlsx", headers=admin_h)
    assert x.status_code == 200 and x.content[:2] == b"PK"
    p = client.get("/api/v1/reports/work-order-register?format=pdf", headers=admin_h)
    assert p.status_code == 200 and p.content.startswith(b"%PDF")
    # alias, search, sort, pagination
    r = client.get("/api/v1/reports/employees?search=Worker B&sort=name&order=asc", headers=admin_h).json()
    assert r["total"] == 1 and r["items"][0]["employee_code"] == "E002"
    r = client.get("/api/v1/reports/employee-register?page=2&page_size=1&sort=employee_code&order=asc", headers=admin_h).json()
    assert r["items"][0]["employee_code"] == "E002"
    # lookup codes are reported as labels, and searchable by label
    r = client.get("/api/v1/reports/contractor-master?search=Private Limited", headers=admin_h).json()
    assert r["total"] == 1 and r["items"][0]["company_type"] == "Private Limited Company"


def test_reports_respect_isolation(client, db, org, admin_h):
    _world(client, org, admin_h)
    h2, _ = active_contractor(client, org, admin_h, username="other_admin", pan="ZZZZZ9999Z",
                              gstin="36ZZZZZ9999Z1Z5", registration_number="U1")
    r = client.get("/api/v1/reports/employee-register", headers=h2).json()
    assert r["total"] == 0
    r = client.get("/api/v1/reports/contractor-master", headers=h2).json()
    assert r["total"] == 1
    make_user(db, "viewer", RoleCode.CLMS_VIEWER, all_units=True)
    r = client.get("/api/v1/reports/employee-register", headers=login(client, "viewer")).json()
    assert r["items"][0]["uan"].startswith("****")


def test_admin_settings_categories_audit(client, db, org, admin_h):
    s = client.get("/api/v1/admin/settings", headers=admin_h).json()
    assert any(x["key"] == "alerts.licence_expiry_days" for x in s["settings"])
    r = client.put("/api/v1/admin/settings/alerts.licence_expiry_days", headers=admin_h, json={"value": [45, 10, 0]})
    assert r.json()["value"] == [45, 10, 0]
    assert client.put("/api/v1/admin/settings/alerts.licence_expiry_days", headers=admin_h,
                      json={"value": "bad"}).status_code == 422
    assert client.put("/api/v1/admin/settings/nope", headers=admin_h, json={"value": 1}).status_code == 404
    r = client.post("/api/v1/admin/document-categories", headers=admin_h, json={
        "code": "POLICE_VERIFICATION", "name": "Police Verification", "entity_type": "EMPLOYEE",
        "group_name": "Employee Documents", "is_mandatory": True, "allowed_extensions": ["pdf"]})
    assert r.status_code == 201
    logs = client.get("/api/v1/admin/audit-logs?entity_type=system_setting", headers=admin_h).json()
    assert logs["total"] == 1
    assert client.get("/api/v1/admin/login-history", headers=admin_h).json()["total"] >= 1
    assert client.post("/api/v1/admin/jobs/run-expiry-check", headers=admin_h).status_code == 200
    make_user(db, "approver", RoleCode.CLMS_APPROVER, all_units=True)
    ha = login(client, "approver")
    assert client.put("/api/v1/admin/settings/alerts.licence_expiry_days", headers=ha, json={"value": [1]}).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", headers=ha).status_code == 403


def test_ai_features(client, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    assert client.get("/api/v1/ai/status", headers=h).json()["provider"] == "rules"
    from tests.helpers import licence_payload
    lid = client.post("/api/v1/licences", headers=h, json=licence_payload(org)).json()["id"]
    text_pdf = _text_pdf("Form VI Licence No: CLRA/HYD/2026/0042\nDate of issue: 01/04/2026\n"
                         "Valid up to: 31/03/2027\nMaximum number of workmen: 150\nIssued by: Asst Labour Commissioner")
    did = upload(client, h, "LICENCE", "CONTRACTOR_LICENCE", lid, content=text_pdf, document_number="CLRA/HYD/2026/0042",
                 expiry_date="2027-03-31").json()["id"]
    res = client.post("/api/v1/ai/extract/licence", headers=h, json={"document_id": did}).json()
    got = {f["field"]: f["value"] for f in res["fields"]}
    assert got["licence_number"] == "CLRA/HYD/2026/0042"
    assert got["issue_date"] == "2026-04-01" and got["expiry_date"] == "2027-03-31"
    assert got["approved_manpower"] == 150 and res["requires_confirmation"] is True
    v = client.post("/api/v1/ai/verify-document", headers=h,
                    json={"document_id": did, "expected": {"document_number": "OTHER-1"}}).json()
    assert any(i["code"] == "number_mismatch" for i in v["issues"])
    s = client.get("/api/v1/ai/compliance-summary", headers=h).json()
    assert s["contractor_id"] == cid and "compliance_score" in s
    h2, _ = active_contractor(client, org, admin_h, username="other_admin", pan="ZZZZZ9999Z",
                              gstin="36ZZZZZ9999Z1Z5", registration_number="U1")
    assert client.post("/api/v1/ai/extract/licence", headers=h2, json={"document_id": did}).status_code == 404


def test_audit_trail_records_actions(client, db, org, admin_h):
    _world(client, org, admin_h)
    actions = {a.action for a in db.query(AuditLog).all()}
    assert {"REGISTERED", "SUBMITTED", "APPROVED", "ACTIVATED", "UPLOADED", "CREATED", "ASSIGNED",
            "ACKNOWLEDGED"} <= actions


def _text_pdf(text: str) -> bytes:
    import io

    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 800
    for line in text.split("\n"):
        c.drawString(50, y, line)
        y -= 20
    c.save()
    return buf.getvalue()
