import os
from sqlalchemy.orm import Session
from app.db.database import SessionLocal
from app.db.models import Acquisition, Prediction
from app.core.config import DATA_DIR, UPLOAD_DIR, ANALYSIS_DIR

def migrate_paths():
    db = SessionLocal()
    print("Iniciando migración de rutas en la base de datos...")
    
    # OLD root for detection
    OLD_BASE = r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\backend_api\app\uploads"
    
    # 1. Update Acquisitions
    acqs = db.query(Acquisition).all()
    for acq in acqs:
        if acq.image_path and OLD_BASE in acq.image_path:
            filename = os.path.basename(acq.image_path)
            new_path = os.path.join(UPLOAD_DIR, filename)
            print(f"  Acquisition {acq.id}: {acq.image_path} -> {new_path}")
            acq.image_path = new_path
            
    # 2. Update Predictions (if any have absolute paths or need realignment)
    preds = db.query(Prediction).all()
    for pred in preds:
        # For relative paths like 'analysis/1.png', no change needed if served via StaticFiles
        # but if they were absolute, we update them.
        pass

    db.commit()
    db.close()
    print("Migración completada.")

if __name__ == "__main__":
    migrate_paths()
