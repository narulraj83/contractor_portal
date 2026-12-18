"""Test harness: isolated in-memory DB per test, reference data, sample org and users."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="cssp-test-"))
os.environ.update(
    {
        "ENVIRONMENT": "test",
        "SECRET_KEY": "test-secret-key-0123456789-abcdefghijklmnopqrstuvwxyz",
        "PII_ENCRYPTION_KEYS": "Gk3zv2m7c2f7xJ6r0g0r8Zk1d7Z5m0X8b4R2q6Y9t1E=",
        "UPLOAD_DIR": str(_TMP / "uploads"),
        "EMAIL_OUTBOX_DIR": str(_TMP / "outbox"),
        "SCHEDULER_ENABLED": "false",
        "DATABASE_URL": "sqlite://",
        "AI_PROVIDER": "rules",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.db.seed_reference import seed_reference  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Base, Client, LegalEntity, Role, Unit, User, UserScope  # noqa: E402
from app.models.enums import RoleCode, UserType  # noqa: E402

PASSWORD = "Passw0rd!2026"


@pytest.fixture()
def engine():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    db_session.set_engine(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine) -> Iterator[Session]:
    s = db_session.SessionLocal()
    yield s
    s.close()


@pytest.fixture()
def org(db) -> dict:
    """Two clients: unit u1/u2 under client A, u3 under client B."""
    seed_reference(db)
    ca = Client(code="CA", name="Client A")
    cb = Client(code="CB", name="Client B")
    db.add_all([ca, cb])
    db.flush()
    la = LegalEntity(client_id=ca.id, code="LA", name="Legal A")
    lb = LegalEntity(client_id=cb.id, code="LB", name="Legal B")
    db.add_all([la, lb])
    db.flush()
    u1 = Unit(legal_entity_id=la.id, code="U1", name="Unit 1", state="Telangana")
    u2 = Unit(legal_entity_id=la.id, code="U2", name="Unit 2")
    u3 = Unit(legal_entity_id=lb.id, code="U3", name="Unit 3")
    db.add_all([u1, u2, u3])
    db.commit()
    return {"ca": ca, "cb": cb, "la": la, "lb": lb, "u1": u1, "u2": u2, "u3": u3}


def make_user(db: Session, username: str, role: RoleCode, *, contractor_id: int | None = None,
              all_units: bool = False, scopes: list[dict] | None = None) -> User:
    r = db.query(Role).filter(Role.code == role).one()
    u = User(
        username=username, email=f"{username}@example.com", full_name=username.title(),
        password_hash=hash_password(PASSWORD),
        user_type=r.user_type, contractor_id=contractor_id, all_units_access=all_units,
    )
    u.roles = [r]
    if r.user_type == UserType.CLMS:
        u.scopes = [UserScope(**s) for s in (scopes or [])]
    db.add(u)
    db.commit()
    return u


@pytest.fixture()
def client(engine) -> Iterator[TestClient]:
    with TestClient(create_app()) as c:
        yield c


def login(client: TestClient, username: str, password: str = PASSWORD) -> dict:
    r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def admin(db, org) -> User:
    return make_user(db, "clmsadmin", RoleCode.CLMS_ADMIN, all_units=True)


@pytest.fixture()
def admin_h(client, admin) -> dict:
    return login(client, admin.username)
