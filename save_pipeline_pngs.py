import sys
import os
import cv2
import numpy as np

# Agregar app al path
sys.path.append(os.getcwd())

from app.ai.pipeline import Pipeline

def draw_and_save(view_name, data, side):
    """Dibuja la segmentación y cajas sobre la imagen y guarda el PNG."""
    img = data['image'].copy()
    mask = data['mask']
    boxes = data['boxes']
    
    # 1. Dibujar la Máscara (Segmentación) en Verde
    mask_indices = mask > 0
    overlay = img.copy()
    overlay[mask_indices] = [0, 255, 0]  # Verde (BGR)
    
    alpha = 0.3
    cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)
    
    # 2. Dibujar las Cajas (Detección YOLO) en Rojo
    for box in boxes:
        x1, y1, x2, y2 = [int(v) for v in box['xyxy']]
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 255), 2)
        label = f"Masa: {box['conf']:.2f}"
        cv2.putText(img, label, (x1, max(y1-10, 0)), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0,0,255), 1)

    # 3. Guardar archivo
    filename = f"resultado_REAL_{side}_{view_name}.png"
    cv2.imwrite(filename, img)
    print(f"Imagen guardada: {filename}")

def run_real_analysis():
    # Rutas reales obtenidas de la base de datos para el estudio STD-F75B0522
    paths = {
        "L_CC": r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\backend_api\app\uploads\e2aa1768587943e484249bee6245c62f.dcm",
        "L_MLO": r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\backend_api\app\uploads\c08d64b4d3934a0cb66c81ebae67168a.dcm",
        "R_CC": r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\backend_api\app\uploads\145645253eae40968e0cd2f88895c3f4.dcm",
        "R_MLO": r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\backend_api\app\uploads\64e1c1ce1c6446449dd8b7971e3da8d4.dcm"
    }
    
    pipe = Pipeline()
    
    # Procesar LADO IZQUIERDO
    print("\nProcesando Lado Izquierdo Real...")
    res_l = pipe.run(mlo_path=paths["L_MLO"], cc_path=paths["L_CC"], lateral="L")
    draw_and_save("MLO", res_l['mlo'], "L")
    draw_and_save("CC", res_l['cc'], "L")
    
    # Procesar LADO DERECHO
    print("\nProcesando Lado Derecho Real...")
    res_r = pipe.run(mlo_path=paths["R_MLO"], cc_path=paths["R_CC"], lateral="R")
    draw_and_save("MLO", res_r['mlo'], "R")
    draw_and_save("CC", res_r['cc'], "R")

if __name__ == "__main__":
    run_real_analysis()
