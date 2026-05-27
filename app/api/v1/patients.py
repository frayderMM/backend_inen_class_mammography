from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import Patient, User
from app.schemas.patient import PatientResponse
from app.api.dependencies import require_role

router = APIRouter(prefix="/patients", tags=["Patients"])

@router.get("/search", response_model=PatientResponse)
def search_patient(
    field: str = Query(..., description="Campo de búsqueda: dni, full_name, o patient_code"),
    value: str = Query(..., description="Valor a buscar"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["oncologist", "admin"]))
):
    allowed_fields = {"dni", "full_name", "patient_code"}
    if field not in allowed_fields:
        raise HTTPException(status_code=400, detail=f"Campo no permitido: {field}")
        
    query = db.query(Patient)
    if field == "full_name":
        query = query.filter(Patient.full_name.ilike(f"%{value}%"))
    elif field == "dni":
        query = query.filter(Patient.dni == value)
    elif field == "patient_code":
        query = query.filter(Patient.patient_code == value)
        
    patient = query.first()
    if not patient:
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
        
    return patient
