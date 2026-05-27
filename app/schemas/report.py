from pydantic import BaseModel
from typing import Optional
from datetime import date, datetime
from app.schemas.study import StudyResponse
from app.schemas.user import UserResponse

class ReportBase(BaseModel):
    report_code: str
    study_id: int
    patient_id: int
    report_date: Optional[date] = None
    birads: Optional[str] = None
    laterality: Optional[str] = None
    diagnosis: Optional[str] = None
    status: str
    ai_confidence: Optional[float] = None
    findings: Optional[str] = None
    recommendation: Optional[str] = None

class ReportCreate(BaseModel):
    study_id: int
    patient_id: int
    birads: str
    diagnosis: str
    findings: str
    recommendation: str

class ReportResponse(ReportBase):
    id: int
    radiologist_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class ReportHistoryItem(ReportResponse):
    patient_name: str
    patient_code: str
    radiologist_name: Optional[str] = None
    study_date: date
    image_l_cc: Optional[str] = None
    image_l_mlo: Optional[str] = None
    image_r_cc: Optional[str] = None
    image_r_mlo: Optional[str] = None
