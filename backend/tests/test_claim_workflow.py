import base64
import io
import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-" + ("x" * 44))

import main  # noqa: E402
import routes.claims_routes as claims_routes  # noqa: E402
from database import Base, get_db  # noqa: E402
from models import models  # noqa: E402
from utils.auth import get_password_hash  # noqa: E402

claims_routes.analyze_claim_with_gemini = lambda *a, **k: {
    "summary": "s", "category": "c", "missing_information": "m",
    "risk_score": "Low", "recommendation": "r",
}


def make_png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def ctx(tmp_path):
    """Fresh DB + app client per test, with get_db bound to a temp engine."""
    engine = create_engine(
        "sqlite:///" + (tmp_path / "p0_04.db").as_posix().replace("\\", "/"),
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

    def _create_claim(headers, amount="100"):
        r = client.post(
            "/api/claims/",
            data={
                "claim_type": "Vehicle Damage",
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
    assert log.created_at is not None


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
    assert logs[0].previous_status == "pending"
    assert logs[0].new_status == "rejected"


def test_reject_approved_returns_409_without_audit_row(ctx):
    cust_headers = ctx["register_and_login"]()
    manager_headers = ctx["manager_headers"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]

    assert ctx["client"].put(f"/api/claims/{claim_id}/approve", headers=manager_headers).status_code == 200
    r = ctx["client"].put(f"/api/claims/{claim_id}/reject", headers=manager_headers)
    assert r.status_code == 409
    assert "already approved" in r.json()["detail"]

    assert ctx["claim"](claim_id).status == "approved"
    assert len(ctx["audit_rows"](claim_id)) == 1


def test_approve_rejected_returns_409_without_audit_row(ctx):
    cust_headers = ctx["register_and_login"]()
    manager_headers = ctx["manager_headers"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]

    assert ctx["client"].put(f"/api/claims/{claim_id}/reject", headers=manager_headers).status_code == 200
    r = ctx["client"].put(f"/api/claims/{claim_id}/approve", headers=manager_headers)
    assert r.status_code == 409
    assert "already rejected" in r.json()["detail"]

    assert ctx["claim"](claim_id).status == "rejected"
    assert len(ctx["audit_rows"](claim_id)) == 1


def test_customer_cannot_decide(ctx):
    cust_headers = ctx["register_and_login"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]

    assert ctx["client"].put(f"/api/claims/{claim_id}/approve", headers=cust_headers).status_code == 403
    assert ctx["client"].put(f"/api/claims/{claim_id}/reject", headers=cust_headers).status_code == 403

    assert ctx["claim"](claim_id).status == "pending"
    assert ctx["audit_rows"](claim_id) == []


def test_approve_unknown_claim_returns_404(ctx):
    manager_headers = ctx["manager_headers"]()
    assert ctx["client"].put("/api/claims/999999/approve", headers=manager_headers).status_code == 404
    assert ctx["client"].put("/api/claims/999999/reject", headers=manager_headers).status_code == 404


def test_audit_log_visible_to_owner_and_manager(ctx):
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
    other_headers = ctx["register_and_login"](email="other@example.com")
    assert ctx["client"].get(f"/api/claims/{claim_id}/audit-log", headers=other_headers).status_code == 403


def test_concurrent_decisions_only_one_wins(ctx):
    """Two decisions for the same pending claim: exactly one succeeds."""
    cust_headers = ctx["register_and_login"]()
    manager_headers = ctx["manager_headers"]()
    claim_id = ctx["create_claim"](cust_headers)["id"]

    from services.claim_workflow import ClaimWorkflowError, decide_claim

    # Two independent sessions both read the claim as pending, then both try to
    # decide it. The second conditional UPDATE must affect zero rows -> 409.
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