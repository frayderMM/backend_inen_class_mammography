from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os
from app.api.v1 import auth, users, studies, acquisitions, patients, reports

from contextlib import asynccontextmanager
from app.core.ml import ml_manager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the ML model
    print("Iniciando Pipeline de IA...")
    ml_manager.initialize()
    yield
    # Clean up the ML models and release the resources
    print("Cerrando Pipeline de IA...")

app = FastAPI(
    title="CAD-INEN API",
    description="Backend API para el sistema de diagnóstico mamográfico con IA",
    version="1.0.0",
    lifespan=lifespan
)

# Configurar CORS (necesario si hay un frontend web en el futuro, o para la app PyQt)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En producción restringir a dominios conocidos
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(studies.router, prefix="/api/v1")
app.include_router(acquisitions.router, prefix="/api/v1")
app.include_router(patients.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")

# Serve uploaded files from external DATA_DIR
from app.core.config import UPLOAD_DIR, ANALYSIS_DIR

app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
app.mount("/analysis", StaticFiles(directory=ANALYSIS_DIR), name="analysis")

@app.get("/")
def read_root():
    return {"message": "Bienvenido a la API de CAD-INEN"}

@app.get("/health")
def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
