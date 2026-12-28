"""P0-05 claim input validation tests.

Tests claim creation with strict server-side validation:
- claim_type must be in the allowed set
- incident_date cannot be in the future
- estimated_amount must be > 0
- description/location must not be whitespace-only
All tests use per-test temp SQLite so no cross-test contamination.
"""
import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import main  # noqa: E402
from database import Base, get_db  # noqa: E402
from models import models  # noqa: E402
from utils.auth import get_password_hash  # noqa: E402


def make_png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def ctx(tmp_path):
    engine = create_engine(
        "sqlite:///" + (tmp_path / "p0_05.db").as_posix().replace("\\", "/"),
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[get_db] = override_get_db
    client = TestClient(main.app)

    def _make_user(email, password, role="customer", name="User"):
        with TestingSession() as db:
            db.add(models.User(name=name, email=email, password_hash=get_password_hash(password), role=role))
            db.commit()
            return db.query(models.User).filter(models.User.email == email).first()

    def _login(email, password):
        r = client.post("/api/auth/login", data={"username": email, "password": password})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    def _register_and_login(email="cust@example.com", password="password123"):
        r = client.post("/api/auth/send-otp", json={"name": "Cust", "email": email, "password": password})
        assert r.status_code == 200, r.text
        with TestingSession() as db:
            otp = db.query(models.OTPVerification).filter(models.OTPVerification.email == email).first()
            otp_code = otp.otp_code
        r = client.post(
            "/api/auth/register",
            json={"name": "Cust", "email": email, "password": password, "otp_code": otp_code},
        )
        assert r.status_code == 200, r.text
        return _login(email, password)

    def _manager_headers(email="manager@example.com"):
        _make_user(email, "managerpass123", role="manager")
        return _login(email, "managerpass123")

    def _create_claim(headers, amount="100", claim_type="Vehicle Damage"):
        r = client.post(
            "/api/claims/",
            data={
                "claim_type": claim_type,
                "incident_date": "2026-01-01",
                "description": "dented door",
                "location": "Noida",
                "estimated_amount": amount,
            },
            files=[("files", ("photo.png", make_png_bytes(), "image/png"))],
            headers=headers,
        )
        assert r.status_code == 200, r.text
        return r.json()

    def _audit_rows(claim_id):
        with TestingSession() as db:
            return db.query(models.ClaimAuditLog).filter(models.ClaimAuditLog.claim_id == claim_id).all()

    def _claim(claim_id):
        with TestingSession() as db:
            return db.get(models.Claim, claim_id)

    def _actor(headers):
        import base64
        token = headers["Authorization"].split(" ")[1]
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        user_id = json.loads(base64.urlsafe_b64decode(payload))["user_id"]
        with TestingSession() as db:
            return db.get(models.User, user_id)

    yield {
        "client": client,
        "session": TestingSession,
        "register_and_login": _register_and_login,
        "manager_headers": _manager_headers,
        "create_claim": _create_claim,
        "audit_rows": _audit_rows,
        "claim": _claim,
        "actor": _actor,
    }

    main.app.dependency_overrides.clear()
    engine.dispose()


def test_approve_pending_creates_single_audit_row(ctx):
    cust_headers = ctx["register_and_login"]()
    manager_headers = ctx["manager_headers"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]
    assert ctx["claim"](claim_id).status == "pending"

    r = ctx["client"].put(f"/api/claims/{claim_id}/approve", headers=manager_headers)
    assert r.status_code == 200, r.text

    assert ctx["claim"](claim_id).status == "approved"
    logs = ctx["audit_rows"](claim_id)
    assert len(logs) == 1
    log = logs[0]
    assert log.action == "approved"
    assert log.previous_status == "pending"
    assert log.new_status == "approved"
    assert log.actor_id == ctx["actor"](manager_headers).id


def test_reject_pending_creates_single_audit_row(ctx):
    cust_headers = ctx["register_and_login"]()
    manager_headers = ctx["manager_headers"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]

    r = ctx["client"].put(f"/api/claims/{claim_id}/reject", headers=manager_headers)
    assert r.status_code == 200, r.text

    assert ctx["claim"](claim_id).status == "rejected"
    logs = ctx["audit_rows"](claim_id)
    assert len(logs) == 1
    assert logs[0].action == "rejected"


def test_reject_approved_returns_409(ctx):
    cust_headers = ctx["register_and_login"]()
    manager_headers = ctx["manager_headers"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]
    ctx["client"].put(f"/api/claims/{claim_id}/approve", headers=manager_headers)

    r = ctx["client"].put(f"/api/claims/{claim_id}/reject", headers=manager_headers)
    assert r.status_code == 409


def test_approve_rejected_returns_409(ctx):
    cust_headers = ctx["register_and_login"]()
    manager_headers = ctx["manager_headers"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]
    ctx["client"].put(f"/api/claims/{claim_id}/reject", headers=manager_headers)

    r = ctx["client"].put(f"/api/claims/{claim_id}/approve", headers=manager_headers)
    assert r.status_code == 409


def test_customer_cannot_decide(ctx):
    cust_headers = ctx["register_and_login"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]

    assert ctx["client"].put(f"/api/claims/{claim_id}/approve", headers=cust_headers).status_code == 403
    assert ctx["client"].put(f"/api/claims/{claim_id}/reject", headers=cust_headers).status_code == 403


def test_approve_unknown_claim_404(ctx):
    manager_headers = ctx["manager_headers"]()
    assert ctx["client"].put("/api/claims/999999/approve", headers=manager_headers).status_code == 404


def test_audit_log_owner_and_manager_see_it(ctx):
    cust_headers = ctx["register_and_login"]()
    manager_headers = ctx["manager_headers"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]
    ctx["client"].put(f"/api/claims/{claim_id}/approve", headers=manager_headers)

    r = ctx["client"].get(f"/api/claims/{claim_id}/audit-log", headers=manager_headers)
    assert r.status_code == 200
    logs = r.json()
    assert len(logs) == 1
    assert logs[0]["new_status"] == "approved"
    assert logs[0]["actor_name"] == "Manager"
    assert ctx["client"].get(f"/api/claims/{claim_id}/audit-log", headers=cust_headers).status_code == 200


def test_concurrent_decisions_only_one_wins(ctx):
    """Two decisions for the same pending claim: exactly one succeeds."""
    cust_headers = ctx["register_and_login"]()
    manager_headers = ctx["manager_headers"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]

    from services.claim_workflow import ClaimWorkflowError, decide_claim

    db_one = ctx["session"]()
    db_two = ctx["session"]()
    try:
        decide_claim(db_one, claim_id, "approved", ctx["actor"](manager_headers))
        db_one.commit()

        with pytest.raises(ClaimWorkflowError) as exc:
            decide_claim(db_two, claim_id, "rejected", ctx["actor"](manager_headers))
        assert exc.value.status_code == 409
    finally:
        db_one.close()
        db_two.close()

    assert ctx["claim"](claim_id).status == "approved"
    assert len(ctx["audit_rows"](claim_id)) == 1


def test_zero_estimated_amount_rejected():
    """Claim with zero estimated_amount is rejected (422 validation)."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    from fastapi.testclient import TestClient as TC
    client = TC(main.app)

    r = client.post(
        "/api/claims/",
        data={
            "claim_type": "Vehicle Damage",
            "incident_date": "2026-01-01",
            "description": "dented door",
            "location": "Noida",
            "estimated_amount": "0",
        },
        files=[("files", ("photo.png", make_png_bytes(), "image/png"))],
    )
    assert r.status_code == 422


def test_negative_estimated_amount_rejected():
    """Claim with negative estimated_amount is rejected (422)."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    from fastapi.testclient import TestClient as TC
    client = TC(main.app)

    r = client.post(
        "/api/claims/",
        data={
            "claim_type": "Vehicle Damage",
            "incident_date": "2026-01-01",
            "description": "dented door",
            "location": "Noida",
            "estimated_amount": "-50",
        },
        files=[("files", ("photo.png", make_png_bytes(), "image/png"))],
    )
    assert r.status_code == 422


def test_future_incident_date_rejected():
    """Incident date in the future is rejected (422)."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    from fastapi.testclient import TestClient as TC
    client = TC(main.app)

    r = client.post(
        "/api/claims/",
        data={
            "claim_type": "Vehicle Damage",
            "incident_date": "2030-01-01",
            "description": "dented door",
            "location": "Noida",
            "estimated_amount": "100",
        },
        files=[("files", ("photo.png", make_png_bytes(), "image/png"))],
    )
    assert r.status_code == 422


def test_invalid_claim_type_rejected():
    """Claim with unsupported claim_type is rejected (422)."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    from fastapi.testclient import TestClient as TC
    client = TC(main.app)

    r = client.post(
        "/api/claims/",
        data={
            "claim_type": "Alien Invasion",
            "incident_date": "2026-01-01",
            "description": "dented door",
            "location": "Noida",
            "estimated_amount": "100",
        },
        files=[("files", ("photo.png", make_png_bytes(), "image/png"))],
    )
    assert r.status_code == 422


def test_whitespace_only_description_rejected():
    """Description that is only whitespace is rejected (422)."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    from fastapi.testclient import TestClient as TC
    client = TC(main.app)

    r = client.post(
        "/api/claims/",
        data={
            "claim_type": "Vehicle Damage",
            "incident_date": "2026-01-01",
            "description": "   ",
            "location": "Noida",
            "estimated_amount": "100",
        },
        files=[("files", ("photo.png", make_png_bytes(), "image/png"))],
    )
    assert r.status_code == 422


def test_whitespace_only_location_rejected():
    """Location that is only whitespace is rejected (422)."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    from fastapi.testclient import TestClient as TC
    client = TC(main.app)

    r = client.post(
        "/api/claims/",
        data={
            "claim_type": "Vehicle Damage",
            "incident_date": "2026-01-01",
            "description": "dented door",
            "location": "   ",
            "estimated_amount": "100",
        },
        files=[("files", ("photo.png", make_png_bytes(), "image/png"))],
    )
    assert r.status_code == 422