"""Shared test builders for the contractor workflow."""

from __future__ import annotations

import io

from openpyxl import Workbook

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def pdf(tag: str = "") -> bytes:
    return PDF + tag.encode()


def xlsx_bytes(rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def registration_payload(org: dict, **over) -> dict:
    data = {
        "name": "Acme Facility Services", "company_type": "PVT_LTD", "registration_number": "U74999TG2019PTC123456",
        "pan": "ABCDE1234F", "gstin": "36ABCDE1234F1Z5", "registered_address": "1-2-3 Ameerpet, Hyderabad",
        "communication_address": "1-2-3 Ameerpet, Hyderabad", "state": "Telangana", "district": "Hyderabad",
        "pin_code": "500016", "bank_name": "State Bank of India", "bank_branch": "Ameerpet",
        "account_holder": "Acme Facility Services", "account_number": "123456789012", "ifsc_code": "SBIN0001234",
        "contact": {"contact_person": "Ravi Kumar", "designation": "Director", "mobile": "9876543210",
                    "email": "ravi@acmefs.co.in"},
        "mappings": [{"client_id": org["ca"].id, "legal_entity_id": org["la"].id, "unit_id": org["u1"].id,
                      "contractor_category": "MANPOWER", "service_type": "HOUSEKEEPING"}],
    }
    data.update(over)
    return data


def upload(client, h, entity_type, category_code, entity_id=None, content=None, filename="doc.pdf", **meta):
    form = {"entity_type": entity_type, "category_code": category_code}
    if entity_id is not None:
        form["entity_id"] = str(entity_id)
    form.update({k: str(v) for k, v in meta.items() if v is not None})
    return client.post("/api/v1/documents/upload", headers=h, data=form,
                       files={"file": (filename, content or pdf(category_code + str(entity_id)), "application/pdf")})


def upload_registration_docs(client, h, contractor_id):
    meta = {"COMPANY_REG": {"document_number": "U74999TG2019PTC123456"}, "PAN": {"document_number": "ABCDE1234F"},
            "GST": {"document_number": "36ABCDE1234F1Z5"}, "BANK_PROOF": {}}
    for code, m in meta.items():
        r = upload(client, h, "CONTRACTOR", code, contractor_id, **m)
        assert r.status_code == 201, r.text


def register_contractor(client, username="acme_admin", company="Acme Facility Services"):
    from tests.conftest import login
    r = client.post("/api/v1/auth/register", json={
        "company_name": company, "full_name": "Ravi Kumar", "username": username,
        "email": f"{username}@acmefs.co.in", "mobile": "9876543210", "password": "Secur3Passw0rd"})
    assert r.status_code == 201, r.text
    h = login(client, username, "Secur3Passw0rd")
    return h, r.json()["data"]["contractor_id"]


def active_contractor(client, org, admin_h, username="acme_admin", **over):
    """Register, complete, submit, approve and activate a contractor. Returns (headers, contractor_id)."""
    h, cid = register_contractor(client, username)
    r = client.put(f"/api/v1/contractors/{cid}", headers=h, json=registration_payload(org, **over))
    assert r.status_code == 200, r.text
    upload_registration_docs(client, h, cid)
    r = client.post(f"/api/v1/contractors/{cid}/submit", headers=h)
    assert r.status_code == 200, r.text
    r = client.post(f"/api/v1/contractors/{cid}/approve", headers=admin_h, json={"remarks": "ok", "activate": True})
    assert r.status_code == 200 and r.json()["status"] == "ACTIVE", r.text
    return h, cid


def licence_payload(org, **over):
    from datetime import date, timedelta
    t = date.today()
    data = {"client_id": org["ca"].id, "legal_entity_id": org["la"].id, "unit_id": org["u1"].id,
            "licence_number": "CLRA/TG/2025/001", "licence_type": "CLRA", "issuing_authority": "Asst. Labour Commissioner",
            "issue_date": str(t - timedelta(days=300)), "expiry_date": str(t + timedelta(days=65)),
            "approved_manpower": 3, "work_location": "Plant 1"}
    data.update(over)
    return data


def approved_licence(client, org, h, admin_h, **over):
    r = client.post("/api/v1/licences", headers=h, json=licence_payload(org, **over))
    assert r.status_code == 201, r.text
    lid = r.json()["id"]
    r = upload(client, h, "LICENCE", "CONTRACTOR_LICENCE", lid, document_number="CLRA/TG/2025/001",
               expiry_date=over.get("expiry_date") or licence_payload(org)["expiry_date"])
    assert r.status_code == 201, r.text
    assert client.post(f"/api/v1/licences/{lid}/submit", headers=h).status_code == 200
    r = client.post(f"/api/v1/licences/{lid}/approve", headers=admin_h, json={"remarks": "ok"})
    assert r.status_code == 200 and r.json()["approval_status"] == "APPROVED", r.text
    return lid


def work_order_payload(org, contractor_id=None, **over):
    from datetime import date, timedelta
    t = date.today()
    data = {"work_order_number": "WO-2026-001", "client_id": org["ca"].id, "legal_entity_id": org["la"].id,
            "unit_id": org["u1"].id, "contractor_id": contractor_id, "department": "PRODUCTION",
            "work_description": "Housekeeping services for Plant 1", "work_order_type": "MANPOWER",
            "start_date": str(t - timedelta(days=30)), "end_date": str(t + timedelta(days=200)),
            "contract_value": "1250000.00", "approved_manpower": 2}
    data.update(over)
    return data


def active_work_order(client, org, h, admin_h, cid, **over):
    r = client.post("/api/v1/work-orders", headers=admin_h, json=work_order_payload(org, cid, **over))
    assert r.status_code == 201, r.text
    wid = r.json()["id"]
    r = client.post(f"/api/v1/work-orders/{wid}/acknowledge", headers=h, json={"remarks": "Accepted"})
    assert r.status_code == 200 and r.json()["status"] == "ACTIVE", r.text
    return wid


def employee_payload(n=1, work_order_id=None, **over):
    data = {"employee_code": f"E{n:03d}", "name": f"Worker {chr(64 + n)} Kumar", "date_of_birth": "1990-05-1" + str(n % 10),
            "gender": "Male", "father_spouse_name": "Father Name", "mobile": f"98480{n:05d}",
            "date_of_joining": str(__import__("datetime").date.today()), "department": "PRODUCTION",
            "designation": "HELPER", "category": "UNSKILLED", "shift": "GEN", "uan": f"1000000000{n:02d}",
            "esi_number": f"31000000{n:02d}", "work_order_id": work_order_id}
    data.update(over)
    return data
