import time
import random

def process_dicom(file_path: str):
    """
    Mock de la inferencia de Inteligencia Artificial.
    En la versión final, este archivo cargará swin-damfn-v1.2 usando PyTorch.
    """
    # Simulamos el tiempo de inferencia del modelo pesado
    time.sleep(3.2)
    
    # Generamos una predicción mock basada en probabilidades aleatorias
    prob_malignant = random.uniform(0.01, 0.95)
    prob_benign = random.uniform(0.01, 1 - prob_malignant)
    prob_normal = 1 - prob_malignant - prob_benign
    
    predicted_class = "normal"
    if prob_malignant > 0.70:
        predicted_class = "malignant"
    elif prob_benign > 0.60:
        predicted_class = "benign"
        
    return {
        "predicted_class": predicted_class,
        "prob_normal": round(prob_normal, 4),
        "prob_benign": round(prob_benign, 4),
        "prob_malignant": round(prob_malignant, 4),
        "ood_score": 0.99,
        "model_version": "swin-damfn-v1.2",
        "preproc_tag": "v1_clahe2.0_crop10pct_1024",
        "inference_ms": 3200,
        "detections": [
            {
                "cls": f"mass_{predicted_class}" if predicted_class != "normal" else "none",
                "confidence": round(random.uniform(0.75, 0.98), 4),
                "bbox": [200, 160, 70, 70]
            }
        ] if predicted_class != "normal" else []
    }
