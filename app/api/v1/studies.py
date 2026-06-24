import os
import shutil
from datetime import date as date_type
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.db.database import get_db
from app.db.models import Study, Patient, User, Acquisition, Prediction, Detection, Report
from app.schemas.study import WorklistResponse, QualityReviewRequest
from app.api.dependencies import require_role

router = APIRouter(prefix="/studies", tags=["Studies"])


def _build_study_item(study, patient, report, radiologist, db: Session) -> dict:
    """Build a unified study dict with patient, report, and image data.

    Image priority: processed PNG from predictions (AI output) → raw DICOM from
    acquisitions (technologist upload). This ensures images are always visible even
    for studies that haven't been processed by the AI yet.
    """
    # 1) Try processed PNG from predictions (AI result)
    preds = db.query(Prediction).filter(Prediction.study_id == study.id).all()
    img = {"l_cc": None, "l_mlo": None, "r_cc": None, "r_mlo": None}
    for pred in preds:
        lat = (pred.laterality or "").lower()
        if lat in ("izquierdo", "left"):
            img["l_cc"]  = pred.processed_image_cc
            img["l_mlo"] = pred.processed_image_mlo
        elif lat in ("derecho", "right"):
            img["r_cc"]  = pred.processed_image_cc
            img["r_mlo"] = pred.processed_image_mlo

    # 2) Fallback to raw DICOM from acquisitions (technologist upload)
    if not any(img.values()):
        acqs = db.query(Acquisition).filter(Acquisition.study_id == study.id).all()
        for acq in acqs:
            lat   = (acq.laterality or "").lower()
            vtype = (acq.view_type  or "").lower()
            if lat == "izquierdo":
                if vtype == "cc"  and not img["l_cc"]:  img["l_cc"]  = acq.image_path
                if vtype == "mlo" and not img["l_mlo"]: img["l_mlo"] = acq.image_path
            elif lat == "derecho":
                if vtype == "cc"  and not img["r_cc"]:  img["r_cc"]  = acq.image_path
                if vtype == "mlo" and not img["r_mlo"]: img["r_mlo"] = acq.image_path

    return {
        "study_id":       study.id,
        "study_code":     study.study_code,
        "study_date":     study.study_date,
        "status":         study.status,
        "laterality":     study.laterality,
        "predicted_class": study.predicted_class,
        "patient_db_id":  patient.id,
        "patient_code":   patient.patient_code,
        "patient_name":   patient.full_name,
        "patient_dni":    patient.dni,
        "patient_age":    patient.age,
        "report_code":    report.report_code     if report else None,
        "birads":         report.birads          if report else None,
        "diagnosis":      report.diagnosis       if report else None,
        "report_status":  report.status          if report else None,
        "radiologist_name": radiologist.full_name if radiologist else None,
        "ai_confidence":  float(report.ai_confidence) if report and report.ai_confidence else None,
        "findings":       report.findings        if report else None,
        "recommendation": report.recommendation  if report else None,
        "image_l_cc":  img["l_cc"],
        "image_l_mlo": img["l_mlo"],
        "image_r_cc":  img["r_cc"],
        "image_r_mlo": img["r_mlo"],
    }


@router.get("/oncologist-view")
def get_oncologist_studies(
    search:    Optional[str]       = Query(None),
    status:    Optional[str]       = Query(None),
    diagnosis: Optional[str]       = Query(None),
    dni:       Optional[str]       = Query(None),
    study_code: Optional[str]      = Query(None),
    date_from: Optional[date_type] = Query(None),
    date_to:   Optional[date_type] = Query(None),
    page:      int                 = Query(1, ge=1),
    page_size: int                 = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["oncologist", "admin"]))
):
    """Paginated study history for the oncologist view with combined filters."""
    q = (
        db.query(Study, Patient, Report, User)
        .join(Patient, Study.patient_id == Patient.id)
        .outerjoin(Report, Report.study_id == Study.id)
        .outerjoin(User, Report.radiologist_id == User.id)
    )

    if search:
        term = f"%{search}%"
        q = q.filter(or_(
            Patient.full_name.ilike(term),
            Patient.dni.ilike(term),
            Patient.patient_code.ilike(term),
            Study.study_code.ilike(term),
        ))
    if status and status != "all":
        q = q.filter(Study.status == status)
    if diagnosis:
        q = q.filter(Report.diagnosis == diagnosis)
    if dni:
        q = q.filter(Patient.dni.ilike(f"%{dni}%"))
    if study_code:
        q = q.filter(Study.study_code.ilike(f"%{study_code}%"))
    if date_from:
        q = q.filter(Study.study_date >= date_from)
    if date_to:
        q = q.filter(Study.study_date <= date_to)

    total   = q.count()
    offset  = (page - 1) * page_size
    results = q.order_by(Study.study_date.desc()).offset(offset).limit(page_size).all()

    items = [_build_study_item(s, p, r, u, db) for s, p, r, u in results]
    return {
        "items":     items,
        "total":     total,
        "page":      page,
        "page_size": page_size,
        "pages":     max(1, (total + page_size - 1) // page_size),
    }


@router.get("/patient-history/{patient_id}")
def get_patient_study_history(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["oncologist", "admin"]))
):
    """All studies for a patient, newest first, with full report + image data."""
    results = (
        db.query(Study, Patient, Report, User)
        .join(Patient, Study.patient_id == Patient.id)
        .outerjoin(Report, Report.study_id == Study.id)
        .outerjoin(User, Report.radiologist_id == User.id)
        .filter(Study.patient_id == patient_id)
        .order_by(Study.study_date.desc())
        .all()
    )
    return [_build_study_item(s, p, r, u, db) for s, p, r, u in results]


@router.get("/", response_model=list[WorklistResponse])
def get_worklist(
    status_filter: str = Query(None, description="Filtro por estado (ej. pending, accepted)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["radiologist", "admin"]))
):
    query = db.query(Study, Patient).join(Patient, Study.patient_id == Patient.id)
    
    if status_filter and status_filter != "all":
        query = query.filter(Study.status == status_filter)
        
    if current_user.role == "radiologist":
        from sqlalchemy import or_
        query = query.filter(or_(Study.radiologist_id == current_user.id, Study.radiologist_id == None))
    
    results = query.order_by(Study.created_at.desc()).all()
    
    response = []
    for study, patient in results:
        # Find all acquisitions for this study
        acquisitions = db.query(Acquisition).filter(Acquisition.study_id == study.id).all()
        
        img_paths = {"l_cc": None, "l_mlo": None, "r_cc": None, "r_mlo": None}
        acq_ids   = {"l_cc": None, "l_mlo": None, "r_cc": None, "r_mlo": None}

        for acq in acquisitions:
            lat   = acq.laterality.lower()
            vtype = acq.view_type.lower()
            if lat == "izquierdo":
                if vtype == "cc":
                    img_paths["l_cc"] = acq.image_path; acq_ids["l_cc"] = acq.id
                elif vtype == "mlo":
                    img_paths["l_mlo"] = acq.image_path; acq_ids["l_mlo"] = acq.id
            elif lat == "derecho":
                if vtype == "cc":
                    img_paths["r_cc"] = acq.image_path; acq_ids["r_cc"] = acq.id
                elif vtype == "mlo":
                    img_paths["r_mlo"] = acq.image_path; acq_ids["r_mlo"] = acq.id

        item = {
            "id": study.id,
            "study_code": study.study_code,
            "patient_id": study.patient_id,
            "study_date": study.study_date,
            "laterality": study.laterality,
            "num_images": study.num_images,
            "status": study.status,
            "predicted_class": study.predicted_class,
            "radiologist_id": study.radiologist_id,
            "created_at": study.created_at,
            "updated_at": study.updated_at,
            "patient_code": patient.patient_code,
            "patient_name": patient.full_name,
            "image_cc":    img_paths["l_cc"] or img_paths["r_cc"],
            "image_mlo":   img_paths["l_mlo"] or img_paths["r_mlo"],
            "image_l_cc":  img_paths["l_cc"],
            "image_l_mlo": img_paths["l_mlo"],
            "image_r_cc":  img_paths["r_cc"],
            "image_r_mlo": img_paths["r_mlo"],
            "acq_id_l_cc":  acq_ids["l_cc"],
            "acq_id_l_mlo": acq_ids["l_mlo"],
            "acq_id_r_cc":  acq_ids["r_cc"],
            "acq_id_r_mlo": acq_ids["r_mlo"],
        }
        response.append(item)
        
    return response

from app.schemas.study import FeedbackRequest

@router.post("/{study_id}/feedback")
def submit_feedback(
    study_id: int,
    request: FeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["radiologist", "admin"]))
):
    from app.db.models import Prediction, Detection
    
    try:
        study = db.query(Study).filter(Study.id == study_id).first()
        if not study:
            raise HTTPException(status_code=404, detail="Estudio no encontrado")
            
        if request.new_status not in ["accepted", "corrected", "rejected"]:
            raise HTTPException(status_code=400, detail="Estado inválido")
            
        study.status = request.new_status
        if request.adjusted_class:
            study.predicted_class = request.adjusted_class
        
        # Register radiologist who did it
        if current_user.role == "radiologist":
            study.radiologist_id = current_user.id
        
        # SI HAY PREDICCIONES EN EL REQUEST, GUARDARLAS
        if request.predictions:
            # Borramos cualquier intento anterior (cascada borrará detecciones)
            db.query(Prediction).filter(Prediction.study_id == study_id).delete(synchronize_session=False)
            
            # Determinar la clase global (la más severa) para actualizar el estudio
            global_class = "normal"
            severity = {"normal": 0, "benign": 1, "malignant": 2}
            
            from app.core.config import DATA_DIR

            def finalize_path(p):
                if not p: return p
                # Buscar 'temp' independientemente de los slashes
                if "temp" in p.lower():
                    # Reemplazar 'temp' por 'analysis' de forma robusta
                    new_p = p.replace("/temp/", "/analysis/").replace("\\temp\\", "\\analysis\\")
                    # Caso borde: si no tiene slashes alrededor
                    if new_p == p:
                        new_p = p.replace("temp", "analysis")
                        
                    abs_old = os.path.join(DATA_DIR, p.replace("/", "\\"))
                    abs_new = os.path.join(DATA_DIR, new_p.replace("/", "\\"))
                    
                    if os.path.exists(abs_old):
                        os.makedirs(os.path.dirname(abs_new), exist_ok=True)
                        try:
                            # Si ya existe el destino, borrarlo para evitar error de 'ya existe'
                            if os.path.exists(abs_new): os.remove(abs_new)
                            shutil.move(abs_old, abs_new)
                        except Exception as move_err:
                            print(f"[BACKEND WARNING] Could not move {abs_old} to {abs_new}: {move_err}")
                    return new_p.replace("\\", "/")
                return p.replace("\\", "/")

            for p_schema in request.predictions:
                # Actualizar clase global si esta es más severa
                if severity.get(p_schema.predicted_class.lower(), 0) > severity.get(global_class, 0):
                    global_class = p_schema.predicted_class.lower()

                mask_mlo = finalize_path(p_schema.mask_path_mlo)
                mask_cc = finalize_path(p_schema.mask_path_cc)
                proc_mlo = finalize_path(p_schema.processed_image_mlo)
                proc_cc = finalize_path(p_schema.processed_image_cc)

                prediction = Prediction(
                    study_id=study.id,
                    laterality=p_schema.laterality,
                    predicted_class=p_schema.predicted_class,
                    prob_normal=round(p_schema.prob_normal, 4),
                    prob_benign=round(p_schema.prob_benign, 4),
                    prob_malignant=round(p_schema.prob_malignant, 4),
                    mask_path_mlo=mask_mlo,
                    mask_path_cc=mask_cc,
                    processed_image_mlo=proc_mlo,
                    processed_image_cc=proc_cc,
                    model_version=p_schema.model_version,
                    inference_ms=p_schema.inference_ms
                )
                
                for d_schema in p_schema.detections:
                    detection = Detection(
                        view_type=d_schema.view_type,
                        cls=d_schema.cls,
                        confidence=d_schema.confidence,
                        bbox_x=d_schema.bbox[0],
                        bbox_y=d_schema.bbox[1],
                        bbox_w=d_schema.bbox[2],
                        bbox_h=d_schema.bbox[3]
                    )
                    prediction.detections.append(detection)
                
                db.add(prediction)
            
            # Actualizar la clase predicha en el estudio para que se vea en el worklist
            study.predicted_class = global_class
            
            # Limpiar carpeta temp después de mover o si se rechaza
            temp_dir = os.path.join(DATA_DIR, "uploads", "patients", f"patient_{study.patient_id}", "studies", f"study_{study.id}", "temp")
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)

        # ── Auto-create / update report when radiologist accepts or corrects ──
        if request.new_status in ("accepted", "corrected"):
            import datetime, random, string
            from app.db.models import Report

            diag_class = (request.adjusted_class or study.predicted_class or "normal").lower()

            _birads = {"normal": "1", "benign": "3", "malignant": "5"}
            _findings = {
                "normal":    "Estudio mamografico sin hallazgos patologicos. Estructura glandular normal bilateralmente.",
                "benign":    "Se observan hallazgos mamograficos de aspecto benigno. Sin evidencia de malignidad.",
                "malignant": "Se identifican hallazgos mamograficos altamente sospechosos de malignidad.",
            }
            _recommendation = {
                "normal":    "Control mamografico anual recomendado.",
                "benign":    "Seguimiento mamografico en 6 meses. Control clinico.",
                "malignant": "Evaluacion multidisciplinaria urgente. Derivacion a oncologia clinica.",
            }

            # Get max AI confidence from stored predictions
            preds = db.query(Prediction).filter(Prediction.study_id == study_id).all()
            ai_conf = None
            if preds:
                prob_attr = {"malignant": "prob_malignant", "benign": "prob_benign", "normal": "prob_normal"}
                attr = prob_attr.get(diag_class, "prob_normal")
                ai_conf = max(float(getattr(p, attr)) for p in preds)

            existing = db.query(Report).filter(Report.study_id == study_id).first()
            if existing:
                existing.status       = request.new_status
                existing.diagnosis    = diag_class
                existing.birads       = _birads.get(diag_class, "0")
                existing.radiologist_id = current_user.id
                existing.report_date  = datetime.date.today()
                if ai_conf is not None:
                    existing.ai_confidence = round(ai_conf, 4)
            else:
                suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
                report_code = f"INF-{datetime.date.today().year}-{suffix}"
                report = Report(
                    report_code    = report_code,
                    study_id       = study_id,
                    patient_id     = study.patient_id,
                    radiologist_id = current_user.id,
                    report_date    = datetime.date.today(),
                    birads         = _birads.get(diag_class, "0"),
                    laterality     = study.laterality,
                    diagnosis      = diag_class,
                    status         = request.new_status,
                    ai_confidence  = round(ai_conf, 4) if ai_conf is not None else None,
                    findings       = _findings.get(diag_class, "Sin hallazgos."),
                    recommendation = _recommendation.get(diag_class, "Control periodico."),
                )
                db.add(report)

        db.commit()
        db.refresh(study)
        return {"message": "Feedback y resultados guardados exitosamente", "study_status": study.status}
    except Exception as e:
        import traceback
        print(f"[BACKEND ERROR] Error in submit_feedback: {e}")
        print(traceback.format_exc())
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/{study_id}/analyze")
def analyze_study(
    study_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["technologist", "radiologist", "admin"]))
):
    from app.services.analysis import run_study_analysis
    
    try:
        study = db.query(Study).filter(Study.id == study_id).first()
        if not study:
            raise HTTPException(status_code=404, detail="Estudio no encontrado")
            
        results = run_study_analysis(db, study_id)
        if results is None:
            raise HTTPException(status_code=500, detail="Error durante el análisis")
            
        # GUARDAR RESULTADOS EN LA BD INMEDIATAMENTE
        # Borrar predicciones anteriores si existen (por re-análisis)
        db.query(Prediction).filter(Prediction.study_id == study_id).delete(synchronize_session=False)
        
        overall_class = "normal"
        severity = {"normal": 0, "benign": 1, "malignant": 2}
        
        preds_json = []
        for pred in results:
            # Determinar clase global
            if severity.get(pred.predicted_class, 0) > severity.get(overall_class, 0):
                overall_class = pred.predicted_class
                
            db.add(pred)
            
            # Serializar para respuesta inmediata
            p_dict = {
                "laterality": pred.laterality,
                "predicted_class": pred.predicted_class,
                "prob_malignant": float(pred.prob_malignant),
                "prob_benign": float(pred.prob_benign),
                "prob_normal": float(pred.prob_normal),
                "mask_path_mlo": pred.mask_path_mlo,
                "mask_path_cc": pred.mask_path_cc,
                "gradcam_path_mlo": getattr(pred, 'gradcam_path_mlo', None),
                "gradcam_path_cc":  getattr(pred, 'gradcam_path_cc',  None),
                "processed_image_mlo": pred.processed_image_mlo,
                "processed_image_cc": pred.processed_image_cc,
                "model_version": pred.model_version,
                "inference_ms": pred.inference_ms,
                "detections": []
            }
            for det in pred.detections:
                p_dict["detections"].append({
                    "view_type": det.view_type,
                    "cls": det.cls,
                    "confidence": float(det.confidence),
                    "bbox": [det.bbox_x, det.bbox_y, det.bbox_w, det.bbox_h]
                })
            preds_json.append(p_dict)

        # El diagnóstico IA y el estado NO se modifican hasta que el radiólogo valide
        # explícitamente con Aceptar / Corregir / Rechazar.
        # study.status y study.predicted_class se mantienen sin cambios.
        db.commit()
        db.refresh(study)

        print(f"[BACKEND DEBUG] Analysis persisted for study {study_id}. Results: {len(preds_json)}")
        return {
            "message": "Análisis completado y guardado",
            "results": preds_json,
            "predicted_class": overall_class,   # solo para mostrar en sesión, no guardado en Study
            "study_status": study.status
        }
    except Exception as e:
        import traceback
        print(f"[BACKEND ERROR] Error in analyze_study: {e}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{study_id}/predictions")
def get_study_predictions(
    study_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["technologist", "radiologist", "admin", "oncologist"]))
):
    from app.db.models import Prediction, Detection
    
    predictions = db.query(Prediction).filter(Prediction.study_id == study_id).all()
    
    result = []
    for pred in predictions:
        p_dict = {
            "laterality": pred.laterality or "unknown",
            "predicted_class": pred.predicted_class or "normal",
            "prob_malignant": float(pred.prob_malignant or 0.0),
            "prob_benign": float(pred.prob_benign or 0.0),
            "prob_normal": float(pred.prob_normal or 0.0),
            "mask_path_mlo": pred.mask_path_mlo,
            "mask_path_cc": pred.mask_path_cc,
            "processed_image_mlo": pred.processed_image_mlo,
            "processed_image_cc": pred.processed_image_cc,
            "model_version": pred.model_version or "v1",
            "inference_ms": pred.inference_ms or 0,
            "detections": []
        }
        
        if pred.detections:
            for det in pred.detections:
                p_dict["detections"].append({
                    "view_type": det.view_type or "cc",
                    "cls": det.cls or "mass",
                    "confidence": float(det.confidence or 0.0),
                    "bbox": [det.bbox_x or 0, det.bbox_y or 0, det.bbox_w or 0, det.bbox_h or 0]
                })
            
        result.append(p_dict)

    return result


@router.post("/{study_id}/quality-review")
def quality_review(
    study_id: int,
    body: QualityReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["radiologist", "admin"]))
):
    study = db.query(Study).filter(Study.id == study_id).first()
    if not study:
        raise HTTPException(status_code=404, detail="Estudio no encontrado")

    reviewed_ids = {r.acquisition_id for r in body.reviews}
    any_rejected = False

    for review in body.reviews:
        acq = db.query(Acquisition).filter(
            Acquisition.id == review.acquisition_id,
            Acquisition.study_id == study_id
        ).first()
        if not acq:
            raise HTTPException(
                status_code=404,
                detail=f"Adquisición {review.acquisition_id} no encontrada en el estudio"
            )
        if review.status not in ("approved", "rejected"):
            raise HTTPException(status_code=422, detail="Estado debe ser 'approved' o 'rejected'")
        acq.status = review.status
        if review.status == "rejected":
            any_rejected = True

    # Si hay rechazo, marcar adquisiciones no revisadas también como rechazadas
    if any_rejected:
        all_acqs = db.query(Acquisition).filter(Acquisition.study_id == study_id).all()
        for acq in all_acqs:
            if acq.id not in reviewed_ids:
                acq.status = "rejected"
        study.status = "quality_rejected"
        new_status = "quality_rejected"
        msg = "Estudio rechazado por control de calidad. No se realizará análisis IA."
    else:
        study.status = "pending_analysis"
        new_status = "pending_analysis"
        msg = "Control de calidad aprobado. Estudio listo para análisis IA."

    study.radiologist_id = current_user.id
    db.commit()

    return {"study_status": new_status, "message": msg}
