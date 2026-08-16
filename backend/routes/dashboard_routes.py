from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from backend.database import get_db
from backend.models import models
from backend.utils.auth import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

@router.get("/stats")
def get_dashboard_stats(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if current_user.role == "manager":
        total = db.query(models.Claim).count()
        pending = db.query(models.Claim).filter(models.Claim.status == "pending").count()
        approved = db.query(models.Claim).filter(models.Claim.status == "approved").count()
        rejected = db.query(models.Claim).filter(models.Claim.status == "rejected").count()
        
        # Risk distribution
        high_risk = db.query(models.Claim).filter(models.Claim.risk_score == "High").count()
        medium_risk = db.query(models.Claim).filter(models.Claim.risk_score == "Medium").count()
        low_risk = db.query(models.Claim).filter(models.Claim.risk_score == "Low").count()

        return {
            "total_claims": total,
            "pending_claims": pending,
            "approved_claims": approved,
            "rejected_claims": rejected,
            "risk_distribution": {"High": high_risk, "Medium": medium_risk, "Low": low_risk}
        }
    else:
        total = db.query(models.Claim).filter(models.Claim.user_id == current_user.id).count()
        pending = db.query(models.Claim).filter(models.Claim.user_id == current_user.id, models.Claim.status == "pending").count()
        approved = db.query(models.Claim).filter(models.Claim.user_id == current_user.id, models.Claim.status == "approved").count()
        rejected = db.query(models.Claim).filter(models.Claim.user_id == current_user.id, models.Claim.status == "rejected").count()
        return {
            "total_claims": total,
            "pending_claims": pending,
            "approved_claims": approved,
            "rejected_claims": rejected
        }
