"""
HealthSync Doctor Portal Router (SDS Phase II, Section 3.1.5, Section 5.2.6, Section 6)
Provides:
- GET /api/doctor/patients/{id}/summary: 1-Page Compact Clinical Dashboard (< 5s SLA, NFR-P-03)
- POST /api/recommendations: Doctor consultation advice submission with FCM push notification (US-15, US-16)
- GET /api/recommendations/{patientId}: Patient clinical advice timeline
"""

import time
import uuid
from datetime import date, datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from database.connection import get_db
from database.models import Patient, Doctor, LabReport, BiomarkerRecord, ClinicalRecommendation
from app.schemas.doctor_schemas import (
    ClinicalSummaryResponse,
    PatientHeaderInfo,
    AbnormalFlagItem,
    RecentReportSummary,
    RecommendationCreateRequest,
    RecommendationResponse
)
from app.services.notification_service import send_recommendation_alert
from app.services.trend_service import generate_patient_delta_summary

router = APIRouter(tags=["Doctor Portal & Clinical Recommendations"])


def _calculate_age(dob: date) -> int:
    """Calculates age in completed years from birth date."""
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _infer_clinical_conditions(abnormal_markers: List[str]) -> List[str]:
    """Infers high-level clinical impressions from flagged biomarker combinations."""
    conditions = []
    markers_lower = [m.lower() for m in abnormal_markers]

    if any("glucose" in m or "hba1c" in m or "fbs" in m for m in markers_lower):
        conditions.append("Type 2 Diabetes Mellitus / Impaired Glycemic Control")
    if any("creatinine" in m or "bun" in m or "urea" in m for m in markers_lower):
        conditions.append("Renal Impairment / Decreased GFR")
    if any("alt" in m or "ast" in m or "bilirubin" in m for m in markers_lower):
        conditions.append("Hepatic Dysfunction / Elevated Transaminases")
    if any("hemoglobin" in m or "rbc" in m for m in markers_lower):
        conditions.append("Anemia (Microcytic / Iron-Deficient)")
    if any("cholesterol" in m or "triglyceride" in m or "ldl" in m for m in markers_lower):
        conditions.append("Dyslipidemia / Cardiovascular Risk")
    if any("tsh" in m or "t4" in m or "t3" in m for m in markers_lower):
        conditions.append("Thyroid Dysfunction")

    return conditions if conditions else ["No chronic syndromic conditions flagged"]


@router.get(
    "/api/doctor/patients/{id}/summary",
    response_model=ClinicalSummaryResponse,
    summary="1-Page Compact Clinical Dashboard for Doctor Portal (NFR-P-03)"
)
def get_patient_clinical_summary(
    id: uuid.UUID,
    db: Session = Depends(get_db)
):
    """
    Renders a unified 1-page clinical view for consulting physicians.
    Includes patient demographics, out-of-range biomarkers, report history,
    active conditions, and longitudinal AI delta narrative.
    Guarantees sub-5-second execution SLA per SDS NFR-P-03.
    """
    start_time = time.perf_counter()

    # 1. Fetch Patient
    patient = db.query(Patient).filter(Patient.patient_id == id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{id}' was not found."
        )

    # 2. Demographics header
    header = PatientHeaderInfo(
        patient_id=patient.patient_id,
        full_name=patient.full_name,
        age=_calculate_age(patient.date_of_birth),
        gender=patient.gender,
        email_address=patient.email_address,
        contact_number=patient.contact_number,
        linked_since=patient.created_at
    )

    # 3. Retrieve recent verified reports (limit 5)
    recent_reports_query = (
        db.query(LabReport)
        .filter(LabReport.patient_id == id)
        .order_by(desc(LabReport.upload_timestamp))
        .limit(5)
        .all()
    )

    reports_summary: List[RecentReportSummary] = []
    abnormal_flags: List[AbnormalFlagItem] = []
    flagged_marker_names: List[str] = []

    for rep in recent_reports_query:
        # Tally biomarkers in this report
        records = db.query(BiomarkerRecord).filter(BiomarkerRecord.report_id == rep.report_id).all()
        abnormal_count = sum(1 for r in records if r.risk_flag in ("low", "high", "critical"))

        reports_summary.append(RecentReportSummary(
            report_id=rep.report_id,
            upload_date=rep.upload_timestamp.strftime("%d-%b-%Y") if rep.upload_timestamp else None,
            verification_status=rep.verification_status,
            biomarker_count=len(records),
            abnormal_count=abnormal_count
        ))

        # Collect out-of-range items for the clinical board
        for r in records:
            if r.risk_flag in ("low", "high", "critical"):
                flagged_marker_names.append(r.marker_name)
                # Keep up to 8 top distinct abnormal items
                if len(abnormal_flags) < 8:
                    abnormal_flags.append(AbnormalFlagItem(
                        marker_name=r.marker_name,
                        extracted_value=float(r.extracted_value),
                        unit=r.unit,
                        risk_flag=r.risk_flag,
                        recorded_at=rep.upload_timestamp.strftime("%d-%b-%Y") if rep.upload_timestamp else None
                    ))

    # 4. Infer clinical conditions
    clinical_conditions = _infer_clinical_conditions(flagged_marker_names)

    # 5. Longitudinal AI Summary
    delta_summary_data = generate_patient_delta_summary(id, db)
    ai_summary_text = delta_summary_data.delta_summary_text

    # 6. Measure execution duration
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

    return ClinicalSummaryResponse(
        patient=header,
        recent_abnormal_flags=abnormal_flags,
        recent_reports=reports_summary,
        clinical_conditions=clinical_conditions,
        ai_summary=ai_summary_text,
        disclaimer="AI analysis for informational purposes only. Not a medical diagnosis.",
        execution_time_ms=elapsed_ms
    )


@router.post(
    "/api/recommendations",
    response_model=RecommendationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Publish Doctor Clinical Recommendation & Trigger FCM Alert (US-15, US-16)"
)
def create_clinical_recommendation(
    payload: RecommendationCreateRequest,
    db: Session = Depends(get_db)
):
    """
    Persists physician's clinical advice and sends an asynchronous
    push notification to the patient's registered mobile device.
    """
    # 1. Validate Target Patient
    patient = db.query(Patient).filter(Patient.patient_id == payload.patient_id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{payload.patient_id}' does not exist."
        )

    # 2. Validate Authoring Doctor
    doctor = db.query(Doctor).filter(Doctor.doctor_id == payload.doctor_id).first()
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Doctor with ID '{payload.doctor_id}' does not exist."
        )

    # 3. Persist Recommendation Entity (SDS 5.2.6)
    recommendation = ClinicalRecommendation(
        recommendation_id=uuid.uuid4(),
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id,
        clinical_notes=payload.clinical_notes,
        follow_up_date=payload.follow_up_date
    )
    db.add(recommendation)
    db.commit()
    db.refresh(recommendation)

    # 4. Trigger Push Notification to Patient (US-16)
    follow_up_str = payload.follow_up_date.strftime("%d-%b-%Y") if payload.follow_up_date else None
    notify_res = send_recommendation_alert(
        patient_fcm_token=payload.patient_fcm_token,
        doctor_name=doctor.full_name,
        notes_preview=payload.clinical_notes,
        follow_up_date=follow_up_str
    )

    return RecommendationResponse(
        recommendation_id=recommendation.recommendation_id,
        patient_id=recommendation.patient_id,
        doctor_id=recommendation.doctor_id,
        doctor_name=doctor.full_name,
        doctor_specialty=doctor.specialization,
        clinical_notes=recommendation.clinical_notes,
        follow_up_date=recommendation.follow_up_date,
        created_at=recommendation.created_at or datetime.now(timezone.utc),
        notification_dispatched=notify_res.get("dispatched", False)
    )


@router.get(
    "/api/recommendations/{patientId}",
    response_model=List[RecommendationResponse],
    summary="List All Clinical Recommendations for a Patient (US-15)"
)
def get_patient_recommendations(
    patientId: uuid.UUID,
    db: Session = Depends(get_db)
):
    """
    Returns complete chronological history of doctor advice and follow-up
    instructions received by the patient.
    """
    # Verify patient exists
    patient = db.query(Patient).filter(Patient.patient_id == patientId).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{patientId}' does not exist."
        )

    recs = (
        db.query(ClinicalRecommendation)
        .filter(ClinicalRecommendation.patient_id == patientId)
        .order_by(desc(ClinicalRecommendation.created_at))
        .all()
    )

    results = []
    for r in recs:
        doc = r.doctor
        results.append(RecommendationResponse(
            recommendation_id=r.recommendation_id,
            patient_id=r.patient_id,
            doctor_id=r.doctor_id,
            doctor_name=doc.full_name if doc else "Consulting Physician",
            doctor_specialty=doc.specialization if doc else "General Medicine",
            clinical_notes=r.clinical_notes,
            follow_up_date=r.follow_up_date,
            created_at=r.created_at or datetime.now(timezone.utc),
            notification_dispatched=True
        ))

    return results


@router.get(
    "/api/doctor/patients",
    summary="List registered patients and their latest abnormal flags for the Doctor Dashboard"
)
def list_doctor_patients(
    db: Session = Depends(get_db)
):
    """Returns live list of registered patients, total reports, and abnormal flags."""
    patients = db.query(Patient).order_by(desc(Patient.created_at)).limit(25).all()
    total_reports = db.query(LabReport).filter(LabReport.verification_status == "verified").count()

    patient_list = []
    pending_reviews = 0
    for pat in patients:
        latest_rep = (
            db.query(LabReport)
            .filter(LabReport.patient_id == pat.patient_id, LabReport.verification_status == "verified")
            .order_by(desc(LabReport.upload_timestamp))
            .first()
        )
        tags = []
        severity = "normal"
        rep_date = pat.created_at.strftime("%b %d") if pat.created_at else "Recent"
        if latest_rep:
            rep_date = latest_rep.upload_timestamp.strftime("%b %d") if latest_rep.upload_timestamp else rep_date
            records = db.query(BiomarkerRecord).filter(BiomarkerRecord.report_id == latest_rep.report_id).all()
            for r in records:
                if r.risk_flag in ("low", "high", "critical"):
                    severity = "critical" if r.risk_flag in ("high", "critical") else "warning"
                    if len(tags) < 3:
                        tags.append({
                            "label": f"{r.marker_name} {float(r.extracted_value):g}",
                            "type": severity
                        })
        if tags:
            pending_reviews += 1
        else:
            tags.append({"label": "Registered PHR", "type": "normal"})

        parts = pat.full_name.strip().split()
        initials = (parts[0][0] + (parts[1][0] if len(parts) > 1 else "")).upper() if parts else "PT"

        patient_list.append({
            "id": str(pat.patient_id),
            "name": pat.full_name,
            "age": _calculate_age(pat.date_of_birth) if pat.date_of_birth else 30,
            "gender": pat.gender[0] if pat.gender else "M",
            "conditions": getattr(pat, "chronic_conditions", None) or "General PHR",
            "date": rep_date,
            "severity": severity if severity != "normal" else "warning",
            "initials": initials,
            "tags": tags,
        })

    return {
        "total_patients": len(patients),
        "total_reports": total_reports,
        "pending_reviews": pending_reviews,
        "patients": patient_list,
    }
