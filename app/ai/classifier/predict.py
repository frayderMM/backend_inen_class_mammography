import os
import sys
from pathlib import Path

# Añadir el directorio actual al path para poder importar clasificar.py
current_dir = Path(__file__).parent
if str(current_dir) not in sys.path:
    sys.path.append(str(current_dir))

from clasificar import clasificar

def classify_mammogram(dcm_path: str, vista: str = 'MLO', lateral: str = 'R'):
    """
    Interfaz para el backend que utiliza la lógica de clasificar.py
    """
    try:
        if not os.path.exists(dcm_path):
            print(f"Error: El archivo no existe en {dcm_path}")
            return None
            
        # Asegurarse de que la vista sea CC o MLO (mayúsculas)
        vista = vista.upper() if vista else 'MLO'
        lateral = lateral.upper() if lateral else 'R'
        
        # Ejecutar la clasificación real
        resultado = clasificar(
            imagen_path=dcm_path,
            vista=vista,
            lateral=lateral,
            device='cpu' # Usamos CPU por defecto para el servidor
        )
        
        return resultado
        
    except Exception as e:
        print(f"Error en classify_mammogram: {e}")
        return None

if __name__ == "__main__":
    # Prueba rápida
    test_file = list(current_dir.glob("*.dcm"))
    if test_file:
        print(f"Probando con {test_file[0]}")
        print(classify_mammogram(str(test_file[0])))
