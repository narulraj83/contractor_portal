from app.models import AuditLog, Contractor, ContractorApproval, Notification
from app.models.enums import RoleCode
from tests.conftest import login, make_user
from tests.helpers import (
    active_contractor,
    register_contractor,
    registration_payload,
    upload_registration_docs,
)


def test_draft_save_and_completeness(client, org):
    h, cid = register_contractor(client)
    r = client.put(f"/api/v1/contractors/{cid}", headers=h, json={"name": "Acme Facility Services", "pan": "abcde1234f"})
    assert r.status_code == 200, r.text
    assert r.json()["pan"] == "ABCDE1234F"
    comp = client.get(f"/api/v1/contractors/{cid}/completeness", headers=h).json()
    assert comp["complete"] is False
    missing = {i["key"] for i in comp["items"] if not i["ok"]}
    assert {"gstin", "mappings", "doc:PAN"} <= missing
    r = client.post(f"/api/v1/contractors/{cid}/submit", headers=h)
    assert r.status_code == 422
    assert any(d["field"] == "gstin" for d in r.json()["error"]["details"])


def test_invalid_formats_rejected(client, org):
    h, cid = register_contractor(client)
    r = client.put(f"/api/v1/contractors/{cid}", headers=h, json=registration_payload(org, pan="BAD", ifsc_code="X"))
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert {"pan", "ifsc_code"} <= fields


def test_full_registration_workflow(client, db, org, admin_h):
    h, cid = register_contractor(client)
    assert client.put(f"/api/v1/contractors/{cid}", headers=h, json=registration_payload(org)).status_code == 200
    upload_registration_docs(client, h, cid)
    r = client.post(f"/api/v1/contractors/{cid}/submit", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "SUBMITTED"
    # contractor can no longer edit
    assert client.put(f"/api/v1/contractors/{cid}", headers=h, json=registration_payload(org)).status_code == 422
    # admin sees it and the bank account unmasked; reviewer notified
    lst = client.get("/api/v1/contractors?status=SUBMITTED", headers=admin_h).json()
    assert lst["total"] == 1
    assert db.query(Notification).filter_by(event="contractor.submitted").count() >= 2
    assert client.post(f"/api/v1/contractors/{cid}/start-review", headers=admin_h).json()["status"] == "UNDER_REVIEW"
    r = client.post(f"/api/v1/contractors/{cid}/reject", headers=admin_h, json={"remarks": "GST certificate unclear"})
    assert r.status_code == 200 and r.json()["last_remarks"] == "GST certificate unclear"
    # contractor sees remarks, edits and resubmits
    me = client.get("/api/v1/contractors/me", headers=h).json()
    assert me["status"] == "REJECTED" and me["editable"] is True
    assert me["account_number"] == "123456789012"  # contractor admin may view own bank details
    assert client.put(f"/api/v1/contractors/{cid}", headers=h,
                      json=registration_payload(org, account_number=None)).status_code == 200
    assert client.post(f"/api/v1/contractors/{cid}/submit", headers=h).json()["status"] == "SUBMITTED"
    r = client.post(f"/api/v1/contractors/{cid}/approve", headers=admin_h, json={"remarks": "Verified"})
    assert r.json()["status"] == "APPROVED"
    assert client.post(f"/api/v1/contractors/{cid}/activate", headers=admin_h, json={}).json()["status"] == "ACTIVE"
    # registration docs were approved along with the registration
    docs = client.get(f"/api/v1/documents?entity_type=CONTRACTOR&entity_id={cid}", headers=h).json()
    assert {d["status"] for d in docs["items"]} == {"APPROVED"}
    hist = client.get(f"/api/v1/contractors/{cid}/history", headers=h).json()
    assert [x["action"] for x in hist][::-1] == ["SUBMITTED", "REVIEW_STARTED", "REJECTED", "RESUBMITTED",
                                                 "APPROVED", "ACTIVATED"]
    assert db.query(ContractorApproval).count() == 6
    assert db.query(AuditLog).filter_by(entity_type="contractor", entity_id=cid).count() >= 6
    # deactivate requires remarks
    assert client.post(f"/api/v1/contractors/{cid}/deactivate", headers=admin_h, json={}).status_code == 422
    r = client.post(f"/api/v1/contractors/{cid}/deactivate", headers=admin_h, json={"remarks": "Contract ended"})
    assert r.json()["status"] == "INACTIVE"


def test_invalid_transitions(client, org, admin_h):
    h, cid = register_contractor(client)
    assert client.post(f"/api/v1/contractors/{cid}/approve", headers=admin_h, json={}).status_code in (404, 422)
    r = client.post(f"/api/v1/contractors/{cid}/activate", headers=admin_h, json={})
    assert r.status_code in (404, 422)


def test_contractor_cannot_approve_itself(client, org, admin_h):
    h, cid = register_contractor(client)
    client.put(f"/api/v1/contractors/{cid}", headers=h, json=registration_payload(org))
    upload_registration_docs(client, h, cid)
    client.post(f"/api/v1/contractors/{cid}/submit", headers=h)
    assert client.post(f"/api/v1/contractors/{cid}/approve", headers=h, json={}).status_code == 403


def test_duplicate_contractor_prevented(client, db, org, admin_h):
    active_contractor(client, org, admin_h)
    h2, cid2 = register_contractor(client, "other_admin", "Other Co")
    r = client.put(f"/api/v1/contractors/{cid2}", headers=h2,
                   json=registration_payload(org, name="Other Co", gstin="36ABCDE1234F2Z5"))
    assert r.status_code == 200  # drafts are not blocked
    upload_registration_docs(client, h2, cid2)
    r = client.post(f"/api/v1/contractors/{cid2}/submit", headers=h2)
    assert r.status_code == 409
    assert {d["field"] for d in r.json()["error"]["details"]} == {"pan", "registration_number"}


def test_contractor_data_isolation(client, db, org, admin_h):
    h1, c1 = active_contractor(client, org, admin_h)
    h2, c2 = register_contractor(client, "other_admin", "Other Co")
    assert client.get(f"/api/v1/contractors/{c1}", headers=h2).status_code == 404
    assert client.put(f"/api/v1/contractors/{c1}", headers=h2, json=registration_payload(org)).status_code == 404
    lst = client.get("/api/v1/contractors", headers=h2).json()
    assert [x["id"] for x in lst["items"]] == [c2]
    docs = client.get(f"/api/v1/documents?entity_type=CONTRACTOR&entity_id={c1}", headers=h2).json()
    assert docs["total"] == 0


def test_clms_unit_scope_isolation(client, db, org, admin_h):
    _, cid = active_contractor(client, org, admin_h)  # mapped to unit u1 (client A)
    make_user(db, "b_viewer", RoleCode.CLMS_VIEWER, scopes=[{"client_id": org["cb"].id}])
    make_user(db, "a_viewer", RoleCode.CLMS_VIEWER, scopes=[{"client_id": org["ca"].id}])
    hb, ha = login(client, "b_viewer"), login(client, "a_viewer")
    assert client.get(f"/api/v1/contractors/{cid}", headers=hb).status_code == 404
    assert client.get("/api/v1/contractors", headers=hb).json()["total"] == 0
    r = client.get(f"/api/v1/contractors/{cid}", headers=ha)
    assert r.status_code == 200
    assert r.json()["account_number"] == "********9012"  # viewer lacks view_sensitive


def test_reference_number_and_encryption_at_rest(client, db, org, admin_h):
    _, cid = active_contractor(client, org, admin_h)
    c = db.get(Contractor, cid)
    assert c.reference_no.startswith("CSP-") and c.reference_no.endswith(f"{cid:05d}")
    raw = db.execute(__import__("sqlalchemy").text("select account_number from contractors where id=:i"),
                     {"i": cid}).scalar()
    assert raw.startswith("enc:") and "123456789012" not in raw


def test_state_must_come_from_state_master(client, org, admin_h):
    h, cid = register_contractor(client)
    r = client.put(f"/api/v1/contractors/{cid}", headers=h, json=registration_payload(org, state="Atlantis"))
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "state"
    r = client.put(f"/api/v1/contractors/{cid}", headers=h, json=registration_payload(org, state="tamil nadu"))
    assert r.status_code == 200 and r.json()["state"] == "Tamil Nadu"  # canonical master label
    # units use the same list
    base = {"legal_entity_id": org["la"].id, "code": "U9", "name": "Unit 9", "is_active": True}
    r = client.post("/api/v1/masters/units", headers=admin_h, json={**base, "state": "Atlantis"})
    assert r.status_code == 422
    r = client.post("/api/v1/masters/units", headers=admin_h, json={**base, "state": "Karnataka"})
    assert r.status_code == 201 and r.json()["state"] == "Karnataka"
    # a state deactivated later still lets the unit be re-saved unchanged
    lk = next(x for x in client.get("/api/v1/masters/lookups?category=STATE", headers=admin_h).json() if x["label"] == "Karnataka")
    assert client.put(f"/api/v1/masters/lookups/{lk['id']}", headers=admin_h, json={**lk, "is_active": False}).status_code == 200
    r = client.put(f"/api/v1/masters/units/{r.json()['id']}", headers=admin_h, json={**base, "state": "Karnataka"})
    assert r.status_code == 200
