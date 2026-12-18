"""Sample development data, created through the real services so every business rule,
audit entry and notification is exercised exactly as in normal use.
All organisations and people are fictional."""

from __future__ import annotations

import io
import struct
import zlib
from datetime import date, timedelta

from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import UserContext
from app.core.security import hash_password
from app.models import Client, LegalEntity, Role, Unit, User, UserScope
from app.models.enums import RoleCode, UserType
from app.schemas.contractor import ContractorIn
from app.schemas.employee import EmployeeIn
from app.schemas.licence import LicenceIn, RenewalIn
from app.schemas.work_order import WorkOrderIn
from app.services import (
    contractor_service,
    document_service,
    employee_service,
    expiry_service,
    licence_service,
    work_order_service,
)
from app.utils.dates import today


def _pdf(title: str, lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(60, 780, title)
    c.setFont("Helvetica", 11)
    y = 750
    for line in lines + ["", "SAMPLE DOCUMENT - generated for development use only"]:
        c.drawString(60, y, line)
        y -= 18
    c.save()
    return buf.getvalue()


def _png(seed: int) -> bytes:
    """A small, valid RGB PNG (placeholder photograph)."""
    w = h = 48
    rows = b"".join(
        b"\x00" + bytes(v for x in range(w) for v in ((x * 5 + seed * 40) % 256, (y * 5) % 256, (seed * 90) % 256))
        for y in range(h)
    )

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def _user(db: Session, username: str, full_name: str, role: RoleCode, password: str, *,
          contractor_id: int | None = None, all_units: bool = False, scopes: list[dict] | None = None) -> User:
    existing = db.scalar(select(User).where(User.username == username))
    if existing:
        return existing
    r = db.scalar(select(Role).where(Role.code == role))
    u = User(username=username, email=f"{username}@cssp-demo.in", full_name=full_name, mobile="9000012345",
             password_hash=hash_password(password), user_type=r.user_type, contractor_id=contractor_id,
             all_units_access=all_units)
    u.roles = [r]
    if r.user_type == UserType.CLMS:
        u.scopes = [UserScope(**s) for s in (scopes or [])]
    db.add(u)
    db.flush()
    return u


def _ctx(db: Session, user: User) -> UserContext:
    db.refresh(user)
    perms = frozenset(p.code for r in user.roles for p in r.permissions)
    return UserContext(user=user, db=db, ip="127.0.0.1", permissions=perms)


def _contractor(db, admin_ctx, owner: User, payload: dict, docs: bool = True) -> int:
    ctx = _ctx(db, owner)
    c = contractor_service.create(db, ctx, ContractorIn(**payload))
    if docs:
        for code, number in (("COMPANY_REG", payload["registration_number"]), ("PAN", payload["pan"]),
                             ("GST", payload["gstin"]), ("BANK_PROOF", None)):
            document_service.upload(db, ctx, content=_pdf(f"{code} - {payload['name']}", [f"Number: {number or '-'}"]),
                                    filename=f"{code.lower()}.pdf", category_id=None, category_code=code,
                                    entity_type="CONTRACTOR", entity_id=c.id, document_number=number)
    return c.id


def seed_sample(db: Session, password: str) -> dict:
    if db.scalar(select(Client.id).limit(1)):
        return {"skipped": "sample data already present"}
    t = today()

    # ---------- organisation ----------
    sun = Client(code="SUNRISE", name="Sunrise Manufacturing Ltd", external_code="CL001")
    blue = Client(code="BLUEWAVE", name="Bluewave Pharma Ltd", external_code="CL002")
    db.add_all([sun, blue])
    db.flush()
    sun_le = LegalEntity(client_id=sun.id, code="SAC", name="Sunrise Auto Components Pvt Ltd")
    blue_le = LegalEntity(client_id=blue.id, code="BWF", name="Bluewave Formulations Pvt Ltd")
    db.add_all([sun_le, blue_le])
    db.flush()
    hyd = Unit(legal_entity_id=sun_le.id, code="HYD", name="Hyderabad Plant", state="Telangana",
               address="Plot 12, IDA Patancheru, Hyderabad")
    che = Unit(legal_entity_id=sun_le.id, code="CHE", name="Chennai Plant", state="Tamil Nadu",
               address="SIPCOT Industrial Park, Sriperumbudur")
    viz = Unit(legal_entity_id=blue_le.id, code="VIZ", name="Visakhapatnam Unit", state="Andhra Pradesh",
               address="Pharma City, Parawada")
    db.add_all([hyd, che, viz])
    db.flush()

    # ---------- CLMS users ----------
    admin = _user(db, "clms.admin", "Priya Raman", RoleCode.CLMS_ADMIN, password, all_units=True)
    _user(db, "clms.approver", "Suresh Babu", RoleCode.CLMS_APPROVER, password,
          scopes=[{"client_id": sun.id}])
    _user(db, "compliance", "Meena Iyer", RoleCode.COMPLIANCE_OFFICER, password, all_units=True)
    _user(db, "clms.viewer", "Arjun Mehta", RoleCode.CLMS_VIEWER, password,
          scopes=[{"client_id": sun.id, "legal_entity_id": sun_le.id, "unit_id": hyd.id}])
    db.commit()
    actx = _ctx(db, admin)

    def mapping(unit, le, client, cat="MANPOWER", svc="HOUSEKEEPING"):
        return {"client_id": client.id, "legal_entity_id": le.id, "unit_id": unit.id,
                "contractor_category": cat, "service_type": svc}

    def base(name, pan, gstin, reg, state="Telangana", district="Hyderabad", pin="500032", **over):
        d = {"name": name, "company_type": "PVT_LTD", "registration_number": reg, "pan": pan, "gstin": gstin,
             "registered_address": f"{name}, Main Road", "communication_address": f"{name}, Main Road",
             "state": state, "district": district, "pin_code": pin, "bank_name": "State Bank of India",
             "bank_branch": "Main Branch", "account_holder": name, "account_number": "300012345678",
             "ifsc_code": "SBIN0001234"}
        d.update(over)
        return d

    # ---------- 1. Active contractor with full data ----------
    lak_admin = _user(db, "lakshmi.admin", "Venkat Rao", RoleCode.CONTRACTOR_ADMIN, password)
    c1 = _contractor(db, actx, lak_admin, {
        **base("Sri Lakshmi Facility Services Pvt Ltd", "AAKCS1234L", "36AAKCS1234L1Z2", "U74900TG2015PTC098765"),
        "contact": {"contact_person": "Venkat Rao", "designation": "Managing Director", "mobile": "9849012345",
                    "email": "venkat@srilakshmi-fs.in"},
        "mappings": [mapping(hyd, sun_le, sun), mapping(che, sun_le, sun, svc="PRODUCTION")]})
    lctx = _ctx(db, lak_admin)
    contractor_service.submit(db, lctx, c1)
    contractor_service.start_review(db, actx, c1)
    contractor_service.approve(db, actx, c1, "All documents verified", activate=True)
    hr = _user(db, "lakshmi.hr", "Kavitha Reddy", RoleCode.CONTRACTOR_HR, password, contractor_id=c1)
    _user(db, "lakshmi.docs", "Naveen Kumar", RoleCode.CONTRACTOR_DOC, password, contractor_id=c1)
    db.commit()

    def licence(ctx, number, unit, le, client, issue, expiry, manpower, ltype="CLRA"):
        lic = licence_service.create(db, ctx, LicenceIn(
            client_id=client.id, legal_entity_id=le.id, unit_id=unit.id, licence_number=number, licence_type=ltype,
            issuing_authority="Assistant Commissioner of Labour", issue_date=issue, expiry_date=expiry,
            approved_manpower=manpower, work_location=unit.name))
        document_service.upload(db, ctx, content=_pdf("Form VI - Licence", [
            f"Licence No: {number}", f"Date of issue: {issue:%d/%m/%Y}", f"Valid up to: {expiry:%d/%m/%Y}",
            f"Maximum number of workmen: {manpower}", "Issued by: Assistant Commissioner of Labour"]),
            filename=f"licence_{number.replace('/', '_')}.pdf", category_id=None, category_code="CONTRACTOR_LICENCE",
            entity_type="LICENCE", entity_id=lic.id, document_number=number, issue_date=issue, expiry_date=expiry)
        licence_service.submit(db, ctx, lic.id)
        return lic

    l1 = licence(lctx, "CLRA/HYD/2025/0142", hyd, sun_le, sun, t - timedelta(days=200), t + timedelta(days=165), 40)
    licence_service.review(db, actx, l1.id, True, "Verified with original")
    l2 = licence(lctx, "CLRA/CHE/2025/0077", che, sun_le, sun, t - timedelta(days=340), t + timedelta(days=25), 15)
    licence_service.review(db, actx, l2.id, True, None)
    # renewal application in progress for the expiring licence
    pre = licence_service.renewal_prefill(db, lctx, l2.id)["suggested"]
    ren = licence_service.apply_renewal(db, lctx, l2.id, RenewalIn(**{**pre, "new_licence_number": "CLRA/CHE/2026/0031",
                                                                      "new_approved_manpower": 25}))
    document_service.upload(db, lctx, content=_pdf("Renewed Licence", ["Licence No: CLRA/CHE/2026/0031"]),
                            filename="renewed_licence.pdf", category_id=None, category_code="RENEWED_LICENCE",
                            entity_type="LICENCE_RENEWAL", entity_id=ren.id, document_number="CLRA/CHE/2026/0031",
                            expiry_date=pre["new_expiry_date"])
    licence_service.submit_renewal(db, lctx, ren.id)
    # a licence awaiting first approval
    licence(lctx, "BOCW/HYD/2026/0009", hyd, sun_le, sun, t - timedelta(days=10), t + timedelta(days=355), 20, "BOCW")

    def work_order(number, unit, contractor_id, start, end, manpower, dept, desc, ack=True):
        wo = work_order_service.create(db, actx, WorkOrderIn(
            work_order_number=number, client_id=sun.id, legal_entity_id=sun_le.id, unit_id=unit.id,
            contractor_id=contractor_id, department=dept, work_description=desc, work_order_type="MANPOWER",
            start_date=start, end_date=end, contract_value=2400000, approved_manpower=manpower))
        document_service.upload(db, actx, content=_pdf(f"Work Order {number}", [desc, f"Period: {start} to {end}"]),
                                filename=f"{number}.pdf", category_id=None, category_code="WORK_ORDER_COPY",
                                entity_type="WORK_ORDER", entity_id=wo.id, document_number=number)
        if ack:
            work_order_service.acknowledge(db, _ctx(db, lak_admin) if contractor_id == c1 else None, wo.id,
                                           "Accepted")
        return wo

    wo1 = work_order("SAC/HYD/WO/2026/101", hyd, c1, t - timedelta(days=120), t + timedelta(days=245), 12,
                     "PRODUCTION", "Production line support - assembly shop")
    wo2 = work_order("SAC/HYD/WO/2026/118", hyd, c1, t - timedelta(days=90), t + timedelta(days=20), 6,
                     "MAINTENANCE", "Housekeeping and utility services")
    wo3 = work_order("SAC/CHE/WO/2026/044", che, c1, t - timedelta(days=60), t + timedelta(days=300), 8,
                     "STORES", "Material handling and loading/unloading")
    work_order("SAC/HYD/WO/2026/131", hyd, c1, t + timedelta(days=7), t + timedelta(days=372), 10,
               "QUALITY", "Inspection support for new product line", ack=False)

    hctx = _ctx(db, hr)
    people = [
        ("Ramesh Kumar", "Male", "SEMI_SKILLED", "OPERATOR"), ("Lakshmi Devi", "Female", "UNSKILLED", "HOUSEKEEPER"),
        ("Mohammed Irfan", "Male", "SKILLED", "TECHNICIAN"), ("Anitha Rani", "Female", "UNSKILLED", "HELPER"),
        ("Srinivas Goud", "Male", "SKILLED", "ELECTRICIAN"), ("Padma Priya", "Female", "SEMI_SKILLED", "OPERATOR"),
        ("Raju Naik", "Male", "UNSKILLED", "HELPER"), ("Suresh Yadav", "Male", "SEMI_SKILLED", "OPERATOR"),
        ("Bhavani Shankar", "Male", "HIGHLY_SKILLED", "SUPERVISOR"), ("Kiran Kumar", "Male", "UNSKILLED", "HELPER"),
        ("Saritha Bai", "Female", "UNSKILLED", "HOUSEKEEPER"), ("Vijay Kumar", "Male", "SKILLED", "TECHNICIAN"),
        ("Arun Prakash", "Male", "SEMI_SKILLED", "OPERATOR"), ("Selvi Murugan", "Female", "UNSKILLED", "HELPER"),
    ]
    placement = [wo1] * 7 + [wo2] * 3 + [wo3] * 3 + [None]
    emp_ids = []
    for i, ((name, gender, cat, desig), wo) in enumerate(zip(people, placement, strict=True), start=1):
        e, _ = employee_service.create(db, hctx, EmployeeIn(
            employee_code=f"SLF{i:04d}", name=name, date_of_birth=date(1985 + i % 12, (i % 12) + 1, (i * 2) % 27 + 1),
            gender=gender, father_spouse_name=f"{name.split()[-1]} Senior", mobile=f"9{(700000000 + i * 1371):09d}",
            date_of_joining=max(wo.start_date, t - timedelta(days=100 - i)) if wo else t - timedelta(days=5),
            department=wo.department if wo else "STORES", designation=desig, category=cat, shift=["GEN", "A", "B", "C"][i % 4],
            uan=f"10{(1234500000 + i):010d}", esi_number=f"52{(10000000 + i):08d}", id_proof_type="VOTER_ID",
            id_proof_number=f"TGV{(4400000 + i):07d}", work_order_id=wo.id if wo else None,
            unit_id=None if wo else che.id))
        emp_ids.append(e.id)
    # documents for most employees (a few deliberately incomplete)
    for i, eid in enumerate(emp_ids[:10], start=1):
        document_service.upload(db, hctx, content=_png(i), filename="photo.png", category_id=None,
                                category_code="EMP_PHOTO", entity_type="EMPLOYEE", entity_id=eid)
        document_service.upload(db, hctx, content=_pdf("Identity Proof", [f"ID: TGV{4400000 + i:07d}"]),
                                filename="id_proof.pdf", category_id=None, category_code="EMP_ID_PROOF",
                                entity_type="EMPLOYEE", entity_id=eid, document_number=f"TGV{4400000 + i:07d}")
        document_service.upload(db, hctx, content=_pdf("Address Proof", ["Address on record"]),
                                filename="address_proof.pdf", category_id=None, category_code="EMP_ADDRESS_PROOF",
                                entity_type="EMPLOYEE", entity_id=eid)
    employee_service.exit_employee(db, lctx, emp_ids[6], t - timedelta(days=3), "Resigned - personal reasons")
    # statutory documents: one approved, one rejected, one pending, insurance expiring
    d1 = document_service.upload(db, lctx, content=_pdf("PF ECR", ["Wage month: previous"]), filename="pf_ecr.pdf",
                                 category_id=None, category_code="PF_DOC", entity_type="STATUTORY", entity_id=c1,
                                 document_number="PF-ECR-2026-11")
    document_service.review(db, actx, d1["id"], True, "OK")
    d2 = document_service.upload(db, lctx, content=_pdf("ESI Challan", ["Month: previous"]), filename="esi.pdf",
                                 category_id=None, category_code="ESI_DOC", entity_type="STATUTORY", entity_id=c1,
                                 document_number="ESI-2026-11")
    document_service.review(db, actx, d2["id"], False, "Challan amount does not match the employee count")
    document_service.upload(db, lctx, content=_pdf("WC Policy", ["Policy No: WC/2026/55821"]), filename="wc_policy.pdf",
                            category_id=None, category_code="INSURANCE", entity_type="STATUTORY", entity_id=c1,
                            document_number="WC/2026/55821", issue_date=t - timedelta(days=340),
                            expiry_date=t + timedelta(days=12))

    # ---------- 2. Active contractor with an expired licence ----------
    metro_admin = _user(db, "metro.admin", "Farhan Ali", RoleCode.CONTRACTOR_ADMIN, password)
    c2 = _contractor(db, actx, metro_admin, {
        **base("Metro Security Solutions", "AAFFM5678K", "36AAFFM5678K1Z9", "U80200TG2017PTC112233",
               company_type="PARTNERSHIP"),
        "contact": {"contact_person": "Farhan Ali", "designation": "Partner", "mobile": "9866012345",
                    "email": "farhan@metrosecurity.in"},
        "mappings": [mapping(hyd, sun_le, sun, cat="SERVICE", svc="SECURITY")]})
    mctx = _ctx(db, metro_admin)
    contractor_service.submit(db, mctx, c2)
    contractor_service.approve(db, actx, c2, None, activate=True)
    lm = licence(mctx, "CLRA/HYD/2025/0188", hyd, sun_le, sun, t - timedelta(days=380), t + timedelta(days=60), 10)
    licence_service.review(db, actx, lm.id, True, None)
    wo_m = work_order_service.create(db, actx, WorkOrderIn(
        work_order_number="SAC/HYD/WO/2026/090", client_id=sun.id, legal_entity_id=sun_le.id, unit_id=hyd.id,
        contractor_id=c2, department="ADMIN", work_description="Plant security - 24x7 three shifts",
        work_order_type="MANPOWER", start_date=t - timedelta(days=150), end_date=t + timedelta(days=210),
        contract_value=1800000, approved_manpower=9))
    work_order_service.acknowledge(db, mctx, wo_m.id, None)
    for i, name in enumerate(["Gopal Singh", "Harish Chandra", "Imran Khan", "Jagan Mohan"], start=1):
        employee_service.create(db, mctx, EmployeeIn(
            employee_code=f"MSS{i:03d}", name=name, date_of_birth=date(1980 + i, 3, 10 + i), gender="Male",
            father_spouse_name="Senior", mobile=f"98660{i:05d}", date_of_joining=t - timedelta(days=140),
            department="ADMIN", designation="SECURITY_GUARD", category="SEMI_SKILLED", shift="A",
            work_order_id=wo_m.id))
    # the licence then lapses (simulated): deployments are now blocked
    lm.issue_date, lm.expiry_date = t - timedelta(days=380), t - timedelta(days=15)
    db.commit()

    # ---------- 3. Submitted, awaiting review ----------
    green_admin = _user(db, "greenleaf.admin", "Rekha Nair", RoleCode.CONTRACTOR_ADMIN, password)
    c3 = _contractor(db, actx, green_admin, {
        **base("Greenleaf Housekeeping Services", "AAGCG4321M", "33AAGCG4321M1Z7", "U93000TN2019PTC131313",
               state="Tamil Nadu", district="Chennai", pin="600032"),
        "contact": {"contact_person": "Rekha Nair", "designation": "Director", "mobile": "9840012345",
                    "email": "rekha@greenleafhk.in"},
        "mappings": [mapping(che, sun_le, sun)]})
    contractor_service.submit(db, _ctx(db, green_admin), c3)

    # ---------- 4. Draft ----------
    apex_admin = _user(db, "apex.admin", "Deepak Joshi", RoleCode.CONTRACTOR_ADMIN, password)
    _contractor(db, actx, apex_admin, {
        "name": "Apex Engineering Works", "company_type": "PROPRIETORSHIP", "state": "Andhra Pradesh",
        "contact": {"contact_person": "Deepak Joshi", "mobile": "9701012345", "email": "deepak@apexeng.in"},
        "mappings": [mapping(viz, blue_le, blue, cat="JOB_WORK", svc="MAINTENANCE")]}, docs=False)

    # ---------- 5. Rejected ----------
    coastal_admin = _user(db, "coastal.admin", "Lavanya Prasad", RoleCode.CONTRACTOR_ADMIN, password)
    c5 = _contractor(db, actx, coastal_admin, {
        **base("Coastal Manpower Agency", "AACCC9876P", "37AACCC9876P1Z3", "U74140AP2020PTC045678",
               state="Andhra Pradesh", district="Visakhapatnam", pin="530017"),
        "contact": {"contact_person": "Lavanya Prasad", "designation": "Proprietor", "mobile": "9912012345",
                    "email": "lavanya@coastalmanpower.in"},
        "mappings": [mapping(viz, blue_le, blue)]})
    contractor_service.submit(db, _ctx(db, coastal_admin), c5)
    contractor_service.reject(db, actx, c5, "GST certificate name does not match the PAN. Upload the corrected certificate.")

    alerts = expiry_service.run_all(db)
    return {"clients": 2, "units": 3, "contractors": 5, "alerts": alerts}
