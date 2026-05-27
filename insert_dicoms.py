import os
import sys
import uuid
import shutil
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.models import Acquisition, User
from datetime import datetime

SQLALCHEMY_DATABASE_URL = "postgresql+psycopg2://postgres:123456789@localhost:5432/db_cadinen"
engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

def insert_acquisition(file_path, patient_name):
    db = SessionLocal()
    
    # Get first user to act as technologist
    user = db.query(User).first()
    if not user:
        # Create dummy user if none exists
        from app.core.security import get_password_hash
        user = User(
            username="admin", 
            email="admin@admin.com", 
            hashed_password=get_password_hash("admin"), 
            full_name="Admin", 
            role="admin", 
            status="active"
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        
    file_ext = os.path.splitext(file_path)[1]
    unique_filename = f"{uuid.uuid4().hex}{file_ext}"
    dest_path = os.path.join(UPLOAD_DIR, unique_filename)
    
    shutil.copy(file_path, dest_path)
    
    acquisition_code = f"ACQ-{uuid.uuid4().hex[:8].upper()}"
    
    db_acquisition = Acquisition(
        acquisition_code=acquisition_code,
        patient_name=patient_name,
        patient_age=45,
        laterality="izquierdo",
        view_type="mlo",
        notes="Insertado vía script",
        image_path=dest_path,
        technologist_id=user.id,
        status="acquired"
    )
    
    db.add(db_acquisition)
    db.commit()
    db.close()
    print(f"Insertado {patient_name} -> {dest_path}")

if __name__ == "__main__":
    path1 = r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\proyecto - simulado\dataset\MLO\test\P_00016_L_MLO\1\1\mammography_P_00016_L_MLO.dcm"
    path2 = r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\proyecto - simulado\dataset\MLO\test\P_00017_L_MLO\1\1\mammography_P_00017_L_MLO.dcm"
    
    insert_acquisition(path1, "Paciente 16")
    insert_acquisition(path2, "Paciente 17")
