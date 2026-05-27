import os
import shutil
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import Study, Patient, User, Acquisition, Prediction, Detection
from app.schemas.study import WorklistResponse
from app.api.dependencies import require_role

router = APIRouter(prefix="/studies", tags=["Studies"])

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
    
    print(f"[BACKEND DEBUG] Executing query: {query}")
    results = query.order_by(Study.created_at.desc()).all()
    print(f"[BACKEND DEBUG] Query returned {len(results)} results")
    
    response = []
    for study, patient in results:
        # Find all acquisitions for this study
        acquisitions = db.query(Acquisition).filter(Acquisition.study_id == study.id).all()
        
        img_paths = {
            "l_cc": None, "l_mlo": None, "r_cc": None, "r_mlo": None
        }
        
        for acq in acquisitions:
            lat = acq.laterality.lower()
            vtype = acq.view_type.lower()
            
            if lat == "izquierdo":
                if vtype == "cc": img_paths["l_cc"] = acq.image_path
                elif vtype == "mlo": img_paths["l_mlo"] = acq.image_path
            elif lat == "derecho":
                if vtype == "cc": img_paths["r_cc"] = acq.image_path
                elif vtype == "mlo": img_paths["r_mlo"] = acq.image_path
        
        print(f"[BACKEND DEBUG] Study {study.id} ({study.study_code}) found {len(acquisitions)} acquisitions.")
        print(f"[BACKEND DEBUG] Paths: {img_paths}")

        # Convert to dictionary or format suitable for Pydantic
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
            "image_cc": img_paths["l_cc"] or img_paths["r_cc"], # compatibility
            "image_mlo": img_paths["l_mlo"] or img_paths["r_mlo"], # compatibility
            "image_l_cc": img_paths["l_cc"],
            "image_l_mlo": img_paths["l_mlo"],
            "image_r_cc": img_paths["r_cc"],
            "image_r_mlo": img_paths["r_mlo"]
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
            print(f"[BACKEND DEBUG] Saving {len(request.predictions)} predictions for study {study_id}")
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

        # Actualizar estado del estudio
        study.status = "analyzed"
        study.predicted_class = overall_class
        
        db.commit()
        db.refresh(study)

        print(f"[BACKEND DEBUG] Analysis persisted for study {study_id}. Results: {len(preds_json)}")
        return {
            "message": "Análisis completado y guardado",
            "results": preds_json,
            "predicted_class": study.predicted_class,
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
