"""
HealthSync Account Management & Privacy Erasure Router (NFR-S-02)
Implements:
- DELETE /api/account/{id}: Right-to-be-Forgotten & Cascading Privacy Cleanup.
Permanently purges patient profile, uploaded diagnostic report images,
extracted biomarker observations, and clinical advice.
"""

import os
import uuid
import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import Patient, Doctor, LabReport, ClinicalRecommendation
from app.auth.rbac import get_current_user

logger = logging.getLogger("healthsync.account")

router = APIRouter(tags=["Account Management & Privacy"])


@router.delete(
    "/api/account/{id}",
    status_code=status.HTTP_200_OK,
    summary="Permanent Account Deletion & Cascading Health Data Purge (NFR-S-02)"
)
def delete_user_account(
    id: uuid.UUID,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Permanently erases user identity and all associated PHI (Personal Health Information).
    Enforces strict account ownership via JWT before purging any data.
    """
    if current_user.get("user_id") != str(id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You can only delete your own account."
        )
    # 1. Check if ID belongs to a Patient
    patient = db.query(Patient).filter(Patient.patient_id == id).first()
    if patient:
        patient_name = patient.full_name
        # Gather all report image URLs to physically purge files
        reports = db.query(LabReport).filter(LabReport.patient_id == id).all()
        purged_files_count = 0

        for rep in reports:
            if rep.image_url and os.path.exists(rep.image_url):
                try:
                    os.remove(rep.image_url)
                    purged_files_count += 1
                except Exception as e:
                    logger.warning(f"Failed to delete disk image {rep.image_url}: {e}")

        # Delete patient (SQL CASCADE wipes lab_reports, biomarker_records, recommendations)
        db.delete(patient)
        db.commit()

        logger.info(
            f"[Privacy Purge NFR-S-02]: Patient {patient_name} ({id}) deleted. "
            f"{len(reports)} reports and {purged_files_count} physical image files purged."
        )

        return {
            "success": True,
            "account_type": "patient",
            "account_id": str(id),
            "message": "Account and all associated health records permanently purged in compliance with NFR-S-02.",
            "purged_reports_count": len(reports),
            "purged_files_count": purged_files_count
        }

    # 2. Check if ID belongs to a Doctor
    doctor = db.query(Doctor).filter(Doctor.doctor_id == id).first()
    if doctor:
        # Delete doctor recommendations first if any constraint
        db.query(ClinicalRecommendation).filter(ClinicalRecommendation.doctor_id == id).delete()
        db.delete(doctor)
        db.commit()

        logger.info(f"[Privacy Purge NFR-S-02]: Doctor {doctor.full_name} ({id}) deleted.")
        return {
            "success": True,
            "account_type": "doctor",
            "account_id": str(id),
            "message": "Doctor account and consultation history permanently removed.",
            "purged_reports_count": 0,
            "purged_files_count": 0
        }

    # Neither found
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Account with ID '{id}' was not found in HealthSync."
    )
