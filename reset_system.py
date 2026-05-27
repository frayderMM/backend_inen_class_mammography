import os
import shutil
from app.db.database import SessionLocal, engine, Base
from app.db.models import User, Patient, Study, Acquisition, Prediction, Detection, Report, ActivityLog
from app.core.config import DATA_DIR

def reset_storage():
    """Limpia los directorios de archivos generados por el servidor."""
    # 1. Limpiar carpeta de análisis
    analysis_dir = os.path.join(DATA_DIR, "uploads", "analysis")
    if os.path.exists(analysis_dir):
        print(f"Limpiando directorio de análisis: {analysis_dir}")
        shutil.rmtree(analysis_dir)
    os.makedirs(analysis_dir, exist_ok=True)
    
    # 2. Limpiar carpetas temporales de estudios
    # Buscamos todas las carpetas 'temp' dentro de la estructura de pacientes
    patients_dir = os.path.join(DATA_DIR, "uploads", "patients")
    if os.path.exists(patients_dir):
        for root, dirs, files in os.walk(patients_dir):
            if "temp" in dirs:
                temp_path = os.path.join(root, "temp")
                print(f"Limpiando directorio temporal: {temp_path}")
                shutil.rmtree(temp_path)
                
    print("Almacenamiento del servidor reiniciado.")

def reset_db_keep_users():
    """Limpia la base de datos eliminando todo excepto los usuarios."""
    print("Limpiando datos de la base de datos (Preservando Usuarios)...")
    db = SessionLocal()
    try:
        # El orden es importante por las llaves foráneas
        print("Eliminando Logs, Reportes y Detecciones...")
        db.query(ActivityLog).delete()
        db.query(Report).delete()
        db.query(Detection).delete()
        db.commit()
        
        print("Eliminando Predicciones...")
        db.query(Prediction).delete()
        db.commit()
        
        print("Eliminando Adquisiciones...")
        db.query(Acquisition).delete()
        db.commit()
        
        print("Eliminando Estudios...")
        db.query(Study).delete()
        db.commit()
        
        print("Eliminando Pacientes...")
        db.query(Patient).delete()
        db.commit()
        
        # Verificar si los usuarios base existen, si no, crearlos
        print("Verificando usuarios base...")
        base_users = ["admin.sistema", "radiologa.garcia", "tec.rodriguez", "onc.martinez"]
        for username in base_users:
            user = db.query(User).filter(User.username == username).first()
            if not user:
                role = "admin" if "admin" in username else "radiologist" if "radiologa" in username else "technologist" if "tec" in username else "oncologist"
                name = "Admin" if "admin" in username else "Dra. Garcia" if "radiologa" in username else "Tec. Rodriguez" if "tec" in username else "Dr. Martinez"
                new_user = User(username=username, password="123456789", full_name=name, role=role)
                db.add(new_user)
                print(f"Usuario {username} creado.")
        
        db.commit()
        print("Base de datos limpiada con éxito.")
    except Exception as e:
        print(f"Error durante la limpieza: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    reset_storage()
    reset_db_keep_users()
