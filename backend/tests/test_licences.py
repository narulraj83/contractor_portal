from datetime import date, timedelta

from app.models import Notification
from app.services import expiry_service
from app.services.settings_service import update_setting
from tests.helpers import active_contractor, approved_licence, licence_payload, upload


def test_licence_validation(client, org, admin_h):
    h, _ = active_contractor(client, org, admin_h)
    t = date.today()
    r = client.post("/api/v1/licences", headers=h, json=licence_payload(org, expiry_date=str(t - timedelta(days=400))))
    assert r.status_code == 422  # expiry before issue
    r = client.post("/api/v1/licences", headers=h, json=licence_payload(org, unit_id=org["u3"].id))
    assert r.status_code == 422  # unit not mapped / client mismatch
    r = client.post("/api/v1/licences", headers=h, json=licence_payload(org, licence_type="NOPE"))
    assert r.status_code == 422


def test_licence_submit_requires_document_and_approval_flow(client, db, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    lid = client.post("/api/v1/licences", headers=h, json=licence_payload(org)).json()["id"]
    r = client.post(f"/api/v1/licences/{lid}/submit", headers=h)
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "doc:CONTRACTOR_LICENCE"
    upload(client, h, "LICENCE", "CONTRACTOR_LICENCE", lid, document_number="X1",
           expiry_date=licence_payload(org)["expiry_date"])
    assert client.post(f"/api/v1/licences/{lid}/submit", headers=h).json()["approval_status"] == "SUBMITTED"
    assert client.put(f"/api/v1/licences/{lid}", headers=h, json=licence_payload(org)).status_code == 422
    r = client.post(f"/api/v1/licences/{lid}/reject", headers=admin_h, json={"remarks": "Copy illegible"})
    assert r.json()["approval_status"] == "REJECTED"
    assert client.put(f"/api/v1/licences/{lid}", headers=h, json=licence_payload(org)).status_code == 200
    client.post(f"/api/v1/licences/{lid}/submit", headers=h)
    r = client.post(f"/api/v1/licences/{lid}/approve", headers=admin_h, json={})
    body = r.json()
    assert body["approval_status"] == "APPROVED" and body["validity"] == "VALID" and body["is_mandatory_type"]
    assert db.query(Notification).filter_by(event="licence.approved").count() == 1


def test_renewal_workflow_keeps_history(client, org, admin_h):
    h, _ = active_contractor(client, org, admin_h)
    lid = approved_licence(client, org, h, admin_h)
    pre = client.get(f"/api/v1/licences/{lid}/renewal-prefill", headers=h).json()
    s = pre["suggested"]
    old_expiry = pre["licence"]["expiry_date"]
    assert s["new_licence_number"] == "CLRA/TG/2025/001"
    s.update(new_licence_number="CLRA/TG/2026/001", new_approved_manpower=10)
    bad = {**s, "new_expiry_date": old_expiry}
    assert client.post(f"/api/v1/licences/{lid}/renew", headers=h, json=bad).status_code == 422
    r = client.post(f"/api/v1/licences/{lid}/renew", headers=h, json=s)
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    assert client.post(f"/api/v1/licences/{lid}/renew", headers=h, json=s).status_code == 409  # one open renewal
    assert client.post(f"/api/v1/licences/renewals/{rid}/submit", headers=h).status_code == 422  # doc missing
    upload(client, h, "LICENCE_RENEWAL", "RENEWED_LICENCE", rid, document_number="CLRA/TG/2026/001",
           expiry_date=s["new_expiry_date"])
    assert client.post(f"/api/v1/licences/renewals/{rid}/submit", headers=h).json()["status"] == "SUBMITTED"
    r = client.post(f"/api/v1/licences/{lid}/reject-renewal", headers=admin_h, json={})
    assert r.status_code == 422  # remarks required
    r = client.post(f"/api/v1/licences/{lid}/approve-renewal", headers=admin_h, json={"remarks": "Renewed"})
    assert r.status_code == 200 and r.json()["status"] == "APPROVED"
    lic = client.get(f"/api/v1/licences/{lid}", headers=h).json()
    assert lic["licence_number"] == "CLRA/TG/2026/001"
    assert lic["expiry_date"] == s["new_expiry_date"] and lic["approved_manpower"] == 10
    assert lic["renewal_count"] == 1 and lic["validity"] == "VALID"
    hist = client.get(f"/api/v1/licences/{lid}/history", headers=h).json()
    assert hist["renewals"][0]["previous_expiry_date"] == old_expiry
    assert hist["renewals"][0]["previous_licence_number"] == "CLRA/TG/2025/001"


def test_expiry_alerts_buckets_and_dedup(client, db, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    approved_licence(client, org, h, admin_h, expiry_date=str(date.today() + timedelta(days=58)))
    approved_licence(client, org, h, admin_h, licence_number="OLD-1",
                     issue_date=str(date.today() - timedelta(days=400)),
                     expiry_date=str(date.today() - timedelta(days=2)))
    first = expiry_service.run_all(db)
    assert first["licence_alerts"] > 0
    keys = {n.dedup_key for n in db.query(Notification).filter(Notification.dedup_key.is_not(None))}
    assert any(k.endswith(":60") for k in keys) and any(k.endswith(":expired") for k in keys)
    assert expiry_service.run_all(db)["licence_alerts"] == 0  # no duplicates on re-run
    # configurable intervals: with only [30] the 58-day licence is outside any window
    update_setting(db, "alerts.licence_expiry_days", [30], 1)
    db.commit()
    assert expiry_service.bucket_for(58, [30]) is None
    assert expiry_service.bucket_for(0, [90, 60, 30, 15, 7, 0]) == 0
    assert expiry_service.bucket_for(8, [90, 60, 30, 15, 7, 0]) == 15


def test_expired_licence_flagged(client, org, admin_h):
    h, _ = active_contractor(client, org, admin_h)
    lid = approved_licence(client, org, h, admin_h, issue_date=str(date.today() - timedelta(days=400)),
                           expiry_date=str(date.today() - timedelta(days=1)))
    assert client.get(f"/api/v1/licences/{lid}", headers=h).json()["validity"] == "EXPIRED"
    lst = client.get("/api/v1/licences?validity=EXPIRED", headers=admin_h).json()
    assert lst["total"] == 1
