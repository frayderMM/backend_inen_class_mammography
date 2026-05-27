from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Numeric, SmallInteger, Date, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(60), unique=True, index=True, nullable=False)
    password = Column(String(255), nullable=False)
    full_name = Column(String(150), nullable=False)
    email = Column(String(150))
    role = Column(String(30), nullable=False)
    status = Column(String(20), nullable=False, default="active")
    last_login = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    studies = relationship("Study", back_populates="radiologist")
    reports = relationship("Report", back_populates="radiologist")
    acquisitions = relationship("Acquisition", back_populates="technologist")

class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    dni = Column(String(15), unique=True, index=True, nullable=False)
    document_type = Column(String(30), default="DNI")
    patient_code = Column(String(20), unique=True, nullable=False)
    full_name = Column(String(150), nullable=False)
    age = Column(SmallInteger)
    gender = Column(String(15))
    phone = Column(String(20))
    address = Column(Text)
    created_at = Column(DateTime, server_default=func.now())

    studies = relationship("Study", back_populates="patient")
    reports = relationship("Report", back_populates="patient")
    acquisitions = relationship("Acquisition", back_populates="patient")

class Study(Base):
    __tablename__ = "studies"

    id = Column(Integer, primary_key=True, index=True)
    study_code = Column(String(30), unique=True, nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    study_date = Column(Date, nullable=False)
    laterality = Column(String(20), nullable=False)
    num_images = Column(SmallInteger, default=0, nullable=False)
    status = Column(String(20), default="pending", nullable=False)
    predicted_class = Column(String(20))
    radiologist_id = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    patient = relationship("Patient", back_populates="studies")
    radiologist = relationship("User", back_populates="studies")
    predictions = relationship("Prediction", back_populates="study", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="study")
    acquisitions = relationship("Acquisition", back_populates="study")

class Acquisition(Base):
    __tablename__ = "acquisitions"

    id = Column(Integer, primary_key=True, index=True)
    acquisition_code = Column(String(30), unique=True, nullable=False)
    patient_name = Column(String(150), nullable=False)
    patient_age = Column(SmallInteger)
    patient_id = Column(Integer, ForeignKey("patients.id"))
    study_id = Column(Integer, ForeignKey("studies.id"))
    technologist_id = Column(Integer, ForeignKey("users.id"))
    study_date = Column(Date, nullable=False, server_default=func.current_date())
    laterality = Column(String(20), nullable=False)
    view_type = Column(String(10), nullable=False)
    image_path = Column(Text)
    notes = Column(Text)
    status = Column(String(30), default="acquired", nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    patient = relationship("Patient", back_populates="acquisitions")
    study = relationship("Study", back_populates="acquisitions")
    technologist = relationship("User", back_populates="acquisitions")

class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    study_id = Column(Integer, ForeignKey("studies.id", ondelete="CASCADE"), nullable=False)
    laterality = Column(String(20)) # 'izquierdo' or 'derecho'
    predicted_class = Column(String(20), nullable=False)
    prob_normal = Column(Numeric(5, 4), default=0, nullable=False)
    prob_benign = Column(Numeric(5, 4), default=0, nullable=False)
    prob_malignant = Column(Numeric(5, 4), default=0, nullable=False)
    mask_path_mlo = Column(Text)
    mask_path_cc = Column(Text)
    processed_image_mlo = Column(Text)
    processed_image_cc = Column(Text)
    ood_score = Column(Numeric(5, 4), default=0.99, nullable=False)
    model_version = Column(String(50), default="mammo-pipeline-v1.0", nullable=False)
    preproc_tag = Column(String(100))
    inference_ms = Column(Integer)
    created_at = Column(DateTime, server_default=func.now())

    study = relationship("Study", back_populates="predictions")
    detections = relationship("Detection", back_populates="prediction", cascade="all, delete-orphan")

class Detection(Base):
    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, index=True)
    prediction_id = Column(Integer, ForeignKey("predictions.id", ondelete="CASCADE"), nullable=False)
    view_type = Column(String(10), nullable=False) # 'mlo' or 'cc'
    cls = Column(String(50), nullable=False)
    confidence = Column(Numeric(5, 4), nullable=False)
    bbox_x = Column(Integer, nullable=False)
    bbox_y = Column(Integer, nullable=False)
    bbox_w = Column(Integer, nullable=False)
    bbox_h = Column(Integer, nullable=False)

    prediction = relationship("Prediction", back_populates="detections")

class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    report_code = Column(String(30), unique=True, nullable=False)
    study_id = Column(Integer, ForeignKey("studies.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    radiologist_id = Column(Integer, ForeignKey("users.id"))
    report_date = Column(Date)
    birads = Column(String(20))
    laterality = Column(String(20))
    diagnosis = Column(String(20))
    status = Column(String(20), default="pending", nullable=False)
    ai_confidence = Column(Numeric(5, 4))
    findings = Column(Text)
    recommendation = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    study = relationship("Study", back_populates="reports")
    patient = relationship("Patient", back_populates="reports")
    radiologist = relationship("User", back_populates="reports")

class ActivityLog(Base):
    __tablename__ = "activity_log"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    username = Column(String(60))
    action = Column(String(100), nullable=False)
    detail = Column(Text)
    log_type = Column(String(20), default="info", nullable=False)
    created_at = Column(DateTime, server_default=func.now())
