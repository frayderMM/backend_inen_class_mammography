import os
import uuid
import shutil
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import Acquisition, User, Patient, Study
from app.schemas.acquisition import AcquisitionResponse
from app.api.dependencies import require_role

router = APIRouter(prefix="/acquisitions", tags=["Acquisitions"])

from app.core.config import UPLOAD_DIR
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/", response_model=dict)
async def create_acquisition(
    patient_name: str = Form(...),
    patient_age: int = Form(None),
    patient_dni: str = Form(None),
    patient_document_type: str = Form("DNI"),
    patient_gender: str = Form("Femenino"),
    patient_phone: str = Form(None),
    patient_address: str = Form(None),
    notes: str = Form(None),
    file_l_cc: UploadFile = File(None),
    file_l_mlo: UploadFile = File(None),
    file_r_cc: UploadFile = File(None),
    file_r_mlo: UploadFile = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["technologist", "admin"]))
):
    all_files = [
        (file_l_cc, "izquierdo", "cc"),
        (file_l_mlo, "izquierdo", "mlo"),
        (file_r_cc, "derecho", "cc"),
        (file_r_mlo, "derecho", "mlo"),
    ]
    
    uploaded_files = [(f, lat, v) for f, lat, v in all_files if f]
    
    if not uploaded_files:
        raise HTTPException(status_code=400, detail="Debe subir al menos una imagen")
        
    # Determine study laterality
    has_left = any(lat == "izquierdo" for _, lat, _ in uploaded_files)
    has_right = any(lat == "derecho" for _, lat, _ in uploaded_files)
    study_lat = "bilateral" if (has_left and has_right) else "izquierdo" if has_left else "derecho"

    # 1. Find or create patient
    patient = None
    if patient_dni:
        patient = db.query(Patient).filter(Patient.dni == patient_dni).first()
    
    if not patient:
        patient = db.query(Patient).filter(Patient.full_name.ilike(patient_name)).first()
        
    if not patient:
        patient_code = f"P-{uuid.uuid4().hex[:5].upper()}"
        dni = patient_dni if patient_dni else str(uuid.uuid4().int)[:8]
        patient = Patient(
            dni=dni,
            document_type=patient_document_type,
            patient_code=patient_code,
            full_name=patient_name,
            age=patient_age,
            gender=patient_gender,
            phone=patient_phone,
            address=patient_address
        )
        db.add(patient)
        db.commit()
        db.refresh(patient)
    else:
        # Update existing patient info if provided
        if patient_name and patient.full_name != patient_name:
            patient.full_name = patient_name
        if patient_age: patient.age = patient_age
        if patient_phone: patient.phone = patient_phone
        if patient_address: patient.address = patient_address
        db.commit()

    # 2. Create the Study record
    from datetime import date
    study = Study(
        study_code=f"STD-{uuid.uuid4().hex[:8].upper()}",
        patient_id=patient.id,
        study_date=date.today(),
        laterality=study_lat,
        num_images=len(uploaded_files),
        status="pending"
    )
    db.add(study)
    db.commit()
    db.refresh(study)

    # 3. Process and save each file in hierarchical structure
    # Formato: uploads/patients/patient_<id>/studies/study_<id>/raw/<filename>
    rel_study_dir = os.path.join("uploads", "patients", f"patient_{patient.id}", "studies", f"study_{study.id}", "raw")
    from app.core.config import DATA_DIR
    abs_study_dir = os.path.join(DATA_DIR, rel_study_dir)
    os.makedirs(abs_study_dir, exist_ok=True)

    acquisitions = []
    for file, lat, vtype in uploaded_files:
        file_ext = os.path.splitext(file.filename)[1]
        unique_filename = f"{uuid.uuid4().hex}{file_ext}"
        
        # Ruta relativa para la BD (ej: uploads/patients/...)
        rel_file_path = os.path.join(rel_study_dir, unique_filename).replace("\\", "/")
        abs_file_path = os.path.join(DATA_DIR, rel_file_path)
        
        with open(abs_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        db_acquisition = Acquisition(
            acquisition_code=f"ACQ-{uuid.uuid4().hex[:8].upper()}",
            patient_name=patient_name,
            patient_age=patient_age,
            patient_id=patient.id,
            study_id=study.id,
            laterality=lat,
            view_type=vtype,
            notes=notes,
            image_path=rel_file_path,
            technologist_id=current_user.id
        )
        db.add(db_acquisition)
        acquisitions.append(db_acquisition)

    db.commit()
    
    return {"message": "Registro exitoso", "study_id": study.id, "images_count": len(acquisitions)}

@router.get("/history")
def get_acquisitions_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["technologist", "admin"]))
):
    query = db.query(Acquisition, Study).outerjoin(Study, Acquisition.study_id == Study.id)
    if current_user.role == "technologist":
        query = query.filter(Acquisition.technologist_id == current_user.id)

    rows = query.order_by(Acquisition.created_at.desc()).all()
    result = []
    for acq, study in rows:
        result.append({
            "id": acq.id,
            "acquisition_code": acq.acquisition_code,
            "patient_name": acq.patient_name,
            "patient_age": acq.patient_age,
            "patient_id": acq.patient_id,
            "technologist_id": acq.technologist_id,
            "study_id": acq.study_id,
            "laterality": acq.laterality,
            "view_type": acq.view_type,
            "notes": acq.notes,
            "image_path": acq.image_path,
            "status": acq.status,
            "study_status": study.status if study else None,
            "study_date": acq.study_date,
            "created_at": acq.created_at,
            "updated_at": acq.updated_at,
        })
    return result
