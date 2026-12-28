import random
import re
import string
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm
from database import get_db
from models import models
from schemas import schemas
from utils.auth import get_password_hash, verify_password, create_access_token, get_current_user
from utils.email_service import send_otp_email
from datetime import timedelta, datetime
from config import settings

router = APIRouter(prefix="/api/auth", tags=["auth"])


def generate_otp(length: int = 6) -> str:
    return "".join(random.choices(string.digits, k=length))


@router.post("/send-otp", response_model=schemas.OTPResponse)
def send_otp(payload: schemas.SendOTPRequest, db: Session = Depends(get_db)):
    """Step 1 of registration: validate input, generate OTP, email it."""
    # Normalize email: lowercase and trim
    email = payload.email.strip().lower()

    # Check email not already registered (case-insensitive via normalized lookup)
    existing_user = db.query(models.User).filter(models.User.email == email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    otp_code = generate_otp()
    expires_at = datetime.utcnow() + timedelta(minutes=10)

    # Upsert: delete any old OTP for this email, then create fresh one
    db.query(models.OTPVerification).filter(
        models.OTPVerification.email == email
    ).delete()
    otp_record = models.OTPVerification(
        email=email,
        otp_code=otp_code,
        expires_at=expires_at,
        is_used=False,
    )
    db.add(otp_record)
    db.commit()

    # Send email (raises exception if SMTP fails)
    try:
        send_otp_email(email, otp_code)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Failed to send OTP email. Please check your email address and try again."
        )

    return {"message": f"OTP sent to {email}. Please check your inbox."}


@router.post("/register", response_model=schemas.UserResponse)
def register(payload: schemas.VerifyOTPRequest, db: Session = Depends(get_db)):
    """Step 2 of registration: verify OTP, then create the user account."""
    # Normalize email: lowercase and trim
    email = payload.email.strip().lower()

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
        raise HTTPException(status_code=400, detail="No OTP found for this email. Please request a new OTP.")

    if datetime.utcnow() > otp_record.expires_at:
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new one.")

    if otp_record.otp_code != payload.otp_code.strip():
        raise HTTPException(status_code=400, detail="Invalid OTP. Please check and try again.")

    # Mark OTP as used
    otp_record.is_used = True
    db.commit()

    # Check for duplicate emails (case-insensitive, even after normalization)
    # Since we normalize on the way in, a direct lookup is sufficient:
    existing_user = db.query(models.User).filter(models.User.email == email).first()
    if existing_user:
        # This should not happen if OTP flow is respected, but guard anyway.
        raise HTTPException(status_code=400, detail="Email already registered. Please use a different email or login.")

    # Create the user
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
        expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=schemas.UserResponse)
def get_me(current_user: models.User = Depends(get_current_user)):
    return current_user