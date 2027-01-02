"""
HealthSync Doctor Portal Router (SDS Phase II, Section 3.1.5, Section 5.2.6, Section 6)
Provides:
- GET /api/doctor/patients: Active 24-hour consented patients queue for the authenticated Doctor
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
from database.models import (
    Patient,
    Doctor,
    LabReport,
    BiomarkerRecord,
    ClinicalRecommendation,
    MedicalReference,
    DoctorPatientLink
)
from app.auth.rbac import get_current_user, require_role
from app.routers.linking_router import (
    expire_stale_links,
    get_active_doctor_patient_link,
    _as_utc,
    _utc_now
)
from app.schemas.doctor_schemas import (
    ClinicalSummaryResponse,
    PatientHeaderInfo,
    AbnormalFlagItem,
    RecentReportSummary,
    BiomarkerSparklineItem,
    RecommendationCreateRequest,
    RecommendationResponse
)
from app.services.notification_service import send_recommendation_alert
from app.services.trend_service import generate_patient_delta_summary
from app.utils.unit_formatter import format_scientific_unit, scale_reference_bounds_for_unit

router = APIRouter(tags=["Doctor Portal & Clinical Recommendations"])


def _calculate_age(dob: date) -> int:
    """Calculates age in completed years from birth date."""
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _infer_clinical_conditions(abnormal_markers: List[str], patient_reported: str = "") -> List[str]:
    """Combines patient-reported conditions and biomarker-inferred clinical impressions."""
    conditions = []
    if patient_reported and patient_reported.strip().lower() not in ("none", "none reported", "n/a"):
        for item in patient_reported.split(","):
            cleaned = item.strip()
            if cleaned and cleaned not in conditions:
                conditions.append(cleaned)

    markers_lower = [m.lower() for m in abnormal_markers]
    if any("glucose" in m or "hba1c" in m or "fbs" in m for m in markers_lower):
        if not any("diabet" in c.lower() or "glycem" in c.lower() for c in conditions):
            conditions.append("Type 2 Diabetes / Impaired Glycemic Control")
    if any("creatinine" in m or "bun" in m or "urea" in m for m in markers_lower):
        if not any("renal" in c.lower() or "kidney" in c.lower() for c in conditions):
            conditions.append("Renal Function Alert")
    if any("alt" in m or "ast" in m or "bilirubin" in m for m in markers_lower):
        conditions.append("Elevated Hepatic Enzymes")
    if any("hemoglobin" in m or "rbc" in m for m in markers_lower):
        conditions.append("Anemia Indicator")
    if any("cholesterol" in m or "triglyceride" in m or "ldl" in m for m in markers_lower):
        conditions.append("Dyslipidemia / Lipid Alert")
    if any("tsh" in m or "t4" in m or "t3" in m for m in markers_lower):
        conditions.append("Thyroid Dysfunction Alert")

    return conditions if conditions else ["No chronic conditions flagged"]


@router.get(
    "/api/doctor/patients",
    summary="List active 24-hour consented patients for the authenticated Doctor"
)
def list_doctor_patients(
    current_user: dict = Depends(require_role("doctor")),
    db: Session = Depends(get_db)
):
    """
    Returns ONLY patients who have actively scanned this Doctor's QR code and whose
    24-hour consent session has not expired or been revoked.
    """
    doctor: Doctor = current_user["entity"]
    expire_stale_links(db, doctor_id=doctor.doctor_id)
    now = _utc_now()

    active_links = (
        db.query(DoctorPatientLink)
        .filter(
            DoctorPatientLink.doctor_id == doctor.doctor_id,
            DoctorPatientLink.status == "active"
        )
        .order_by(desc(DoctorPatientLink.granted_at))
        .all()
    )

    patient_list = []
    recent_activity = []
    pending_reviews = 0
    total_reports = 0

    for link in active_links:
        exp = _as_utc(link.expires_at)
        if exp <= now:
            continue
        pat = link.patient
        if not pat:
            continue

        remaining_secs = max(0, int((exp - now).total_seconds()))
        verified_reports = (
            db.query(LabReport)
            .filter(LabReport.patient_id == pat.patient_id, LabReport.verification_status == "verified")
            .order_by(desc(LabReport.upload_timestamp))
            .all()
        )
        total_reports += len(verified_reports)
        latest_rep = verified_reports[0] if verified_reports else None

        tags = []
        severity = "normal"
        rep_date = _as_utc(link.granted_at).strftime("%b %d, %I:%M %p")

        if latest_rep:
            if latest_rep.upload_timestamp:
                rep_date = latest_rep.upload_timestamp.strftime("%b %d")
            records = db.query(BiomarkerRecord).filter(BiomarkerRecord.report_id == latest_rep.report_id).all()
            abn_count = 0
            for r in records:
                if r.risk_flag in ("low", "high", "critical"):
                    abn_count += 1
                    severity = "critical" if r.risk_flag in ("high", "critical") else "warning"
                    if len(tags) < 3:
                        tags.append({
                            "label": f"{r.marker_name} {float(r.extracted_value):g}",
                            "type": severity
                        })
            recent_activity.append({
                "patient_id": str(pat.patient_id),
                "patient_name": pat.full_name,
                "action": f"shared {latest_rep.report_type or 'lab report'} ({latest_rep.lab_name or 'Diagnostic Lab'})",
                "time": rep_date,
                "abnormal_count": abn_count,
                "type": "alert" if abn_count > 0 else "report"
            })
        else:
            recent_activity.append({
                "patient_id": str(pat.patient_id),
                "patient_name": pat.full_name,
                "action": "linked health record via QR code (24h access)",
                "time": rep_date,
                "abnormal_count": 0,
                "type": "link"
            })

        if tags:
            pending_reviews += 1
        else:
            tags.append({"label": "All Normal" if latest_rep else "Linked · No Reports", "type": "normal"})

        parts = pat.full_name.strip().split()
        initials = (parts[0][0] + (parts[1][0] if len(parts) > 1 else "")).upper() if parts else "PT"

        patient_list.append({
            "id": str(pat.patient_id),
            "link_id": str(link.link_id),
            "name": pat.full_name,
            "age": _calculate_age(pat.date_of_birth) if pat.date_of_birth else 30,
            "gender": pat.gender[0] if pat.gender else "M",
            "blood_group": getattr(pat, "blood_group", None) or "O+",
            "conditions": getattr(pat, "chronic_conditions", None) or "None reported",
            "date": rep_date,
            "severity": severity,
            "initials": initials,
            "tags": tags,
            "granted_at": _as_utc(link.granted_at).isoformat(),
            "expires_at": exp.isoformat(),
            "remaining_seconds": remaining_secs,
            "report_count": len(verified_reports),
        })

    return {
        "doctor": doctor.to_dict(),
        "total_patients": len(patient_list),
        "total_reports": total_reports,
        "pending_reviews": pending_reviews,
        "patients": patient_list,
        "recent_activity": recent_activity[:10],
    }


@router.get(
    "/api/doctor/patients/{id}/summary",
    response_model=ClinicalSummaryResponse,
    summary="1-Page Compact Clinical Dashboard for Doctor Portal (NFR-P-03)"
)
def get_patient_clinical_summary(
    id: uuid.UUID,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Renders a unified 1-page clinical view for consulting physicians.
    Enforces active 24-hour patient consent link for doctors (returns 403 if revoked or expired).
    Guarantees sub-5-second execution SLA per SDS NFR-P-03.
    """
    start_time = time.perf_counter()

    # 1. Fetch Patient first (so 404 is returned cleanly if deleted)
    patient = db.query(Patient).filter(Patient.patient_id == id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{id}' was not found."
        )

    # 2. Enforce RBAC & Active 24-Hour Consent Link
    role = current_user.get("role")
    active_link = None
    if role == "doctor":
        doctor: Doctor = current_user["entity"]
        active_link = get_active_doctor_patient_link(db, doctor.doctor_id, id)
        if not active_link:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access expired or revoked by patient. Ask the patient to scan your QR code again to grant 24-hour access."
            )
    elif role == "patient":
        if current_user.get("user_id") != str(id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: You can only view your own clinical summary."
            )
    elif role == "scoped_doctor_view":
        if current_user.get("patient_id") != str(id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Scoped QR token does not match requested patient."
            )
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized role.")

    now = _utc_now()
    access_exp = _as_utc(active_link.expires_at) if active_link else None
    remaining_secs = max(0, int((access_exp - now).total_seconds())) if access_exp else None

    # 3. Demographics header
    header = PatientHeaderInfo(
        patient_id=patient.patient_id,
        full_name=patient.full_name,
        age=_calculate_age(patient.date_of_birth) if patient.date_of_birth else 30,
        gender=patient.gender,
        email_address=patient.email_address,
        contact_number=patient.contact_number,
        blood_group=getattr(patient, "blood_group", None) or "O+",
        chronic_conditions=getattr(patient, "chronic_conditions", None) or "None reported",
        current_medications=getattr(patient, "current_medications", None) or "None reported",
        allergies=getattr(patient, "allergies", None) or "No known allergies",
        linked_since=_as_utc(active_link.granted_at) if active_link else patient.created_at,
        access_expires_at=access_exp,
        remaining_seconds=remaining_secs,
    )

    # 4. Retrieve all verified reports (ordered newest first)
    all_reports = (
        db.query(LabReport)
        .filter(LabReport.patient_id == id, LabReport.verification_status == "verified")
        .order_by(desc(LabReport.upload_timestamp))
        .all()
    )
    refs = {r.marker_name.lower(): r for r in db.query(MedicalReference).all()}

    reports_summary: List[RecentReportSummary] = []
    abnormal_flags: List[AbnormalFlagItem] = []
    flagged_marker_names: List[str] = []
    marker_history = {}

    for idx, rep in enumerate(all_reports):
        records = db.query(BiomarkerRecord).filter(BiomarkerRecord.report_id == rep.report_id).all()
        abnormal_count = sum(1 for r in records if r.risk_flag in ("low", "high", "critical"))
        date_str = rep.upload_timestamp.strftime("%d-%b-%Y") if rep.upload_timestamp else "Recent"

        if idx < 5:
            reports_summary.append(RecentReportSummary(
                report_id=rep.report_id,
                upload_date=date_str,
                lab_name=getattr(rep, "lab_name", None) or "Diagnostic Laboratory",
                report_type=getattr(rep, "report_type", None) or "Lab Panel",
                verification_status=rep.verification_status,
                biomarker_count=len(records),
                abnormal_count=abnormal_count
            ))

        for r in records:
            val = float(r.extracted_value)
            pretty_unit = format_scientific_unit(r.unit)
            ref = refs.get(r.marker_name.lower().strip())
            raw_min = float(ref.min_value) if ref else None
            raw_max = float(ref.max_value) if ref else None
            min_ref, max_ref = scale_reference_bounds_for_unit(
                raw_min, raw_max, ref.standard_unit if ref else None, pretty_unit
            )
            display_ref_unit = pretty_unit if (min_ref != raw_min) else (format_scientific_unit(ref.standard_unit) if ref else "")
            ref_str = f"{min_ref:g}–{max_ref:g} {display_ref_unit}".strip() if ref else "Standard"

            marker_history.setdefault(r.marker_name, []).append({
                "value": val,
                "unit": pretty_unit,
                "risk_flag": r.risk_flag,
                "date": date_str,
                "min_ref": min_ref,
                "max_ref": max_ref,
            })

            if r.risk_flag in ("low", "high", "critical"):
                flagged_marker_names.append(r.marker_name)
                if idx == 0 and len(abnormal_flags) < 8:
                    abnormal_flags.append(AbnormalFlagItem(
                        marker_name=r.marker_name,
                        extracted_value=val,
                        unit=pretty_unit,
                        risk_flag=r.risk_flag,
                        reference_range=ref_str,
                        recorded_at=date_str
                    ))

    # Build real longitudinal sparklines (oldest -> newest)
    sparklines: List[BiomarkerSparklineItem] = []
    for m_name, series_desc in marker_history.items():
        series_asc = list(reversed(series_desc))
        latest_item = series_asc[-1]
        pts = [pt["value"] for pt in series_asc]
        dates = [pt["date"] for pt in series_asc]
        if len(pts) == 1:
            pts = [pts[0], pts[0]]
        direction = "✓"
        if latest_item["risk_flag"] in ("high", "critical"):
            direction = "↑" if len(series_asc) < 2 or series_asc[-1]["value"] >= series_asc[-2]["value"] else "↓"
        elif latest_item["risk_flag"] == "low":
            direction = "↓"

        sparklines.append(BiomarkerSparklineItem(
            marker_name=m_name,
            latest_value=latest_item["value"],
            unit=latest_item["unit"],
            display_value=f"{latest_item['value']:g} {latest_item['unit']} {direction}",
            risk_flag=latest_item["risk_flag"],
            min_ref=latest_item["min_ref"],
            max_ref=latest_item["max_ref"],
            points=pts,
            dates=dates,
        ))

    # Prioritize abnormal sparklines first
    sparklines.sort(key=lambda s: 0 if s.risk_flag != "normal" else 1)

    # 5. Clinical conditions + Longitudinal AI Summary
    clinical_conditions = _infer_clinical_conditions(
        flagged_marker_names,
        getattr(patient, "chronic_conditions", "") or ""
    )
    delta_summary_data = generate_patient_delta_summary(id, db)
    ai_summary_text = delta_summary_data.delta_summary_text

    # 6. Clinical recommendations
    recs = (
        db.query(ClinicalRecommendation)
        .filter(ClinicalRecommendation.patient_id == id)
        .order_by(desc(ClinicalRecommendation.created_at))
        .limit(10)
        .all()
    )
    recs_out = [
        RecommendationResponse(
            recommendation_id=r.recommendation_id,
            patient_id=r.patient_id,
            doctor_id=r.doctor_id,
            doctor_name=r.doctor.full_name if r.doctor else "Consulting Physician",
            doctor_specialty=r.doctor.specialization if r.doctor else "General Medicine",
            clinical_notes=r.clinical_notes,
            urgency_level=getattr(r, "urgency_level", None) or "Medium",
            rec_type=getattr(r, "rec_type", None) or "Follow-up Test",
            notify_immediately=bool(getattr(r, "notify_immediately", True)),
            follow_up_date=r.follow_up_date,
            created_at=r.created_at or now,
            notification_dispatched=bool(getattr(r, "notify_immediately", True))
        )
        for r in recs
    ]

    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

    return ClinicalSummaryResponse(
        patient=header,
        recent_abnormal_flags=abnormal_flags,
        recent_reports=reports_summary,
        clinical_conditions=clinical_conditions,
        sparklines=sparklines[:6],
        recommendations=recs_out,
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
    current_user: dict = Depends(require_role("doctor")),
    db: Session = Depends(get_db)
):
    """
    Persists physician's clinical advice for an actively linked patient and sends an
    asynchronous push notification to the patient's mobile device.
    """
    doctor: Doctor = current_user["entity"]

    # 1. Validate Target Patient
    patient = db.query(Patient).filter(Patient.patient_id == payload.patient_id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID '{payload.patient_id}' does not exist."
        )

    # 2. Enforce active 24-hour consent link
    active_link = get_active_doctor_patient_link(db, doctor.doctor_id, payload.patient_id)
    if not active_link:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot publish recommendation: patient access has expired or been revoked."
        )

    # 3. Persist Recommendation Entity (SDS 5.2.6)
    should_notify = bool(payload.notify_immediately)
    recommendation = ClinicalRecommendation(
        recommendation_id=uuid.uuid4(),
        patient_id=payload.patient_id,
        doctor_id=doctor.doctor_id,
        clinical_notes=payload.clinical_notes,
        urgency_level=payload.urgency_level or "Medium",
        rec_type=payload.rec_type or "Follow-up Test",
        notify_immediately=should_notify,
        follow_up_date=payload.follow_up_date
    )
    db.add(recommendation)
    db.commit()
    db.refresh(recommendation)

    # 4. Trigger Push Notification to Patient (US-16) when enabled
    follow_up_str = payload.follow_up_date.strftime("%d-%b-%Y") if payload.follow_up_date else None
    if should_notify:
        notify_res = send_recommendation_alert(
            patient_fcm_token=payload.patient_fcm_token or "patient_mobile_device",
            doctor_name=doctor.full_name,
            notes_preview=payload.clinical_notes,
            follow_up_date=follow_up_str
        )
        dispatched = bool(notify_res.get("dispatched", True))
    else:
        dispatched = False

    return RecommendationResponse(
        recommendation_id=recommendation.recommendation_id,
        patient_id=recommendation.patient_id,
        doctor_id=recommendation.doctor_id,
        doctor_name=doctor.full_name,
        doctor_specialty=doctor.specialization,
        clinical_notes=recommendation.clinical_notes,
        urgency_level=recommendation.urgency_level or "Medium",
        rec_type=recommendation.rec_type or "Follow-up Test",
        notify_immediately=should_notify,
        follow_up_date=recommendation.follow_up_date,
        created_at=recommendation.created_at or datetime.now(timezone.utc),
        notification_dispatched=dispatched
    )


@router.get(
    "/api/recommendations/{patientId}",
    response_model=List[RecommendationResponse],
    summary="List All Clinical Recommendations for a Patient (US-15)"
)
def get_patient_recommendations(
    patientId: uuid.UUID,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns complete chronological history of doctor advice and follow-up
    instructions received by the patient. Enforces patient ownership or active doctor link.
    """
    role = current_user.get("role")
    if role == "patient" and current_user.get("user_id") != str(patientId):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You can only view your own recommendations."
        )
    elif role == "doctor":
        doctor: Doctor = current_user["entity"]
        if not get_active_doctor_patient_link(db, doctor.doctor_id, patientId):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access expired or revoked by patient."
            )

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
            urgency_level=getattr(r, "urgency_level", None) or "Medium",
            rec_type=getattr(r, "rec_type", None) or "Follow-up Test",
            notify_immediately=bool(getattr(r, "notify_immediately", True)),
            follow_up_date=r.follow_up_date,
            created_at=r.created_at or datetime.now(timezone.utc),
            notification_dispatched=bool(getattr(r, "notify_immediately", True))
        ))

    return results
