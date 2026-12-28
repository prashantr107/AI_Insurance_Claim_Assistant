"""P0-06 OTP and login flow hardening tests.

- OTPs stored as HMAC-SHA256 hashed keys
- Attempt limit (MAX_OTP_ATTEMPTS = 6) locks verification
- Existing email /send-otp returns identical response and sends no email
- SMTP failures invalidate OTP record cleanly
"""
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main  # noqa: E402
from database import Base, get_db  # noqa: E402
from models import models  # noqa: E402
from routes import auth_routes  # noqa: E402


@pytest.fixture()
def ctx(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite:///" + (tmp_path / "p0_06.db").as_posix().replace("\\", "/"),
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

    # Mock email sending
    monkeypatch.setattr(auth_routes, "send_otp_email", lambda *a, **k: None)

    yield {"client": client, "session": TestingSession}

    main.app.dependency_overrides.clear()
    engine.dispose()


def test_otp_stored_as_hashed_key(ctx):
    client = ctx["client"]
    r = client.post("/api/auth/send-otp", json={"name": "Alice", "email": "alice@example.com", "password": "password123"})
    assert r.status_code == 200

    with ctx["session"]() as db:
        record = db.query(models.OTPVerification).filter(models.OTPVerification.email == "alice@example.com").first()
        assert record is not None
        assert record.otp_key is not None
        assert len(record.otp_key) == 64  # SHA-256 hex digest
        # Plaintext code should not equal otp_key
        assert record.otp_code != record.otp_key


def test_otp_attempt_lockout(ctx):
    client = ctx["client"]
    r = client.post("/api/auth/send-otp", json={"name": "Bob", "email": "bob@example.com", "password": "password123"})
    assert r.status_code == 200

    # Try 6 wrong OTP codes
    for _ in range(6):
        r_fail = client.post(
            "/api/auth/register",
            json={"name": "Bob", "email": "bob@example.com", "password": "password123", "otp_code": "000000"},
        )
        assert r_fail.status_code == 400

    # 7th attempt with wrong code should say locked / new OTP sent
    r_locked = client.post(
        "/api/auth/register",
        json={"name": "Bob", "email": "bob@example.com", "password": "password123", "otp_code": "000000"},
    )
    assert r_locked.status_code == 400
    assert "No OTP found" in r_locked.json()["detail"] or "expired" in r_locked.json()["detail"]


def test_existing_email_send_otp_privacy(ctx, monkeypatch):
    client = ctx["client"]
    emails_sent = []

    def capture_email(email, code):
        emails_sent.append(email)

    # Register Alice first
    monkeypatch.setattr(auth_routes, "send_otp_email", capture_email)

    r = client.post("/api/auth/send-otp", json={"name": "Alice", "email": "alice@example.com", "password": "password123"})
    assert r.status_code == 200
    emails_sent.clear()

    with ctx["session"]() as db:
        otp = db.query(models.OTPVerification).filter(models.OTPVerification.email == "alice@example.com").first()
        code = otp.otp_code
    r2 = client.post("/api/auth/register", json={"name": "Alice", "email": "alice@example.com", "password": "password123", "otp_code": code})
    assert r2.status_code == 200

    # Now request OTP again for same email — should return 200 identical response
    # and should NOT send an email because account already exists
    r3 = client.post("/api/auth/send-otp", json={"name": "Alice", "email": "alice@example.com", "password": "password123"})
    assert r3.status_code == 200
    assert "OTP sent" in r3.json()["message"]
    # No email sent because account already exists
    assert emails_sent == []


def test_smtp_failure_cleans_up_otp(ctx, monkeypatch):
    client = ctx["client"]
    # Mock send_otp_email to raise an exception
    monkeypatch.setattr(auth_routes, "send_otp_email", lambda *a, **k: (_ for _ in ()).throw(Exception("SMTP down")))

    r = client.post("/api/auth/send-otp", json={"name": "Charlie", "email": "charlie@example.com", "password": "password123"})
    # Endpoint handles failure and cleans up record, returning success to prevent enumeration
    assert r.status_code == 200

    with ctx["session"]() as db:
        record = db.query(models.OTPVerification).filter(models.OTPVerification.email == "charlie@example.com").first()
        assert record is None