<div align="center">

# CAD-INEN Backend API

### API clínica para análisis mamográfico asistido por inteligencia artificial

**FastAPI · PostgreSQL · PyTorch · DICOM · INEN/ESAN**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16+-336791?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-Deep%20Learning-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

</div>

---

<p align="center">
  <img src="docs/readme/architecture.png" alt="Arquitectura general CAD-INEN" width="920">
</p>

## Descripción

**CAD-INEN Backend API** es el núcleo del sistema de apoyo al análisis mamográfico. Expone una API REST construida con **FastAPI** para gestionar pacientes, estudios, adquisiciones DICOM, resultados de inteligencia artificial, validación radiológica e informes clínicos.

El backend integra un pipeline de IA en tres tareas complementarias:

| Tarea | Modelo usado | Salida principal |
|---|---|---|
| Clasificación | EfficientNet-B3 + CBAM | Probabilidad / clase de lesión |
| Detección | YOLOv8n | Cajas delimitadoras de regiones sospechosas |
| Segmentación | U-Net + MiT-B3 / U-Net encoder | Máscara de lesión a nivel de píxel |

> **Importante:** este proyecto es una herramienta académica de apoyo. No reemplaza el criterio médico, no emite diagnóstico definitivo y requiere validación clínica/regulatoria antes de cualquier uso real.

---

## Características principales

- API REST modular con prefijo `/api/v1`.
- Autenticación con JWT y control de acceso por roles: `admin`, `radiologist`, `technologist`, `oncologist`.
- Gestión de pacientes, estudios, adquisiciones, predicciones, detecciones e informes.
- Carga de cuatro vistas mamográficas DICOM: `L-CC`, `L-MLO`, `R-CC`, `R-MLO`.
- Pipeline de IA con preprocesamiento DICOM, clasificación, detección, segmentación y fusión de resultados.
- Separación entre resultados temporales y resultados aceptados por el radiólogo.
- Persistencia estructurada con PostgreSQL y SQLAlchemy.
- Documentación automática con Swagger UI y ReDoc.
- Preparado para ejecución local o contenedorizada con Docker.

---

## Arquitectura funcional

<p align="center">
  <img src="docs/readme/clinical-flow.png" alt="Flujo clínico principal" width="900">
</p>

```mermaid
flowchart LR
    A[Tecnólogo: carga DICOM] --> B[Control de calidad]
    B --> C[Radiólogo: análisis IA]
    C --> D[Clasificación]
    C --> E[Detección]
    C --> F[Segmentación]
    D --> G[Validación médica]
    E --> G
    F --> G
    G --> H[Informe clínico]
    H --> I[Consulta por oncólogo]
```

---

## Stack tecnológico

| Capa | Tecnología |
|---|---|
| API | FastAPI + Uvicorn |
| Lenguaje | Python 3.11+ |
| Base de datos | PostgreSQL 16+ |
| ORM | SQLAlchemy 2.x |
| Validación | Pydantic v2 |
| Seguridad | JWT, OAuth2 Password Bearer, Passlib |
| IA | PyTorch, Timm, Ultralytics, OpenCV, NumPy |
| Imágenes médicas | PyDICOM, OpenCV |
| Contenedores | Docker / Docker Compose |

---

## Instalación rápida

```bash
git clone https://github.com/frayderMM/backend_inen_class_mammography.git
cd backend_inen_class_mammography

python -m venv venv
# Windows
venv\Scripts\activate
# Linux/macOS
source venv/bin/activate

pip install -r requirements.txt
```

Crear la base de datos:

```sql
CREATE DATABASE db_cadinen;
```

Configurar variables de entorno en `.env`:

```env
POSTGRES_USER=postgres
POSTGRES_PASSWORD=tu_contraseña
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=db_cadinen

SECRET_KEY=cambia_esto_en_produccion
CAD_INEN_DATA_DIR=C:\CAD_INEN_DATA
```

Ejecutar:

```bash
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Recursos locales:

| Recurso | URL |
|---|---|
| API | `http://localhost:8000` |
| Health check | `http://localhost:8000/health` |
| Swagger UI | `http://localhost:8000/docs` |
| ReDoc | `http://localhost:8000/redoc` |

---

## Modelos y pesos

Los pesos entrenados no se incluyen en el repositorio por tamaño. Deben ubicarse en la carpeta esperada por el backend:

```text
app/ai/models/
├── cls_effb3_cbam_CC.pth
├── cls_effb3_cbam_CC_config.yaml
├── cls_effb3_cbam_MLO.pth
├── cls_effb3_cbam_MLO_config.yaml
├── seg_unet_effb3_CC.pth
├── seg_unet_effb3_CC_config.yaml
├── seg_unet_effb3_MLO.pth
├── seg_unet_effb3_MLO_config.yaml
├── det_yolov8n_CC/weights/best.pt
└── det_yolov8n_MLO/weights/best.pt
```

---

## Pipeline IA

### Preprocesamiento DICOM

<p align="center">
  <img src="docs/readme/preprocesamiento-dicom.png" alt="Preprocesamiento DICOM" width="900">
</p>

El flujo de preprocesamiento contempla lectura DICOM, manejo de `MONOCHROME1`, normalización de intensidad, remoción de marcadores externos, realce local con CLAHE y redimensionamiento controlado.

### Clasificación

<p align="center">
  <img src="docs/readme/pipeline-clasificacion.png" alt="Pipeline de clasificación" width="900">
</p>

### Detección

<p align="center">
  <img src="docs/readme/pipeline-deteccion.png" alt="Pipeline de detección" width="900">
</p>

### Segmentación

<p align="center">
  <img src="docs/readme/pipeline-segmentacion.png" alt="Pipeline de segmentación" width="900">
</p>

---

## Resultados generados por el backend

<p align="center">
  <img src="docs/readme/salidas-modelos.png" alt="Salidas de modelos de IA" width="760">
</p>

El backend puede devolver:

- Predicción global por estudio.
- Probabilidad por clase.
- Cajas delimitadoras con confianza.
- Máscaras de segmentación.
- Rutas de imágenes procesadas y overlays.
- Estado de validación médica.
- Informe clínico asociado al estudio.

---

## Endpoints principales

> Prefijo base: `/api/v1`

| Módulo | Endpoint | Función |
|---|---|---|
| Auth | `POST /auth/login` | Autenticación y emisión de token JWT |
| Users | `GET /users` | Gestión de usuarios por administrador |
| Acquisitions | `POST /acquisitions` | Carga de imágenes DICOM |
| Studies | `GET /studies` | Worklist del radiólogo |
| Studies | `POST /studies/{id}/quality-review` | Revisión de calidad |
| Studies | `POST /studies/{id}/analyze` | Ejecución del pipeline IA |
| Studies | `POST /studies/{id}/feedback` | Aceptar, corregir o rechazar resultado |
| Patients | `GET /patients/search` | Búsqueda de pacientes |
| Reports | `GET /reports/history` | Historial de informes |

---

## Roles

| Rol | Permisos principales |
|---|---|
| `technologist` | Registrar adquisiciones y subir imágenes DICOM |
| `radiologist` | Revisar calidad, ejecutar IA y validar/corregir resultados |
| `oncologist` | Consultar informes, pacientes e historial clínico |
| `admin` | Gestionar usuarios, configuración y auditoría |

---

## Docker Compose

```yaml
version: "3.9"
services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - POSTGRES_HOST=db
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=tu_contraseña
      - POSTGRES_DB=db_cadinen
      - CAD_INEN_DATA_DIR=/data
    volumes:
      - cad_data:/data
    depends_on:
      - db

  db:
    image: postgres:16
    environment:
      - POSTGRES_PASSWORD=tu_contraseña
      - POSTGRES_DB=db_cadinen
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  cad_data:
  pg_data:
```

```bash
docker compose up -d
```

---

## Estructura esperada

```text
backend_api/
├── main.py
├── requirements.txt
├── Dockerfile
├── app/
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── schemas/
│   ├── services/
│   └── ai/
│       ├── pipeline.py
│       └── models/
└── docs/readme/
```

---

## Equipo

Proyecto desarrollado en el contexto académico **INEN · Universidad ESAN · Capstone 2026**.

<div align="center">

**CAD-INEN Backend API** · Apoyo al análisis mamográfico con IA

</div>
