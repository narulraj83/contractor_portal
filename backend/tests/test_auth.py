from app.models import LoginHistory, User
from app.models.enums import RoleCode
from tests.conftest import PASSWORD, login, make_user


def test_login_me_and_permissions(client, admin):
    h = login(client, "clmsadmin")
    r = client.get("/api/v1/auth/me", headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["user_type"] == "CLMS"
    assert "contractor:approve" in body["permissions"]


def test_login_by_email_and_wrong_password(client, admin, db):
    r = client.post("/api/v1/auth/login", json={"username": "clmsadmin@example.com", "password": PASSWORD})
    assert r.status_code == 200
    r = client.post("/api/v1/auth/login", json={"username": "clmsadmin", "password": "wrong-pass-1"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_credentials"
    history = db.query(LoginHistory).filter(LoginHistory.username == "clmsadmin").all()
    assert [h.success for h in history] == [True, False]


def test_lockout_after_repeated_failures(client, admin, db):
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"username": "clmsadmin", "password": "bad-password-1"})
    r = client.post("/api/v1/auth/login", json={"username": "clmsadmin", "password": PASSWORD})
    assert r.status_code == 423
    db.expire_all()
    assert db.query(User).filter_by(username="clmsadmin").one().locked_until is not None


def test_protected_endpoint_requires_token(client, org):
    assert client.get("/api/v1/auth/me").status_code == 401
    r = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401


def test_refresh_rotation_and_reuse_detection(client, admin):
    client.post("/api/v1/auth/login", json={"username": "clmsadmin", "password": PASSWORD})
    old = client.cookies.get("cssp_refresh")
    r = client.post("/api/v1/auth/refresh")
    assert r.status_code == 200 and r.json()["access_token"]
    new = client.cookies.get("cssp_refresh")
    assert new and new != old
    client.cookies.set("cssp_refresh", old, path="/api/v1/auth")
    r = client.post("/api/v1/auth/refresh")
    assert r.status_code == 401
    # Reuse revoked the whole family, so the newest token is also dead.
    client.cookies.clear()
    client.cookies.set("cssp_refresh", new, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_logout_revokes_refresh(client, admin):
    client.post("/api/v1/auth/login", json={"username": "clmsadmin", "password": PASSWORD})
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_self_registration_creates_draft_contractor(client, org):
    r = client.post("/api/v1/auth/register", json={
        "company_name": "Acme Services", "full_name": "Ravi Kumar", "username": "acme_admin",
        "email": "ravi@acme.co.in", "mobile": "9876543210", "password": "Secur3Passw0rd",
    })
    assert r.status_code == 201, r.text
    h = login(client, "acme_admin", "Secur3Passw0rd")
    me = client.get("/api/v1/auth/me", headers=h).json()
    assert me["contractor_status"] == "DRAFT"
    assert me["contractor_reference_no"].startswith("CSP-")
    assert "contractor:approve" not in me["permissions"]


def test_weak_password_and_duplicate_registration(client, org):
    base = {"company_name": "Acme", "full_name": "Ravi", "username": "acme1", "email": "a@acme.co.in",
            "mobile": "9876543210"}
    r = client.post("/api/v1/auth/register", json={**base, "password": "onlyletters!"})
    assert r.status_code == 422
    assert client.post("/api/v1/auth/register", json={**base, "password": "G00dPassword"}).status_code == 201
    assert client.post("/api/v1/auth/register", json={**base, "password": "G00dPassword"}).status_code == 409


def test_role_based_access_denied(client, db, org):
    make_user(db, "viewer", RoleCode.CLMS_VIEWER, all_units=True)
    h = login(client, "viewer")
    assert client.get("/api/v1/users", headers=h).status_code == 403
    r = client.post("/api/v1/masters/clients", headers=h, json={"code": "X", "name": "Xyz"})
    assert r.status_code == 403


def test_scoped_admin_cannot_grant_wider_scope(client, db, org):
    make_user(db, "scoped", RoleCode.CLMS_ADMIN, scopes=[{"client_id": org["ca"].id}])
    h = login(client, "scoped")
    payload = {"username": "newuser", "email": "n@xyz.co.in", "full_name": "New User",
               "password": "G00dPassword", "role_codes": ["CLMS_VIEWER"]}
    r = client.post("/api/v1/users", headers=h, json={**payload, "scopes": [{"client_id": org["cb"].id}]})
    assert r.status_code == 403
    r = client.post("/api/v1/users", headers=h, json={**payload, "all_units_access": True})
    assert r.status_code == 403
    r = client.post("/api/v1/users", headers=h, json={**payload, "scopes": [{"client_id": org["ca"].id,
                                                                              "unit_id": org["u1"].id}]})
    assert r.status_code == 201, r.text


def test_org_tree_respects_scope(client, db, org):
    make_user(db, "scoped", RoleCode.CLMS_VIEWER, scopes=[{"client_id": org["ca"].id, "unit_id": org["u1"].id}])
    tree = client.get("/api/v1/masters/org-tree", headers=login(client, "scoped")).json()
    units = [u["code"] for c in tree for le in c["legal_entities"] for u in le["units"]]
    assert units == ["U1"]
