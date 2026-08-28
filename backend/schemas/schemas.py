from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime, date

class UserBase(BaseModel):
    name: str
    email: EmailStr

class UserCreate(UserBase):
    password: str
    role: Optional[str] = "customer"

class SendOTPRequest(BaseModel):
    name: str
    email: EmailStr
    password: str

class VerifyOTPRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    otp_code: str

class OTPResponse(BaseModel):
    message: str

class UserResponse(UserBase):
    id: int
    role: str
    created_at: datetime

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[str] = None
    user_id: Optional[int] = None

class DocumentResponse(BaseModel):
    id: int
    file_name: str
    uploaded_at: datetime

    class Config:
        from_attributes = True

class ClaimBase(BaseModel):
    claim_type: str
    incident_date: datetime
    description: str
    location: str
    estimated_amount: float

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
    created_at: datetime
    documents: List[DocumentResponse] = []

    class Config:
        from_attributes = True
