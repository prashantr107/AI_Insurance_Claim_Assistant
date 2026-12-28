from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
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