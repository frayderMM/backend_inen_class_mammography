import os
import sys
import uuid
import shutil
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Set up paths so we can import from app
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.db.models import User, Patient, Acquisition, Study, Report
from app.db.database import Base, engine, SessionLocal
from app.core.security import get_password_hash

from app.core.config import UPLOAD_DIR

def seed_database():
    print("Creando tablas si no existen...")
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    
    # 1. Crear Usuarios (Mocks)
    users_data = [
        {"username": "admin.sistema", "name": "Admin Sistema", "email": "admin@inen.gob.pe", "role": "admin"},
        {"username": "tec.rodriguez", "name": "Carlos Rodríguez", "email": "crodriguez@inen.gob.pe", "role": "technologist"},
        {"username": "radiologa.garcia", "name": "Dra. Ana García", "email": "agarcia@inen.gob.pe", "role": "radiologist"},
        {"username": "onc.martinez", "name": "Dr. Luis Martínez", "email": "lmartinez@inen.gob.pe", "role": "oncologist"}
    ]
    
    db_users = {}
    print("Sembrando usuarios...")
    for u in users_data:
        user = db.query(User).filter(User.username == u["username"]).first()
        if not user:
            user = User(
                username=u["username"],
                password=get_password_hash("123456789"),
                full_name=u["name"],
                email=u["email"],
                role=u["role"],
                status="active"
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"  Usuario creado: {user.username}")
        else:
            # Asegurar contraseña correcta por si acaso
            user.password = get_password_hash("123456789")
            db.commit()
            print(f"  Usuario existente actualizado: {user.username}")
        db_users[u["username"]] = user

    # 2. Crear Pacientes
    patients_data = [
        {"dni": "16161616", "code": "P-00016", "name": "María García López", "age": 52, "gender": "Femenino"},
        {"dni": "17171717", "code": "P-00017", "name": "Ana Torres Ríos", "age": 45, "gender": "Femenino"}
    ]
    
    db_patients = {}
    print("Sembrando pacientes...")
    for p in patients_data:
        patient = db.query(Patient).filter(Patient.dni == p["dni"]).first()
        if not patient:
            patient = Patient(
                dni=p["dni"],
                patient_code=p["code"],
                full_name=p["name"],
                age=p["age"],
                gender=p["gender"]
            )
            db.add(patient)
            db.commit()
            db.refresh(patient)
            print(f"  Paciente creado: {patient.full_name}")
        db_patients[p["code"]] = patient

    # 3. Crear Adquisiciones a partir de los DICOM reales
    dicom_paths = [
        (r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\proyecto - simulado\dataset\MLO\test\P_00016_L_MLO\1\1\mammography_P_00016_L_MLO.dcm", "P-00016"),
        (r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\proyecto - simulado\dataset\MLO\test\P_00017_L_MLO\1\1\mammography_P_00017_L_MLO.dcm", "P-00017")
    ]
    
    print("Sembrando adquisiciones (DICOM)...")
    for path, pcode in dicom_paths:
        if os.path.exists(path):
            patient = db_patients[pcode]
            tech = db_users["tec.rodriguez"]
            
            # Chequear si ya subimos algo de este paciente
            existing = db.query(Acquisition).filter(Acquisition.patient_id == patient.id).first()
            if not existing:
                file_ext = os.path.splitext(path)[1]
                unique_filename = f"{uuid.uuid4().hex}{file_ext}"
                dest_path = os.path.join(UPLOAD_DIR, unique_filename)
                shutil.copy(path, dest_path)
                
                acq = Acquisition(
                    acquisition_code=f"ACQ-{uuid.uuid4().hex[:8].upper()}",
                    patient_name=patient.full_name,
                    patient_age=patient.age,
                    patient_id=patient.id,
                    technologist_id=tech.id,
                    laterality="izquierdo",
                    view_type="mlo",
                    notes="DICOM inyectado desde script",
                    image_path=dest_path,
                    status="acquired"
                )
                db.add(acq)
                db.commit()
                db.refresh(acq)
                print(f"  Adquisición registrada para {patient.full_name}")
                
                # Crear Estudio (Worklist para radiólogo)
                study = Study(
                    study_code=f"STD-{uuid.uuid4().hex[:8].upper()}",
                    patient_id=patient.id,
                    study_date=date.today(),
                    laterality="izquierdo",
                    num_images=1,
                    status="pending"
                )
                db.add(study)
                db.commit()
                db.refresh(study)
                
                # VINCULAR ADQUISICION AL ESTUDIO
                acq.study_id = study.id
                db.commit()
                
                print(f"  Estudio registrado para Worklist y vinculado a ACQ")
                
                # Crear Informe Mock para el oncólogo (uno completo, uno pendiente)
                if pcode == "P-00016":
                    report = Report(
                        report_code=f"INF-{uuid.uuid4().hex[:8].upper()}",
                        study_id=study.id,
                        patient_id=patient.id,
                        radiologist_id=db_users["radiologa.garcia"].id,
                        report_date=date.today(),
                        birads="BI-RADS 4C",
                        laterality="izquierdo",
                        diagnosis="malignant",
                        status="accepted",
                        ai_confidence=0.89,
                        findings="Masa irregular sospechosa (DICOM inyectado).",
                        recommendation="Biopsia sugerida."
                    )
                else:
                    report = Report(
                        report_code=f"INF-{uuid.uuid4().hex[:8].upper()}",
                        study_id=study.id,
                        patient_id=patient.id,
                        status="pending"
                    )
                db.add(report)
                db.commit()
                print(f"  Reporte/Informe creado")
        else:
            print(f"  [!] Archivo DICOM no encontrado: {path}")

    db.close()
    print("=== Sembrado completado ===")

if __name__ == "__main__":
    seed_database()
