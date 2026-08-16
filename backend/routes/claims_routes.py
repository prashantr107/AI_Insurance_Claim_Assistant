from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime
import os
import uuid

from backend.database import get_db
from backend.models import models
from backend.schemas import schemas
from backend.utils.auth import get_current_user, get_current_manager
from backend.services.ai_service import analyze_claim_with_gemini
from backend.services.report_service import generate_claim_pdf

router = APIRouter(prefix="/api/claims", tags=["claims"])

UPLOAD_DIR = "backend/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def perform_ai_analysis(db: Session, claim_id: int):
    claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
    if not claim:
        return
    
    # Get associated documents (images)
    documents = db.query(models.Document).filter(models.Document.claim_id == claim_id).all()
    image_paths = [doc.file_path for doc in documents if doc.file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.webp'))]
    
    # Call Gemini API
    ai_result = analyze_claim_with_gemini(claim.description, claim.claim_type, claim.estimated_amount, image_paths)
    
    claim.ai_summary = ai_result.get("summary")
    claim.ai_category = ai_result.get("category")
    claim.missing_information = ai_result.get("missing_information")
    claim.risk_score = ai_result.get("risk_score")
    claim.manager_recommendation = ai_result.get("recommendation")
    
    db.commit()

@router.post("/", response_model=schemas.ClaimResponse)
async def submit_claim(
    background_tasks: BackgroundTasks,
    claim_type: str = Form(...),
    incident_date: str = Form(...),
    description: str = Form(...),
    location: str = Form(...),
    estimated_amount: float = Form(...),
    files: List[UploadFile] = File([]),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # Create claim record
    claim_number = f"CLM-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    new_claim = models.Claim(
        claim_number=claim_number,
        user_id=current_user.id,
        claim_type=claim_type,
        incident_date=datetime.strptime(incident_date, '%Y-%m-%d').date(),
        description=description,
        location=location,
        estimated_amount=estimated_amount,
        status="pending"
    )
    db.add(new_claim)
    db.commit()
    db.refresh(new_claim)

    # Save files
    for file in files:
        file_ext = file.filename.split('.')[-1]
        file_name = f"{uuid.uuid4().hex}.{file_ext}"
        file_path = os.path.join(UPLOAD_DIR, file_name)
        
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
            
        doc = models.Document(
            claim_id=new_claim.id,
            file_name=file.filename,
            file_path=file_path
        )
        db.add(doc)
    
    db.commit()

    # Trigger async AI analysis
    background_tasks.add_task(perform_ai_analysis, db, new_claim.id)

    return new_claim

@router.get("/", response_model=List[schemas.ClaimResponse])
def get_claims(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if current_user.role == "manager":
        claims = db.query(models.Claim).order_by(models.Claim.created_at.desc()).all()
    else:
        claims = db.query(models.Claim).filter(models.Claim.user_id == current_user.id).order_by(models.Claim.created_at.desc()).all()
    return claims

@router.get("/{claim_id}", response_model=schemas.ClaimResponse)
def get_claim(claim_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if current_user.role != "manager" and claim.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    return claim

@router.put("/{claim_id}/approve")
def approve_claim(claim_id: int, db: Session = Depends(get_db), current_manager: models.User = Depends(get_current_manager)):
    claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    claim.status = "approved"
    db.commit()
    return {"message": "Claim approved successfully"}

@router.put("/{claim_id}/reject")
def reject_claim(claim_id: int, db: Session = Depends(get_db), current_manager: models.User = Depends(get_current_manager)):
    claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    claim.status = "rejected"
    db.commit()
    return {"message": "Claim rejected successfully"}

@router.get("/{claim_id}/report")
def download_report(claim_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if current_user.role != "manager" and claim.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    pdf_filename = f"claim_{claim.claim_number}.pdf"
    pdf_path = os.path.join(UPLOAD_DIR, pdf_filename)
    
    generate_claim_pdf(claim, claim.customer, pdf_path)
    
    return FileResponse(path=pdf_path, filename=pdf_filename, media_type='application/pdf')
