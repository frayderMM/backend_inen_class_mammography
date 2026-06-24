from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import Report, Study, Patient, User, Prediction
from app.schemas.report import ReportHistoryItem
from app.api.dependencies import require_role

router = APIRouter(prefix="/reports", tags=["Reports"])


def _prediction_data_from_study(study_id: int, db: Session) -> dict:
    """Return per-side prediction data: images, masks, class, probabilities, detections."""
    preds = db.query(Prediction).filter(Prediction.study_id == study_id).all()
    data = {
        "l_cc": None, "l_mlo": None, "r_cc": None, "r_mlo": None,
        "mask_l_cc": None, "mask_l_mlo": None, "mask_r_cc": None, "mask_r_mlo": None,
        "pred_class_l": None, "prob_normal_l": None, "prob_benign_l": None, "prob_malignant_l": None,
        "pred_class_r": None, "prob_normal_r": None, "prob_benign_r": None, "prob_malignant_r": None,
        "detections_l": [], "detections_r": [],
    }
    for pred in preds:
        lat = (pred.laterality or "").lower()
        if lat in ("izquierdo", "left"):
            s = "l"
        elif lat in ("derecho", "right"):
            s = "r"
        else:
            continue
        data[f"{s}_cc"]          = pred.processed_image_cc
        data[f"{s}_mlo"]         = pred.processed_image_mlo
        data[f"mask_{s}_cc"]     = pred.mask_path_cc
        data[f"mask_{s}_mlo"]    = pred.mask_path_mlo
        data[f"pred_class_{s}"]  = pred.predicted_class
        data[f"prob_normal_{s}"]    = float(pred.prob_normal or 0)
        data[f"prob_benign_{s}"]    = float(pred.prob_benign or 0)
        data[f"prob_malignant_{s}"] = float(pred.prob_malignant or 0)
        dets = []
        for det in pred.detections:
            dets.append({
                "view": det.view_type,
                "cls":  det.cls,
                "conf": float(det.confidence or 0),
                "x": det.bbox_x, "y": det.bbox_y,
                "w": det.bbox_w, "h": det.bbox_h,
            })
        data[f"detections_{s}"] = dets
    return data


def _build_report_item(report, study, patient, radiologist, db: Session) -> dict:
    pred = _prediction_data_from_study(study.id, db)
    return {
        "id":               report.id,
        "report_code":      report.report_code,
        "study_id":         report.study_id,
        "patient_id":       report.patient_id,
        "report_date":      report.report_date,
        "birads":           report.birads,
        "laterality":       report.laterality,
        "diagnosis":        report.diagnosis,
        "status":           report.status,
        "ai_confidence":    report.ai_confidence,
        "findings":         report.findings,
        "recommendation":   report.recommendation,
        "radiologist_id":   report.radiologist_id,
        "created_at":       report.created_at,
        "updated_at":       report.updated_at,
        "patient_name":     patient.full_name,
        "patient_code":     patient.patient_code,
        "radiologist_name": radiologist.full_name if radiologist else None,
        "study_date":       study.study_date,
        "image_l_cc":       pred["l_cc"],
        "image_l_mlo":      pred["l_mlo"],
        "image_r_cc":       pred["r_cc"],
        "image_r_mlo":      pred["r_mlo"],
        "mask_l_cc":        pred["mask_l_cc"],
        "mask_l_mlo":       pred["mask_l_mlo"],
        "mask_r_cc":        pred["mask_r_cc"],
        "mask_r_mlo":       pred["mask_r_mlo"],
        "pred_class_l":     pred["pred_class_l"],
        "prob_normal_l":    pred["prob_normal_l"],
        "prob_benign_l":    pred["prob_benign_l"],
        "prob_malignant_l": pred["prob_malignant_l"],
        "pred_class_r":     pred["pred_class_r"],
        "prob_normal_r":    pred["prob_normal_r"],
        "prob_benign_r":    pred["prob_benign_r"],
        "prob_malignant_r": pred["prob_malignant_r"],
        "detections_l":     pred["detections_l"],
        "detections_r":     pred["detections_r"],
    }


@router.get("/history", response_model=list[ReportHistoryItem])
def get_reports_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["oncologist", "admin"]))
):
    results = (
        db.query(Report, Study, Patient, User)
        .join(Study, Report.study_id == Study.id)
        .join(Patient, Report.patient_id == Patient.id)
        .outerjoin(User, Report.radiologist_id == User.id)
        .order_by(Study.study_date.desc())
        .all()
    )
    return [_build_report_item(r, s, p, u, db) for r, s, p, u in results]


@router.get("/patient/{patient_id}", response_model=list[ReportHistoryItem])
def get_patient_reports(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["oncologist", "admin"]))
):
    results = (
        db.query(Report, Study, Patient, User)
        .join(Study, Report.study_id == Study.id)
        .join(Patient, Report.patient_id == Patient.id)
        .outerjoin(User, Report.radiologist_id == User.id)
        .filter(Report.patient_id == patient_id)
        .order_by(Study.study_date.desc())
        .all()
    )
    return [_build_report_item(r, s, p, u, db) for r, s, p, u in results]
