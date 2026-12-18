from pathlib import Path

from app.core.config import get_settings
from app.models import ContractorDocument
from app.models.enums import RoleCode
from app.services.storage import LocalStorage
from tests.conftest import login, make_user
from tests.helpers import PNG, active_contractor, active_work_order, pdf, register_contractor, upload


def test_upload_validation_rules(client, org):
    h, cid = register_contractor(client)
    # wrong extension
    r = upload(client, h, "CONTRACTOR", "PAN", cid, content=b"MZ\x90\x00", filename="evil.exe", document_number="A")
    assert r.status_code == 422
    # content does not match extension
    r = upload(client, h, "CONTRACTOR", "PAN", cid, content=PNG, filename="fake.pdf", document_number="A")
    assert r.status_code == 422 and "does not match" in r.json()["error"]["message"]
    # category restrictions (photo: images only)
    r = upload(client, h, "CONTRACTOR", "EMP_PHOTO", cid, content=PNG, filename="p.png")
    assert r.status_code == 422  # category is for employees
    # required number
    r = upload(client, h, "CONTRACTOR", "PAN", cid)
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "document_number"
    # expiry before issue
    r = upload(client, h, "STATUTORY", "INSURANCE", cid, document_number="P1", issue_date="2026-01-10",
               expiry_date="2025-01-10")
    assert r.status_code == 422
    # too large
    big = pdf() + b"0" * (get_settings().max_upload_mb * 1024 * 1024)
    r = upload(client, h, "CONTRACTOR", "PAN", cid, content=big, document_number="A")
    assert r.status_code == 422
    # path traversal in filename is neutralised
    r = upload(client, h, "CONTRACTOR", "PAN", cid, filename="../../etc/passwd.pdf", document_number="ABCDE1234F")
    assert r.status_code == 201
    assert r.json()["original_filename"] == "passwd.pdf"


def test_files_stored_outside_web_root_with_random_names(client, db, org):
    h, cid = register_contractor(client)
    r = upload(client, h, "CONTRACTOR", "PAN", cid, document_number="ABCDE1234F")
    doc = db.get(ContractorDocument, r.json()["id"])
    assert "pan" not in doc.storage_key.lower() and doc.storage_key.endswith(".pdf")
    path = Path(get_settings().upload_dir) / doc.storage_key
    assert path.is_file() and path.read_bytes().startswith(b"%PDF")
    storage = LocalStorage(get_settings().upload_dir)
    import pytest
    from app.core.exceptions import NotFound
    with pytest.raises(NotFound):
        storage.path("../../secrets.txt")


def test_download_authorization_and_preview(client, db, org, admin_h):
    h1, c1 = active_contractor(client, org, admin_h)
    did = client.get(f"/api/v1/documents?entity_type=CONTRACTOR&entity_id={c1}", headers=h1).json()["items"][0]["id"]
    r = client.get(f"/api/v1/documents/{did}/download?inline=true", headers=h1)
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert r.headers["content-disposition"].startswith("inline")
    assert client.get(f"/api/v1/documents/{did}/download", headers=h1).headers["content-disposition"].startswith("attachment")
    h2, _ = register_contractor(client, "other_admin", "Other Co")
    assert client.get(f"/api/v1/documents/{did}/download", headers=h2).status_code == 404
    assert client.get(f"/api/v1/documents/{did}", headers=h2).status_code == 404
    assert client.get(f"/api/v1/documents/{did}/download").status_code == 401
    make_user(db, "b_viewer", RoleCode.CLMS_VIEWER, scopes=[{"client_id": org["cb"].id}])
    assert client.get(f"/api/v1/documents/{did}/download", headers=login(client, "b_viewer")).status_code == 404


def test_review_resubmit_and_versions(client, db, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    r = upload(client, h, "STATUTORY", "PF_DOC", cid, document_number="PF-NOV-2026")
    did = r.json()["id"]
    assert r.json()["status"] == "SUBMITTED"
    # contractor cannot review
    assert client.post(f"/api/v1/documents/{did}/approve", headers=h, json={}).status_code == 403
    assert client.post(f"/api/v1/documents/{did}/reject", headers=admin_h, json={"remarks": "x"}).status_code == 422
    r = client.post(f"/api/v1/documents/{did}/reject", headers=admin_h, json={"remarks": "Wrong month challan"})
    assert r.json()["status"] == "REJECTED"
    files = {"file": ("pf.pdf", pdf("v2"), "application/pdf")}
    r = client.post(f"/api/v1/documents/{did}/resubmit", headers=h, files=files, data={"document_number": "PF-DEC-2026"})
    assert r.status_code == 201, r.text
    v2 = r.json()
    assert v2["version"] == 2 and v2["previous_version_id"] == did and v2["status"] == "SUBMITTED"
    # old version can no longer be resubmitted
    r = client.post(f"/api/v1/documents/{did}/resubmit", headers=h, files={"file": ("a.pdf", pdf("v3"), "application/pdf")})
    assert r.status_code == 422
    assert client.post(f"/api/v1/documents/{v2['id']}/approve", headers=admin_h, json={}).json()["status"] == "APPROVED"
    versions = client.get(f"/api/v1/documents/{v2['id']}/versions", headers=h).json()
    assert [v["version"] for v in versions] == [2, 1]
    hist = client.get(f"/api/v1/documents/{v2['id']}/history", headers=h).json()
    assert [x["action"] for x in hist] == ["APPROVED", "RESUBMITTED", "REJECTED", "SUBMITTED"]
    # current listing shows only v2
    lst = client.get("/api/v1/documents?entity_type=STATUTORY", headers=h).json()
    assert [d["id"] for d in lst["items"]] == [v2["id"]]


def test_delete_only_pending_and_duplicate_flag(client, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    r1 = upload(client, h, "STATUTORY", "STAT_OTHER", cid, content=pdf("same"))
    r2 = upload(client, h, "STATUTORY", "STAT_RETURN", cid, content=pdf("same"))
    assert r2.json()["duplicate_of"] == r1.json()["id"]
    assert client.delete(f"/api/v1/documents/{r2.json()['id']}", headers=h).status_code == 200
    client.post(f"/api/v1/documents/{r1.json()['id']}/approve", headers=admin_h, json={})
    assert client.delete(f"/api/v1/documents/{r1.json()['id']}", headers=h).status_code == 422


def test_requirements_checklist(client, org):
    h, cid = register_contractor(client)
    upload(client, h, "CONTRACTOR", "PAN", cid, document_number="ABCDE1234F")
    req = client.get(f"/api/v1/documents/requirements?entity_type=CONTRACTOR&entity_id={cid}", headers=h).json()
    by = {x["code"]: x for x in req}
    assert by["PAN"]["document"]["status"] == "SUBMITTED"
    assert by["GST"]["document"] is None and by["GST"]["is_mandatory"]


def test_contractor_cannot_delete_documents_uploaded_by_clms(client, org, admin_h):
    h, cid = active_contractor(client, org, admin_h)
    wid = active_work_order(client, org, h, admin_h, cid)
    r = upload(client, admin_h, "WORK_ORDER", "WORK_ORDER_COPY", wid, document_number="WO-COPY-1")
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]
    # the contractor can see it (it is their work order) but must not withdraw CLMS's upload
    assert client.get(f"/api/v1/documents/{doc_id}", headers=h).status_code == 200
    r = client.delete(f"/api/v1/documents/{doc_id}", headers=h)
    assert r.status_code == 403, r.text
    # CLMS roles have no delete permission at all
    assert client.delete(f"/api/v1/documents/{doc_id}", headers=admin_h).status_code == 403
    # the contractor can still withdraw its own pending upload
    own = upload(client, h, "STATUTORY", "PF_DOC", None, document_number="PF-1", expiry_date="2030-01-01").json()
    assert client.delete(f"/api/v1/documents/{own['id']}", headers=h).status_code == 200
