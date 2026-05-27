from app.db.database import SessionLocal
from app.db.models import Prediction, Study, Detection
import json

def check_latest_predictions():
    db = SessionLocal()
    try:
        latest_study = db.query(Study).order_by(Study.id.desc()).first()
        if not latest_study:
            print("No studies found.")
            return

        print(f"Checking predictions for study: {latest_study.study_code} (ID: {latest_study.id})")
        print(f"Status: {latest_study.status}")
        print(f"Predicted Class: {latest_study.predicted_class}")

        preds = db.query(Prediction).filter(Prediction.study_id == latest_study.id).all()
        print(f"Found {len(preds)} predictions.")

        for p in preds:
            print(f"\n--- Prediction ID: {p.id} ---")
            print(f"Laterality: {p.laterality}")
            print(f"Class: {p.predicted_class}")
            print(f"Prob Normal: {p.prob_normal}")
            print(f"Prob Benign: {p.prob_benign}")
            print(f"Prob Malignant: {p.prob_malignant}")
            print(f"Mask CC: {p.mask_path_cc}")
            print(f"Mask MLO: {p.mask_path_mlo}")
            print(f"Proc CC: {p.processed_image_cc}")
            print(f"Proc MLO: {p.processed_image_mlo}")
            
            print(f"Detections: {len(p.detections)}")
            for d in p.detections:
                print(f"  - {d.cls} ({d.view_type}) conf={d.confidence}")

    finally:
        db.close()

if __name__ == "__main__":
    check_latest_predictions()
