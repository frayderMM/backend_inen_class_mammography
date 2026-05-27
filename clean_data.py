import os
import shutil
from sqlalchemy import text
from app.db.database import SessionLocal, engine
from app.core.config import DATA_DIR

def clean_storage():
    """Limpia todo el directorio de uploads (DICOMs y Análisis)."""
    uploads_dir = os.path.join(DATA_DIR, "uploads")
    if os.path.exists(uploads_dir):
        print(f"Limpiando directorio de almacenamiento: {uploads_dir}")
        # Borrar todo el contenido pero mantener la carpeta uploads
        for item in os.listdir(uploads_dir):
            item_path = os.path.join(uploads_dir, item)
            try:
                if os.path.isfile(item_path): os.unlink(item_path)
                elif os.path.isdir(item_path): shutil.rmtree(item_path)
            except Exception as e:
                print(f"Error borrando {item_path}: {e}")
    os.makedirs(os.path.join(DATA_DIR, "uploads", "analysis"), exist_ok=True)
    print("Almacenamiento limpio.")

def clean_database_tables():
    """Vacía todas las tablas excepto la de usuarios."""
    db = SessionLocal()
    try:
        print("Iniciando limpieza selectiva de tablas (preservando usuarios)...")
        # El orden es importante por las claves foráneas (Foreign Keys)
        tables_to_clean = [
            "detections",
            "predictions",
            "reports",
            "acquisitions",
            "studies",
            "patients"
        ]
        
        for table in tables_to_clean:
            print(f"  -> Vaciando tabla: {table}")
            # TRUNCATE es más rápido y reinicia los contadores de ID
            # Usamos CASCADE para manejar las dependencias
            db.execute(text(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE;"))
        
        db.commit()
        print("Base de datos limpiada con éxito (Usuarios preservados).")
    except Exception as e:
        print(f"Error durante la limpieza de BD: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    # Confirmación de seguridad
    print("=== SISTEMA DE LIMPIEZA CAD-INEN ===")
    clean_storage()
    clean_database_tables()
    print("====================================")
