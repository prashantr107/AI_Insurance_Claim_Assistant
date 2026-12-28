from sqlalchemy import Column, Integer, String, Enum, DateTime, ForeignKey, Text, Float, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100))
    email = Column(String(100), unique=True, index=True)
    password_hash = Column(String(255))
    role = Column(Enum('customer', 'manager', name='user_roles'), default='customer')
    created_at = Column(DateTime, default=datetime.utcnow)

    claims = relationship("Claim", back_populates="customer")

class Claim(Base):
    __tablename__ = "claims"

    id = Column(Integer, primary_key=True, index=True)
    claim_number = Column(String(50), unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    claim_type = Column(String(100))
    incident_date = Column(DateTime)
    description = Column(Text)
    location = Column(String(255))
    estimated_amount = Column(Float)
    status = Column(Enum('pending', 'approved', 'rejected', name='claim_statuses'), default='pending')

    # AI Fields
    ai_summary = Column(Text, nullable=True)
    ai_category = Column(String(100), nullable=True)
    risk_score = Column(String(50), nullable=True)
    manager_recommendation = Column(Text, nullable=True)
    missing_information = Column(Text, nullable=True)
    ai_status = Column(String(50), default="pending", nullable=False)
    ai_error = Column(Text, nullable=True)
    ai_model = Column(String(100), nullable=True)
    ai_completed_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    customer = relationship("User", back_populates="claims")
    documents = relationship("Document", back_populates="claim")
    audit_logs = relationship("ClaimAuditLog", back_populates="claim")

class ClaimAuditLog(Base):
    __tablename__ = "claim_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), index=True)
    actor_id = Column(Integer, ForeignKey("users.id"), index=True)
    action = Column(String(50))
    previous_status = Column(String(50))
    new_status = Column(String(50))
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    claim = relationship("Claim", back_populates="audit_logs")
    actor = relationship("User", foreign_keys=[actor_id])

class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey("claims.id"))
    file_name = Column(String(255))
    file_path = Column(String(255))
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    claim = relationship("Claim", back_populates="documents")

class OTPVerification(Base):
    __tablename__ = "otp_verifications"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(100), index=True)
    otp_code = Column(String(6), nullable=True)  # Still keeping plaintext for email for now, but adding hashed key
    otp_key = Column(String(64), index=True)      # Derived key for verification
    attempts = Column(Integer, default=0)
    expires_at = Column(DateTime)
    is_used = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
