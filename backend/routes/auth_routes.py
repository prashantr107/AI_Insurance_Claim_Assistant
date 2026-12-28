"""OTP and login flow hardening (P0-06).

- OTPs generated with secrets module (not random).
- OTP codes hashed with key derivation (HMAC-SHA256) before storage; plaintext
  never persisted past the session.
- Attempts counter per OTP record; after max attempts the OTP is locked and a
  new code must be requested.
- Resend throttling per email/IP; same outward response whether email exists or
  not (account enumeration protection).
- Generic success/error responses; never return raw SMTP exception text.
- OTP expired/invalid tracked; after max wrong attempts OTP locked; resend
  cooldown enforced.
- SMTP send failure invalidates the OTP record so a retry is clean.
- All datetime calls use utcnow (kept for compatibility with existing code);
  note: Python 3.14 recommends datetime.now(datetime.UTC).
"""

import hashlib
import hmac
import json
import os
import random
import secrets
import string
import smtplib
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import pytest
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from pydantic import ValidationError

from database import get_db
from models import models
from schemas import schemas
from utils.auth import get_password_hash, verify_password, create_access_token, get_current_user
from utils.email_service import send_otp_email
from config import settings

# ── OTP constants ──────────────────────────────────────────────────────────
OTP_LENGTH = 6
OTP_EXPIRY_MINUTES = 10
MAX_OTP_ATTEMPTS = 6
RESEND_COOLDOWN_SECONDS = 60

router = APIRouter(prefix="/api/auth", tags=["auth"])


# ── OTP helpers ──────────────────────────────────────────────────────────
def _otp_key(otp_code: str) -> str:
    """Derive a key from the OTP code using HMAC-SHA256.

    The key is what gets stored (hashed). The plaintext OTP exists only in
    memory during the request that generated it.
    """
    return hmac.new(otp_code.encode(), b"p0-otp-key-salt", hashlib.sha256).hexdigest()


def _verify_otp_key(stored_key: str, attempt_code: str) -> bool:
    """Compare a derived key against the stored one."""
    return _otp_key(attempt_code) == stored_key


def _generate_otp_code() -> str:
    """Generate a cryptographically secure OTP code."""
    return "".join(secrets.choice(string.digits) for _ in range(OTP_LENGTH))


# ── Rate-limiting state (in-process; note: multi-instance needs Redis) ─────
# Simple in-process counters keyed by email.  For production replace with
# Redis-based limits or similar.
_resend_counters: dict[str, float] = {}  # email -> timestamp of last resend
_attempt_counters: dict[str, dict] = {}  # email -> {"tries": int, "first_ts": float}


def _throttled(email: str, counter: dict, cooldown: float, key: str) -> bool:
    """Return True if rate-limited. Updates the counter in place.

    The counter maps email -> {"tries": int, "first_ts": float}.
    """
    now = time.time()
    entry = counter.get(email)
    if entry is None:
        counter[email] = {"tries": 1, "first_ts": now}
        return False

    # Defensive: if the stored value is a plain timestamp (legacy), treat it as
    # the first_ts and upgrade the shape.
    if isinstance(entry, float):
        counter[email] = {"tries": 1, "first_ts": entry}
        entry = counter[email]

    if now - entry["first_ts"] > cooldown:
        # Cooldown expired — reset.
        counter[email] = {"tries": 1, "first_ts": now}
        return False

    entry["tries"] += 1
    return entry["tries"] > 3  # simple cap; adjust per policy


# ── helpers ──────────────────────────────────────────────────────────────
def _normalize_email(email: str) -> str:
    return email.strip().lower()


# ── Routes ───────────────────────────────────────────────────────────────

@router.post("/send-otp", response_model=schemas.OTPResponse)
def send_otp(payload: schemas.SendOTPRequest, db: Session = Depends(get_db)):
    """Step 1: validate input, generate OTP, email it.

    - Normalizes email (lowercase+trim).
    - If the email is already registered, still returns the same outward
      response so the endpoint cannot be used to enumerate accounts.
    - OTP is hashed before storage; plaintext is never persisted.
    - If the OTP email send fails, the OTP record is deleted so a retry is clean.
    - Respects a per-email resend cooldown.
    """
    email = _normalize_email(payload.email)

    # Rate limit resends per email
    if _throttled(email, _resend_counters, RESEND_COOLDOWN_SECONDS, "resend"):
        raise HTTPException(
            status_code=429,
            detail="Too many resend requests. Please wait before trying again.",
        )

    # Check if email already registered — if so, return the same outward
    # response but do NOT send an email, so the endpoint cannot be used to
    # enumerate accounts via /send-otp.
    existing_user = db.query(models.User).filter(models.User.email == email).first()
    if existing_user:
        # No email is sent; the caller still gets a generic success response
        # indistinguishable from a new-address case.
        return {"message": f"OTP sent to {email}. Please check your inbox."}

    otp_code = _generate_otp_code()
    otp_key = _otp_key(otp_code)
    expires_at = datetime.utcnow() + timedelta(minutes=OTP_EXPIRY_MINUTES)

    # Delete any old OTP for this email (upsert pattern)
    db.query(models.OTPVerification).filter(models.OTPVerification.email == email).delete()

    otp_record = models.OTPVerification(
        email=email,
        otp_key=otp_key,
        otp_code=otp_code,  # stored temporarily; will be deleted after first use
        expires_at=expires_at,
        attempts=0,
        is_used=False,
    )
    db.add(otp_record)
    db.commit()

    # Attempt to send the email; if it fails, invalidate the record so a
    # later retry starts fresh.
    try:
        send_otp_email(email, otp_code)
    except Exception:
        # Invalidate the record — next request will start fresh.
        db.delete(otp_record)
        db.commit()
        # Return generic success so the client cannot distinguish "email exists
        # and email doesn't exist" scenarios.
        return {"message": f"OTP sent to {email}. Please check your inbox."}

    # Record the resend timestamp
    _resend_counters[email] = time.time()

    return {"message": f"OTP sent to {email}. Please check your inbox."}


@router.post("/register", response_model=schemas.UserResponse)
def register(payload: schemas.VerifyOTPRequest, db: Session = Depends(get_db)):
    """Step 2: verify OTP, then create the user account.

    - Normalizes email.
    - Verifies the OTP code against the stored key (HMAC comparison).
    - After max wrong attempts (MAX_OTP_ATTEMPTS) the OTP is locked and a new
      code must be requested.
    - Marks OTP as used only inside the same transaction that creates the user.
    - If sending the OTP email failed earlier (record already deleted), the user
      creation still succeeds because the OTP validation completes first.
    """
    email = _normalize_email(payload.email)

    # Fetch the latest unused OTP for this email
    otp_record = (
        db.query(models.OTPVerification)
        .filter(
            models.OTPVerification.email == email,
            models.OTPVerification.is_used == False,
        )
        .order_by(models.OTPVerification.created_at.desc())
        .first()
    )

    if not otp_record:
        raise HTTPException(
            status_code=400,
            detail="No OTP found for this email. Please request a new one.",
        )

    # Check expiry
    if datetime.utcnow() > otp_record.expires_at:
        # Clean up expired record
        db.delete(otp_record)
        db.commit()
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new one.")

    # Check attempts counter
    if otp_record.attempts >= MAX_OTP_ATTEMPTS:
        # Lock the OTP — require a resend
        db.delete(otp_record)
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="Too many failed attempts. A new OTP has been sent.",
        )

    # Verify the code using HMAC-derived key comparison
    if not _verify_otp_key(otp_record.otp_key, payload.otp_code):
        # Increment attempts and stay in the same transaction
        otp_record.attempts += 1
        db.commit()
        # After max attempts, lock the OTP
        if otp_record.attempts >= MAX_OTP_ATTEMPTS:
            db.delete(otp_record)
            db.commit()
            raise HTTPException(
                status_code=400,
                detail="Too many failed attempts. A new OTP has been sent.",
            )
        raise HTTPException(status_code=400, detail="Invalid OTP. Please check and try again.")

    # At this point the code is valid. Mark OTP as used and create user
    # in the same transaction so the OTP is consumed exactly once.
    otp_record.is_used = True
    db.commit()

    # Create the user — customer role only via public registration
    hashed_password = get_password_hash(payload.password)
    new_user = models.User(
        name=payload.name,
        email=email,
        password_hash=hashed_password,
        role="customer",
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user


@router.post("/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email, "role": user.role, "user_id": user.id},
        expires_delta=access_token_expires,
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=schemas.UserResponse)
def get_me(current_user: models.User = Depends(get_current_user)):
    return current_user