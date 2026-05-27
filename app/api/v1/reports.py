from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import Report, Study, Patient, User
from app.schemas.report import ReportHistoryItem
from app.api.dependencies import require_role

router = APIRouter(prefix="/reports", tags=["Reports"])

@router.get("/history", response_model=list[ReportHistoryItem])
def get_reports_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["oncologist", "admin"]))
):
    query = db.query(Report, Study, Patient, User).join(
        Study, Report.study_id == Study.id
    ).join(
        Patient, Report.patient_id == Patient.id
    ).outerjoin(
        User, Report.radiologist_id == User.id
    ).order_by(Study.study_date.desc())
    
    results = query.all()
    
    response = []
    for report, study, patient, radiologist in results:
        # Find acquisitions for this study to get image paths
        from app.db.models import Acquisition
        acqs = db.query(Acquisition).filter(Acquisition.study_id == study.id).all()
        img_paths = {"l_cc": None, "l_mlo": None, "r_cc": None, "r_mlo": None}
        for acq in acqs:
            lat = acq.laterality.lower()
            vtype = acq.view_type.lower()
            if lat == "izquierdo":
                if vtype == "cc": img_paths["l_cc"] = acq.image_path
                elif vtype == "mlo": img_paths["l_mlo"] = acq.image_path
            elif lat == "derecho":
                if vtype == "cc": img_paths["r_cc"] = acq.image_path
                elif vtype == "mlo": img_paths["r_mlo"] = acq.image_path

        item = {
            "id": report.id,
            "report_code": report.report_code,
            "study_id": report.study_id,
            "patient_id": report.patient_id,
            "report_date": report.report_date,
            "birads": report.birads,
            "laterality": report.laterality,
            "diagnosis": report.diagnosis,
            "status": report.status,
            "ai_confidence": report.ai_confidence,
            "findings": report.findings,
            "recommendation": report.recommendation,
            "radiologist_id": report.radiologist_id,
            "created_at": report.created_at,
            "updated_at": report.updated_at,
            "patient_name": patient.full_name,
            "patient_code": patient.patient_code,
            "radiologist_name": radiologist.full_name if radiologist else None,
            "study_date": study.study_date,
            "image_l_cc": img_paths["l_cc"],
            "image_l_mlo": img_paths["l_mlo"],
            "image_r_cc": img_paths["r_cc"],
            "image_r_mlo": img_paths["r_mlo"]
        }
        response.append(item)
        
    return response

@router.get("/patient/{patient_id}", response_model=list[ReportHistoryItem])
def get_patient_reports(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["oncologist", "admin"]))
):
    query = db.query(Report, Study, Patient, User).join(
        Study, Report.study_id == Study.id
    ).join(
        Patient, Report.patient_id == Patient.id
    ).outerjoin(
        User, Report.radiologist_id == User.id
    ).filter(
        Report.patient_id == patient_id
    ).order_by(Study.study_date.desc())
    
    results = query.all()
    
    response = []
    for report, study, patient, radiologist in results:
        # Find acquisitions for this study to get image paths
        from app.db.models import Acquisition
        acqs = db.query(Acquisition).filter(Acquisition.study_id == study.id).all()
        img_paths = {"l_cc": None, "l_mlo": None, "r_cc": None, "r_mlo": None}
        for acq in acqs:
            lat = acq.laterality.lower()
            vtype = acq.view_type.lower()
            if lat == "izquierdo":
                if vtype == "cc": img_paths["l_cc"] = acq.image_path
                elif vtype == "mlo": img_paths["l_mlo"] = acq.image_path
            elif lat == "derecho":
                if vtype == "cc": img_paths["r_cc"] = acq.image_path
                elif vtype == "mlo": img_paths["r_mlo"] = acq.image_path

        item = {
            "id": report.id,
            "report_code": report.report_code,
            "study_id": report.study_id,
            "patient_id": report.patient_id,
            "report_date": report.report_date,
            "birads": report.birads,
            "laterality": report.laterality,
            "diagnosis": report.diagnosis,
            "status": report.status,
            "ai_confidence": report.ai_confidence,
            "findings": report.findings,
            "recommendation": report.recommendation,
            "radiologist_id": report.radiologist_id,
            "created_at": report.created_at,
            "updated_at": report.updated_at,
            "patient_name": patient.full_name,
            "patient_code": patient.patient_code,
            "radiologist_name": radiologist.full_name if radiologist else None,
            "study_date": study.study_date,
            "image_l_cc": img_paths["l_cc"],
            "image_l_mlo": img_paths["l_mlo"],
            "image_r_cc": img_paths["r_cc"],
            "image_r_mlo": img_paths["r_mlo"]
        }
        response.append(item)
        
    return response
