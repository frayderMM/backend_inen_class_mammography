from app.db.database import SessionLocal
from app.db.models import User, Patient, Study, Acquisition, Prediction, Report, Detection
import os

def check_all_tables():
    db = SessionLocal()
    print("\n=== ESTADO DE LA BASE DE DATOS (CAD-INEN) ===\n")

    # 1. Usuarios
    users = db.query(User).all()
    print(f"[USUARIOS] Total: {len(users)}")
    for u in users:
        print(f"  - {u.username} ({u.role})")

    # 2. Pacientes
    patients = db.query(Patient).all()
    print(f"\n[PACIENTES] Total: {len(patients)}")
    for p in patients:
        print(f"  - {p.full_name} | DNI: {p.dni}")

    # 3. Estudios
    studies = db.query(Study).all()
    print(f"\n[ESTUDIOS] Total: {len(studies)}")
    for s in studies:
        print(f"  - Código: {s.study_code} | Status: {s.status} | Pred: {s.predicted_class}")

    # 4. Adquisiciones (Rutas de Imágenes)
    acqs = db.query(Acquisition).all()
    print(f"\n[ADQUISICIONES] Total: {len(acqs)}")
    for a in acqs:
        exists = "OK" if a.image_path and os.path.exists(a.image_path) else "MISSING"
        print(f"  - ID: {a.id} | Vista: {a.view_type} | Path: {a.image_path} [{exists}]")

    # 5. Predicciones (Resultados IA)
    preds = db.query(Prediction).all()
    print(f"\n[PREDICCIONES IA] Total: {len(preds)}")
    for pr in preds:
        print(f"  - Lado: {pr.laterality} | Clase: {pr.predicted_class} | Conf: {pr.prob_malignant:.4f}")

    # 6. Reportes
    reports = db.query(Report).all()
    print(f"\n[REPORTES] Total: {len(reports)}")
    for r in reports:
        print(f"  - Código: {r.report_code} | Status: {r.status} | BI-RADS: {r.birads}")

    db.close()
    print("\n============================================\n")

if __name__ == "__main__":
    check_all_tables()
