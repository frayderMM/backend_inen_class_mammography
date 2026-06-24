from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime

class StudyBase(BaseModel):
    study_code: str
    patient_id: int
    study_date: date
    laterality: str
    num_images: int
    status: str
    predicted_class: Optional[str] = None

class StudyCreate(StudyBase):
    pass

class StudyResponse(StudyBase):
    id: int
    radiologist_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class WorklistResponse(StudyResponse):
    patient_code: str
    patient_name: str
    image_cc: Optional[str] = None
    image_mlo: Optional[str] = None
    image_l_cc: Optional[str] = None
    image_l_mlo: Optional[str] = None
    image_r_cc: Optional[str] = None
    image_r_mlo: Optional[str] = None
    acq_id_l_cc: Optional[int] = None
    acq_id_l_mlo: Optional[int] = None
    acq_id_r_cc: Optional[int] = None
    acq_id_r_mlo: Optional[int] = None

class DetectionSchema(BaseModel):
    view_type: str
    cls: str
    confidence: float
    bbox: List[int] # [x, y, w, h]

class PredictionSchema(BaseModel):
    laterality: str
    predicted_class: str
    prob_normal: float
    prob_benign: float
    prob_malignant: float
    mask_path_mlo: Optional[str] = None
    mask_path_cc: Optional[str] = None
    processed_image_mlo: Optional[str] = None
    processed_image_cc: Optional[str] = None
    model_version: str
    inference_ms: int
    detections: List[DetectionSchema]

class FeedbackRequest(BaseModel):
    new_status: str
    adjusted_class: Optional[str] = None
    predictions: Optional[List[PredictionSchema]] = None

class QualityReviewItem(BaseModel):
    acquisition_id: int
    status: str  # "approved" or "rejected"
    notes: Optional[str] = None

class QualityReviewRequest(BaseModel):
    reviews: List[QualityReviewItem]
