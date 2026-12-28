from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List
from datetime import datetime, date
import re


class UserBase(BaseModel):
    name: str
    email: EmailStr

    @validator("name")
    def name_not_whitespace_only(cls, v):
        if not v.strip():
            raise ValueError("Name must not be whitespace only.")
        if len(v) < 2:
            raise ValueError("Name must be at least 2 characters.")
        if len(v) > 100:
            raise ValueError("Name must be at most 100 characters.")
        return v.strip()


class UserCreate(UserBase):
    password: str

    @validator("password")
    def password_strength(cls, v):
        """Minimum 8 characters, maximum 72 (bcrypt limit), no whitespace-only."""
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters.")
        if len(v) > 72:
            raise ValueError("Password must be at most 72 characters (bcrypt limit).")
        if not v.strip():
            raise ValueError("Password must not be whitespace only.")
        return v

    @validator("email", pre=True)
    def lowercase_email(cls, v):
        if isinstance(v, str):
            return v.strip().lower()
        return v


class UserResponse(UserBase):
    id: int
    role: str
    created_at: datetime

    class Config:
        from_attributes = True


class SendOTPRequest(BaseModel):
    name: str
    email: EmailStr
    password: str

    @validator("email", pre=True)
    def normalize_send_otp_email(cls, v):
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @validator("password")
    def send_otp_password_minimum(cls, v):
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters.")
        return v


class VerifyOTPRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    otp_code: str

    @validator("email", pre=True)
    def verify_normalize_email(cls, v):
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @validator("otp_code")
    def otp_must_be_6_digits(cls, v):
        if not re.match(r"^\d{6}$", v):
            raise ValueError("OTP code must be exactly 6 digits.")
        return v


class OTPResponse(BaseModel):
    message: str


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[str] = None
    user_id: Optional[int] = None


class ClaimBase(BaseModel):
    claim_type: str
    incident_date: date
    description: str
    location: str

    @validator("claim_type")
    def claim_type_must_be_valid(cls, v):
        allowed = {"Vehicle Damage", "Theft", "Third-Party", "Fire", "Weather"}
        if v not in allowed:
            raise ValueError(f"Invalid claim type. Allowed: {', '.join(allowed)}")
        return v

    @validator("incident_date")
    def incident_date_not_future(cls, v):
        if v > date.today():
            raise ValueError("Incident date cannot be in the future.")
        return v

    @validator("description")
    def description_not_whitespace_only(cls, v):
        if not v.strip():
            raise ValueError("Description must not be whitespace only.")
        if len(v) > 500:
            raise ValueError("Description must be at most 500 characters.")
        return v.strip()

    @validator("location")
    def location_not_whitespace_only(cls, v):
        if not v.strip():
            raise ValueError("Location must not be whitespace only.")
        if len(v) > 255:
            raise ValueError("Location must be at most 255 characters.")
        return v.strip()


class ClaimCreate(ClaimBase):
    pass


class ClaimResponse(ClaimBase):
    id: int
    claim_number: str
    user_id: int
    status: str
    ai_summary: Optional[str] = None
    ai_category: Optional[str] = None
    risk_score: Optional[str] = None
    manager_recommendation: Optional[str] = None
    missing_information: Optional[str] = None
    ai_status: Optional[str] = "pending"
    ai_error: Optional[str] = None
    ai_model: Optional[str] = None
    ai_completed_at: Optional[datetime] = None
    created_at: datetime
    documents: List[DocumentResponse] = []

    class Config:
        from_attributes = True


class DocumentResponse(BaseModel):
    id: int
    file_name: str
    uploaded_at: datetime

    class Config:
        from_attributes = True