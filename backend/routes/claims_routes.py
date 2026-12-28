from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, date
import os
import uuid

from database import SessionLocal, get_db
from config import settings
from models import models
from schemas import schemas
from utils.auth import get_current_user, get_current_manager
from services.ai_service import analyze_claim_with_gemini
from services.report_service import generate_claim_pdf
from services.upload_service import save_upload, cleanup_saved_files
from services.claim_workflow import decide_claim, ClaimWorkflowError

router = APIRouter(prefix="/api/claims", tags=["claims"])

_SERVE_MIME_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}


def perform_ai_analysis(claim_id: int):
    db = SessionLocal()
    try:
        claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
        if not claim:
            return
        claim.ai_status = "processing"
        db.commit()

        documents = db.query(models.Document).filter(models.Document.claim_id == claim_id).all()
        image_paths = [doc.file_path for doc in documents if doc.file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.webp'))]
        try:
            ai_result = analyze_claim_with_gemini(claim.description, claim.claim_type, claim.estimated_amount, image_paths)
            claim.ai_summary = ai_result.get("summary")
            claim.ai_category = ai_result.get("category")
            claim.missing_information = ai_result.get("missing_information")
            claim.risk_score = ai_result.get("risk_score")
            claim.manager_recommendation = ai_result.get("recommendation")
            claim.ai_status = "completed"
            claim.ai_error = None
            claim.ai_model = settings.GEMINI_MODEL
            claim.ai_completed_at = datetime.utcnow()
        except Exception as e:
            claim.ai_status = "failed"
            claim.ai_error = "AI analysis failed. See server logs for details."
            claim.ai_completed_at = datetime.utcnow()
            import logging
            logging.getLogger(__name__).error(f"AI analysis failed for claim {claim_id}: {e}")
        db.commit()
    except Exception as e:
        db.rollback()
        import logging
        logging.getLogger(__name__).error(f"AI analysis background task failed for claim {claim_id}: {e}")
        try:
            claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
            if claim:
                claim.ai_status = "failed"
                claim.ai_error = "AI analysis failed. See server logs for details."
                db.commit()
        except Exception:
            pass
    finally:
        db.close()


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
    claim_number = f"CLM-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    try:
        parsed_date = datetime.strptime(incident_date, '%Y-%m-%d')
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
    if len(files) > settings.MAX_FILES_PER_CLAIM:
        raise HTTPException(status_code=400, detail=f"At most {settings.MAX_FILES_PER_CLAIM} files are allowed.")
    saved_files = []
    try:
        for file in files:
            file_path = save_upload(file, settings.UPLOAD_DIR, settings.MAX_UPLOAD_SIZE)
            saved_files.append((file.filename, file_path))
    except Exception:
        cleanup_saved_files([p for _, p in saved_files])
        raise
    new_claim = models.Claim(
        claim_number=claim_number, user_id=current_user.id, claim_type=claim_type,
        incident_date=parsed_date, description=description, location=location,
        estimated_amount=estimated_amount, status="pending",
        ai_status="pending", ai_model=settings.GEMINI_MODEL
    )
    db.add(new_claim)
    db.commit()
    db.refresh(new_claim)
    for original_name, file_path in saved_files:
        doc = models.Document(claim_id=new_claim.id, file_name=original_name, file_path=file_path)
        db.add(doc)
    db.commit()
    db.refresh(new_claim)
    background_tasks.add_task(perform_ai_analysis, new_claim.id)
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
def approve_claim(claim_id: int, note: str = Form(None), db: Session = Depends(get_db), current_manager: models.User = Depends(get_current_manager)):
    try:
        decide_claim(db, claim_id, "approved", current_manager, note=note)
    except ClaimWorkflowError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return {"message": "Claim approved successfully"}


@router.put("/{claim_id}/reject")
def reject_claim(claim_id: int, note: str = Form(None), db: Session = Depends(get_db), current_manager: models.User = Depends(get_current_manager)):
    try:
        decide_claim(db, claim_id, "rejected", current_manager, note=note)
    except ClaimWorkflowError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return {"message": "Claim rejected successfully"}


@router.get("/{claim_id}/audit-log")
def get_claim_audit_log(claim_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if current_user.role != "manager" and claim.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    logs = db.query(models.ClaimAuditLog).filter(models.ClaimAuditLog.claim_id == claim_id).order_by(models.ClaimAuditLog.created_at.asc()).all()
    return [{"id": log.id, "action": log.action, "actor_id": log.actor_id, "actor_name": log.actor.name if log.actor else None, "previous_status": log.previous_status, "new_status": log.new_status, "note": log.note, "created_at": log.created_at} for log in logs]


@router.get("/{claim_id}/report")
def download_report(claim_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if current_user.role != "manager" and claim.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    pdf_filename = f"claim_{claim.claim_number}.pdf"
    pdf_path = os.path.join(settings.UPLOAD_DIR, pdf_filename)
    generate_claim_pdf(claim, claim.customer, pdf_path)
    return FileResponse(path=pdf_path, filename=pdf_filename, media_type='application/pdf')


_SERVE_MIME_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}


@router.get("/{claim_id}/documents/{doc_id}")
def download_document(claim_id: int, doc_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if current_user.role != "manager" and claim.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    doc = db.query(models.Document).filter(models.Document.id == doc_id, models.Document.claim_id == claim_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not os.path.exists(doc.file_path):
        raise HTTPException(status_code=404, detail="File not found on server")
    ext = os.path.splitext(doc.file_path)[1].lower()
    media_type = _SERVE_MIME_TYPES.get(ext)
    filename = os.path.basename(doc.file_path)
    return FileResponse(path=doc.file_path, media_type=media_type or "application/octet-stream", filename=filename)


@router.get("/{claim_id}/documents/{doc_id}/image")
def serve_document_image(claim_id: int, doc_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    claim = db.query(models.Claim).filter(models.Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if current_user.role != "manager" and claim.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    doc = db.query(models.Document).filter(models.Document.id == doc_id, models.Document.claim_id == claim_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not os.path.exists(doc.file_path):
        raise HTTPException(status_code=404, detail="File not found on server")
    ext = os.path.splitext(doc.file_path)[1].lower()
    media_type = _SERVE_MIME_TYPES.get(ext)
    if not media_type:
        raise HTTPException(status_code=400, detail="File is not a viewable image")
    return FileResponse(path=doc.file_path, media_type=media_type)


_SERVE_MIME_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}