import os
import uuid
import cv2
import numpy as np
import shutil
from sqlalchemy.orm import Session
from app.db.models import Study, Acquisition, Prediction, Detection
from app.core.ml import ml_manager
import time
import logging

logger = logging.getLogger(__name__)

from app.core.config import DATA_DIR, UPLOAD_DIR, ANALYSIS_DIR

def run_study_analysis(db: Session, study_id: int):
    study = db.query(Study).filter(Study.id == study_id).first()
    if not study:
        logger.error(f"Study {study_id} not found")
        return None

    acquisitions = db.query(Acquisition).filter(Acquisition.study_id == study_id).all()
    
    # No borramos ni guardamos nada en la BD aún. 
    # Solo leemos lo necesario para el procesamiento.
    
    # Rutas base jerárquicas: uploads/patients/patient_<id>/studies/study_<id>/analysis/
    patient_id = study.patient_id
    # Usar carpeta 'temp' para vista previa (solicitud del usuario: solo guardar en 'analysis' al aceptar)
    rel_base_dir = os.path.join("uploads", "patients", f"patient_{patient_id}", "studies", f"study_{study.id}", "temp")
    abs_base_dir = os.path.join(DATA_DIR, rel_base_dir)
    
    # Limpiar carpeta temp si existe
    if os.path.exists(abs_base_dir):
        shutil.rmtree(abs_base_dir)
    os.makedirs(abs_base_dir, exist_ok=True)
    
    # Group acquisitions by laterality
    sides = {"izquierdo": {"mlo": None, "cc": None}, "derecho": {"mlo": None, "cc": None}}
    
    for acq in acquisitions:
        lat = acq.laterality.strip().lower()
        vtype = acq.view_type.strip().lower()
        if lat in sides and vtype in sides[lat]:
            # Reconstruir ruta absoluta si es relativa
            path = acq.image_path
            if not os.path.isabs(path):
                path = os.path.join(DATA_DIR, path)
            sides[lat][vtype] = path
            logger.info(f"Found acquisition: '{lat}' '{vtype}' -> {path}")
        else:
            logger.warning(f"Ignored acquisition: lat='{lat}', vtype='{vtype}'")

    results = []
    overall_status = "benign"

    for side, views in sides.items():
        if not views["mlo"] and not views["cc"]:
            continue
            
        logger.info(f"Running analysis for study {study_id}, side {side}")
        start_time = time.time()
        
        # Pipeline expects 'L' or 'R'
        lat_code = 'L' if side == "izquierdo" else 'R'
        
        try:
            # Run pipeline
            res = ml_manager.pipeline.run(
                mlo_path=views["mlo"],
                cc_path=views["cc"],
                lateral=lat_code
            )
            
            inference_ms = int((time.time() - start_time) * 1000)
            
            # Save processed images and masks
            prediction = Prediction(
                study_id=study.id,
                laterality=side,
                predicted_class=res["fused_label"].lower(),
                prob_malignant=res["fused_prob"],
                prob_benign=1.0 - res["fused_prob"],
                prob_normal=0.0,  # Asegurar que no sea None
                inference_ms=inference_ms,
                model_version="mammo-pipeline-v1.0"
            )
            
            # Save view-specific data
            for v in ["mlo", "cc"]:
                if res[v]:
                    # Formato: <lado>_<vista>_img.png / <lado>_<vista>_mask.png
                    img_rel = os.path.join(rel_base_dir, f"{side}_{v}_img.png").replace("\\", "/")
                    mask_rel = os.path.join(rel_base_dir, f"{side}_{v}_mask.png").replace("\\", "/")
                    
                    # Guardar físicamente en C:\CAD_INEN_DATA\uploads\analysis\<patient_id>\<study_id>\
                    # Guardar imagen procesada (BGR)
                    cv2.imwrite(os.path.join(DATA_DIR, img_rel), res[v]["image"])
                    
                    # Convertir máscara grayscale a Verde Transparente (RGBA) para el visor
                    mask_data = res[v]["mask"]
                    h, w = mask_data.shape
                    mask_rgba = np.zeros((h, w, 4), dtype=np.uint8)
                    mask_rgba[mask_data > 0] = [0, 255, 0, 255] # Verde opaco (el visor maneja la transparencia global)
                    cv2.imwrite(os.path.join(DATA_DIR, mask_rel), mask_rgba)

                    if v == "mlo":
                        prediction.processed_image_mlo = img_rel
                        prediction.mask_path_mlo = mask_rel
                    else:
                        prediction.processed_image_cc = img_rel
                        prediction.mask_path_cc = mask_rel

                    # Guardar Grad-CAM (atributo transiente, no columna BD)
                    gradcam_data = res[v].get("gradcam")
                    if gradcam_data is not None and gradcam_data.max() > 0:
                        gradcam_rel = os.path.join(rel_base_dir, f"{side}_{v}_gradcam.png").replace("\\", "/")
                        cv2.imwrite(os.path.join(DATA_DIR, gradcam_rel), gradcam_data)
                        if v == "mlo":
                            prediction.gradcam_path_mlo = gradcam_rel
                        else:
                            prediction.gradcam_path_cc = gradcam_rel

                    # Guardar detecciones en memoria
                    for box in res[v]["boxes"]:
                        bx1, by1, bx2, by2 = [int(val) for val in box["xyxy"]]
                        detection = Detection(
                            view_type=v,
                            cls=box["cls"],
                            confidence=float(box["conf"]),
                            bbox_x=bx1,
                            bbox_y=by1,
                            bbox_w=bx2 - bx1,
                            bbox_h=by2 - by1
                        )
                        prediction.detections.append(detection)
            
            # db.add(prediction) # NO AGREGAR A LA BD AÚN
            results.append(prediction)
            
            if res["fused_label"].upper() == "MALIGNANT":
                overall_status = "malignant"
                
        except Exception as e:
            import traceback
            logger.error(f"Error analyzing side {side} for study {study_id}: {e}")
            logger.error(traceback.format_exc())
            continue

    # NO ACTUALIZAR EL ESTADO DEL ESTUDIO AQUÍ
    # study.status = "analyzed"
    # study.predicted_class = overall_status
    # db.commit()
    
    return results
