from datetime import date, timedelta

from app.models import Notification
from app.services.settings_service import update_setting
from tests.conftest import login, make_user
from app.models.enums import RoleCode
from tests.helpers import (
    active_contractor,
    active_work_order,
    approved_licence,
    employee_payload,
    upload,
    work_order_payload,
    xlsx_bytes,
)


def _setup(client, org, admin_h, manpower=2, licence_manpower=3):
    h, cid = active_contractor(client, org, admin_h)
    approved_licence(client, org, h, admin_h, approved_manpower=licence_manpower)
    wid = active_work_order(client, org, h, admin_h, cid, approved_manpower=manpower)
    return h, cid, wid


def test_work_order_lifecycle(client, db, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    r = client.post("/api/v1/work-orders", headers=admin_h, json=work_order_payload(org))
    wid = r.json()["id"]
    assert r.json()["status"] == "CREATED"
    assert client.get(f"/api/v1/work-orders/{wid}", headers=h).status_code == 404  # not yet assigned
    assert client.post("/api/v1/work-orders", headers=admin_h, json=work_order_payload(org)).status_code == 409
    r = client.post(f"/api/v1/work-orders/{wid}/assign", headers=admin_h, json={"contractor_id": cid})
    assert r.json()["status"] == "ASSIGNED"
    assert db.query(Notification).filter_by(event="work_order.assigned").count() == 1
    assert client.post(f"/api/v1/work-orders/{wid}/acknowledge", headers=admin_h, json={}).status_code == 403
    r = client.post(f"/api/v1/work-orders/{wid}/acknowledge", headers=h, json={"remarks": "ok"})
    assert r.json()["status"] == "ACTIVE" and r.json()["acknowledged_at"]
    end = r.json()["end_date"]
    r = client.post(f"/api/v1/work-orders/{wid}/extend", headers=admin_h,
                    json={"new_end_date": end, "reason": "x"})
    assert r.status_code == 422
    new_end = str(date.fromisoformat(end) + timedelta(days=90))
    r = client.post(f"/api/v1/work-orders/{wid}/extend", headers=admin_h,
                    json={"new_end_date": new_end, "new_approved_manpower": 5, "reason": "Scope increase"})
    body = r.json()
    assert body["end_date"] == new_end and body["approved_manpower"] == 5 and len(body["extensions"]) == 1
    assert body["original_end_date"] == end
    assert client.post(f"/api/v1/work-orders/{wid}/close", headers=admin_h, json={}).json()["status"] == "CLOSED"


def test_future_work_order_acknowledged_not_active(client, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    t = date.today()
    r = client.post("/api/v1/work-orders", headers=admin_h, json=work_order_payload(
        org, cid, start_date=str(t + timedelta(days=10)), end_date=str(t + timedelta(days=100))))
    wid = r.json()["id"]
    assert client.post(f"/api/v1/work-orders/{wid}/acknowledge", headers=h, json={}).json()["status"] == "ACKNOWLEDGED"


def test_assign_requires_active_mapped_contractor(client, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    r = client.post("/api/v1/work-orders", headers=admin_h,
                    json=work_order_payload(org, cid, unit_id=org["u2"].id))
    assert r.status_code == 422  # contractor not mapped to u2


def test_employee_registration_and_manpower_limit(client, db, org, admin_h):
    h, cid, wid = _setup(client, org, admin_h, manpower=2)
    r = client.post("/api/v1/employees", headers=h, json=employee_payload(1, wid))
    assert r.status_code == 201, r.text
    e1 = r.json()
    assert e1["work_order_number"] == "WO-2026-001" and e1["unit_name"] == "Unit 1"
    assert e1["documents_complete"] is False and e1["warnings"]
    assert client.post("/api/v1/employees", headers=h, json=employee_payload(2, wid)).status_code == 201
    r = client.post("/api/v1/employees", headers=h, json=employee_payload(3, wid))
    assert r.status_code == 422 and r.json()["error"]["code"] == "manpower_exceeded"
    # can still register without deployment
    assert client.post("/api/v1/employees", headers=h, json=employee_payload(3)).status_code == 201
    wo = client.get(f"/api/v1/work-orders/{wid}", headers=h).json()
    assert wo["deployed_count"] == 2 and wo["available_positions"] == 0


def test_duplicate_and_eligibility_checks(client, org, admin_h):
    h, cid, wid = _setup(client, org, admin_h)
    assert client.post("/api/v1/employees", headers=h, json=employee_payload(1)).status_code == 201
    r = client.post("/api/v1/employees", headers=h, json=employee_payload(1))
    assert r.status_code == 409
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert {"employee_code", "uan", "name"} <= fields
    r = client.post("/api/v1/employees", headers=h, json=employee_payload(5, date_of_birth=str(date.today() - timedelta(days=365 * 15))))
    assert r.status_code == 422  # under age
    r = client.post("/api/v1/employees", headers=h, json=employee_payload(6, date_of_joining=str(date.today() + timedelta(days=90))))
    assert r.status_code == 422  # joining too far ahead
    r = client.post("/api/v1/employees", headers=h, json=employee_payload(7, uan="123"))
    assert r.status_code == 422


def test_expired_licence_blocks_deployment(client, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    approved_licence(client, org, h, admin_h, issue_date=str(date.today() - timedelta(days=400)),
                     expiry_date=str(date.today() - timedelta(days=1)))
    wid = active_work_order(client, org, h, admin_h, cid)
    r = client.post("/api/v1/employees", headers=h, json=employee_payload(1, wid))
    assert r.status_code == 422 and r.json()["error"]["code"] == "licence_invalid"


def test_licence_manpower_limit(client, org, admin_h):
    h, cid, wid = _setup(client, org, admin_h, manpower=5, licence_manpower=1)
    assert client.post("/api/v1/employees", headers=h, json=employee_payload(1, wid)).status_code == 201
    r = client.post("/api/v1/employees", headers=h, json=employee_payload(2, wid))
    assert r.json()["error"]["code"] == "licence_manpower_exceeded"


def test_expired_work_order_blocks_deployment(client, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    approved_licence(client, org, h, admin_h)
    t = date.today()
    wid = active_work_order(client, org, h, admin_h, cid, start_date=str(t - timedelta(days=60)),
                            end_date=str(t))
    from app.models import WorkOrder
    from tests.conftest import _TMP  # noqa: F401
    import app.db.session as s
    db = s.SessionLocal()
    wo = db.get(WorkOrder, wid)
    wo.end_date = t - timedelta(days=1)
    db.commit()
    db.close()
    r = client.post("/api/v1/employees", headers=h, json=employee_payload(1, wid, date_of_joining=str(t - timedelta(days=5))))
    assert r.status_code == 422 and r.json()["error"]["code"] == "work_order_invalid"


def test_transfer_exit_and_history(client, db, org, admin_h):
    h, cid, wid = _setup(client, org, admin_h, manpower=2)
    wid2 = active_work_order(client, org, h, admin_h, cid, work_order_number="WO-2026-002", approved_manpower=1)
    eid = client.post("/api/v1/employees", headers=h, json=employee_payload(1, wid)).json()["id"]
    r = client.post(f"/api/v1/employees/{eid}/transfer", headers=h,
                    json={"work_order_id": wid2, "from_date": str(date.today())})
    assert r.status_code == 200 and r.json()["work_order_number"] == "WO-2026-002", r.text
    hist = client.get(f"/api/v1/employees/{eid}/history", headers=h).json()
    assert len(hist["deployments"]) == 2 and hist["deployments"][1]["end_reason"] == "TRANSFER"
    r = client.post(f"/api/v1/employees/{eid}/exit", headers=h, json={"exit_date": str(date.today()), "reason": "Resigned"})
    assert r.json()["status"] == "EXITED" and r.json()["current_work_order_id"] is None
    assert client.get(f"/api/v1/work-orders/{wid2}", headers=h).json()["deployed_count"] == 0
    # exited employee's identity can be re-registered under a new code
    assert client.post("/api/v1/employees", headers=h, json=employee_payload(1, employee_code="E001R")).status_code == 201


def test_employee_isolation_and_masking(client, db, org, admin_h):
    h, cid, wid = _setup(client, org, admin_h)
    eid = client.post("/api/v1/employees", headers=h, json=employee_payload(1, wid)).json()["id"]
    assert client.get(f"/api/v1/employees/{eid}", headers=h).json()["uan"] == "100000000001"
    h2, _ = active_contractor(client, org, admin_h, username="other_admin", pan="ZZZZZ9999Z",
                              gstin="36ZZZZZ9999Z1Z5", registration_number="U1")
    assert client.get(f"/api/v1/employees/{eid}", headers=h2).status_code == 404
    make_user(db, "viewer", RoleCode.CLMS_VIEWER, all_units=True)
    body = client.get(f"/api/v1/employees/{eid}", headers=login(client, "viewer")).json()
    assert body["uan"] == "********0001" and body["esi_number"].startswith("*")


def test_documents_gate_when_configured(client, db, org, admin_h):
    h, cid, wid = _setup(client, org, admin_h)
    update_setting(db, "employee.block_deployment_without_documents", True, 1)
    db.commit()
    eid = client.post("/api/v1/employees", headers=h, json=employee_payload(1)).json()["id"]
    r = client.post(f"/api/v1/employees/{eid}/transfer", headers=h,
                    json={"work_order_id": wid, "from_date": str(date.today())})
    assert r.json()["error"]["code"] == "documents_missing"
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 50
    assert upload(client, h, "EMPLOYEE", "EMP_PHOTO", eid, content=png, filename="p.png").status_code == 201
    assert upload(client, h, "EMPLOYEE", "EMP_ID_PROOF", eid, document_number="1234").status_code == 201
    assert upload(client, h, "EMPLOYEE", "EMP_ADDRESS_PROOF", eid).status_code == 201
    r = client.post(f"/api/v1/employees/{eid}/transfer", headers=h,
                    json={"work_order_id": wid, "from_date": str(date.today())})
    assert r.status_code == 200 and r.json()["documents_complete"] is True


def test_bulk_import_preview_commit_and_error_report(client, org, admin_h):
    h, cid, wid = _setup(client, org, admin_h, manpower=2)
    t = date.today().isoformat()
    header = ["Emp Code", "Employee Name", "DOB", "Gender", "Father / Spouse Name", "Mobile", "Date of Joining",
              "Work Order Number", "UAN"]
    rows = [header,
            ["B001", "Anil Rao", "1991-01-01", "Male", "R Rao", "9000000001", t, "WO-2026-001", "200000000001"],
            ["B002", "Sunita Devi", "12/03/1993", "F", "K Devi", "9000000002", t, "WO-2026-001", "200000000002"],
            ["B003", "Third Person", "1992-02-02", "Male", "X", "9000000003", t, "WO-2026-001", ""],  # manpower
            ["B004", "Dup Uan", "1990-01-01", "Male", "Y", "9000000004", t, "", "200000000002"],   # dup UAN
            ["B005", "Bad Date", "31-31-1990", "Male", "Z", "9000000005", t, "WO-404", ""]]          # bad
    files = {"file": ("emp.xlsx", xlsx_bytes(rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    r = client.post("/api/v1/employees/import/preview", headers=h, files=files)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["mapping"]["employee_code"] == "Emp Code" and p["mapping"]["date_of_birth"] == "DOB"
    assert (p["total"], p["valid"], p["invalid"]) == (5, 2, 3)
    errs = {row["row_number"]: row["errors"] for row in p["rows"]}
    assert any("manpower" in e["message"].lower() for e in errs[4]), errs
    assert any(e["field"] == "uan" for e in errs[5])
    assert {e["field"] for e in errs[6]} >= {"work_order_number", "date_of_birth"}
    r = client.post("/api/v1/employees/import", headers=h, json={"import_id": p["import_id"]})
    assert r.json()["imported"] == 2 and r.json()["failed"] == 3
    assert client.post("/api/v1/employees/import", headers=h, json={"import_id": p["import_id"]}).status_code == 422
    rep = client.get(f"/api/v1/employees/import/{p['import_id']}/errors", headers=h)
    assert rep.status_code == 200 and rep.content[:2] == b"PK"
    assert client.get("/api/v1/employees?status=ACTIVE", headers=h).json()["total"] == 2
    # another contractor user cannot use this import session
    h2, _ = active_contractor(client, org, admin_h, username="other_admin", pan="ZZZZZ9999Z",
                              gstin="36ZZZZZ9999Z1Z5", registration_number="U1")
    assert client.get(f"/api/v1/employees/import/{p['import_id']}/errors", headers=h2).status_code == 404


def test_import_template_and_mapping_override(client, org, admin_h):
    h, cid, wid = _setup(client, org, admin_h)
    r = client.get("/api/v1/employees/import/template", headers=h)
    assert r.status_code == 200 and r.content[:2] == b"PK"
    rows = [["Code", "Full Name", "Birth", "Sex", "Joined"], ["C1", "Ravi Teja", "1990-01-01", "Male", str(date.today())]]
    files = {"file": ("e.xlsx", xlsx_bytes(rows), "application/octet-stream")}
    r = client.post("/api/v1/employees/import/preview", headers=h, files=files)
    assert r.status_code == 422 and "Date of Birth" in r.json()["error"]["message"]
    files = {"file": ("e.xlsx", xlsx_bytes(rows), "application/octet-stream")}
    r = client.post("/api/v1/employees/import/preview", headers=h, files=files,
                    data={"mapping": '{"date_of_birth": "Birth", "date_of_joining": "Joined"}'})
    assert r.status_code == 200 and r.json()["valid"] == 1, r.text
