from pydantic import BaseModel
from typing import Optional
from datetime import date, datetime

class AcquisitionBase(BaseModel):
    patient_name: str
    patient_age: Optional[int] = None
    laterality: str
    view_type: str
    notes: Optional[str] = None

class AcquisitionResponse(AcquisitionBase):
    id: int
    acquisition_code: str
    patient_id: Optional[int] = None
    technologist_id: Optional[int] = None
    study_id: Optional[int] = None
    study_date: date
    image_path: Optional[str] = None
    status: str
    study_status: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
