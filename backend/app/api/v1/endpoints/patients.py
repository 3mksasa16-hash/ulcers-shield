from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models import Patient, User
from backend.app.schemas import PatientCreate, PatientRead
from backend.app.security import require_min_role

router = APIRouter(prefix="/patients", tags=["Patients"])


@router.get("", response_model=list[PatientRead])
def list_patients(db: Session = Depends(get_db)) -> list[Patient]:
    return list(db.scalars(select(Patient).order_by(Patient.display_name)).all())


@router.post("", response_model=PatientRead)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db), _: User = Depends(require_min_role("caregiver"))) -> Patient:
    patient = Patient(display_name=payload.display_name, external_reference=payload.external_reference, date_of_birth=payload.date_of_birth, risk_notes=payload.risk_notes)
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient


@router.get("/{patient_id}", response_model=PatientRead)
def get_patient(patient_id: str, db: Session = Depends(get_db)) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient
