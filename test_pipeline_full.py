import sys
import os

# Agregar app al path
sys.path.append(os.getcwd())

from app.ai.pipeline import Pipeline
import json
import numpy as np

def default_conv(o):
    if isinstance(o, np.ndarray):
        return f"Array shape {o.shape}"
    if isinstance(o, np.float32):
        return float(o)
    return str(o)

mlo_path = r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\proyecto - simulado\dataset\MLO\test\P_00016_L_MLO\1\1\mammography_P_00016_L_MLO.dcm"
cc_path = r"C:\Users\mezam\OneDrive\Documentos\ESAN\2026-1\CAPSTONE PROJECT I\proyecto-inen-prueba-dataweb\proyecto - simulado\dataset\CC\test\P_00016_L_CC\1\1\mammography_P_00016_L_CC.dcm"

pipe = Pipeline()
print("Ejecutando pipeline...")
result = pipe.run(mlo_path=mlo_path, cc_path=cc_path, lateral="L")

# Limpiar el resultado para imprimirlo (los arrays son muy grandes)
print("\n=== RESULTADO COMPLETO DEL PIPELINE ===")
print(json.dumps(result, indent=2, default=default_conv))
