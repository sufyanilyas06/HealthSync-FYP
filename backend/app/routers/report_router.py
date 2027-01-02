"""
HealthSync Report Ingestion & Verification Router
Implements POST /api/reports/upload (with OpenCV Quality Gate & PaddleOCR candidate extraction)
and PUT /api/reports/{id}/verify (transactional Human-in-the-Loop commitment per NFR-C-01).
"""

import os
import uuid
from datetime import datetime, timezone
from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc

from database.connection import get_db
from database.models import Patient, LabReport, BiomarkerRecord, MedicalReference, ClinicalRecommendation, Doctor
from app.auth.rbac import get_current_user
from app.routers.linking_router import get_active_doctor_patient_link
from app.schemas.report_schemas import (
    ReportUploadResponse,
    ReportVerifyRequest,
    ReportVerifyResponse,
    SavedBiomarkerRecord,
    LabReportDetailResponse
)
from app.services.image_preprocessor import (
    check_image_legibility,
    load_image_from_bytes
)
from app.services.ocr_service import analyze_lab_report_image, NotALabReportError
from app.utils.unit_formatter import format_scientific_unit, scale_reference_bounds_for_unit

router = APIRouter(prefix="/api", tags=["Report Ingestion & Verification (HITL)"])

# Local uploads directory for diagnostic scans
UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads", "reports"))
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post(
    "/reports/upload",
    response_model=ReportUploadResponse,
    status_code=status.HTTP_200_OK,
    summary="Upload diagnostic lab report image, run legibility check and PaddleOCR extraction"
)
async def upload_lab_report(
    patient_id: UUID = Form(..., description="UUID of owning patient"),
    file: UploadFile = File(..., description="Report image file (PNG, JPG, JPEG)"),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Executes the report upload pipeline (SDS Section 3.1.2 & US-06):
    1. Enforces patient JWT ownership.
    2. Reads image binary and validates format.
    3. Runs OpenCV blur & resolution gate (Laplacian variance check).
    4. Saves image scan to storage and creates pending Lab_Report record.
    5. Executes PaddleOCR + Tabular parser.
    6. Returns candidate biomarkers to client for Human-in-the-Loop review (NFR-C-01).
    """
    if current_user.get("role") == "patient" and current_user.get("user_id") != str(patient_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You can only upload lab reports to your own health record."
        )
    # 1. Verify patient exists
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID {patient_id} not found."
        )

    # 2. Read bytes and decode
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty."
        )

    img_cv = load_image_from_bytes(image_bytes)
    if img_cv is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unable to decode image. Please upload a valid PNG or JPEG image."
        )

    # 3. Quality / Clarity Gate (Laplacian Variance)
    is_valid, blur_score, quality_msg = check_image_legibility(img_cv, blur_threshold=85.0)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "QualityGateFailed",
                "blur_score": blur_score,
                "message": quality_msg
            }
        )

    # 4. Hybrid Vision AI + Strict OCR Lab Report Gate (BEFORE saving to disk/DB!)
    # Rejects selfies, random objects, receipts, CNICs, and unreadable images cleanly with 422.
    try:
        analysis = analyze_lab_report_image(img_cv)
    except NotALabReportError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error": "NotALabReport",
                "detected_type": exc.detected_type,
                "message": exc.message,
            }
        ) from exc

    candidate_biomarkers = analysis["biomarkers"]
    detected_lab_name = analysis.get("lab_name") or "Diagnostic Laboratory"
    detected_report_type = analysis.get("report_type") or "Blood Test"
    extraction_engine = analysis.get("extraction_engine") or "tesseract_strict"
    overall_confidence = float(analysis.get("overall_confidence") or 0.90)

    # Cross-check extracted biomarkers against report's OWN printed reference range first,
    # falling back to canonical MedicalReference only when printed range is absent or units match
    # (prevents unit mismatches like Platelets 125 x10^9/L vs 150000-450000 /mcL).
    refs = {r.marker_name.lower(): r for r in db.query(MedicalReference).all()}
    for item in candidate_biomarkers:
        val = float(item.extracted_value)
        used_printed_range = False
        if item.reference_range:
            try:
                parts = [p.strip() for p in item.reference_range.replace("–", "-").split("-")]
                if len(parts) == 2:
                    p_min = float(parts[0])
                    p_max = float(parts[1])
                    if p_max > p_min:
                        if val < p_min:
                            item.risk_flag = "low"
                        elif val > p_max * 1.8:
                            item.risk_flag = "critical"
                        elif val > p_max:
                            item.risk_flag = "high"
                        else:
                            item.risk_flag = "normal"
                        used_printed_range = True
            except Exception:
                pass

        if not used_printed_range:
            ref = refs.get(item.marker_name.lower().strip())
            if ref:
                ref_unit = (ref.standard_unit or "").strip().lower()
                item_unit = (item.unit or "").strip().lower()
                units_compatible = (not ref_unit) or (not item_unit) or (ref_unit == item_unit)
                if units_compatible:
                    min_v = float(ref.min_value)
                    max_v = float(ref.max_value)
                    if not item.reference_range:
                        item.reference_range = f"{min_v:g} - {max_v:g}"
                    if val < min_v:
                        item.risk_flag = "low"
                    elif val > max_v * 1.8:
                        item.risk_flag = "critical"
                    elif val > max_v:
                        item.risk_flag = "high"
                    else:
                        item.risk_flag = "normal"

    # 5. Save verified lab scan image to disk
    report_uuid = uuid.uuid4()
    file_ext = os.path.splitext(file.filename)[1] if file.filename else ".png"
    if not file_ext:
        file_ext = ".png"
    saved_filename = f"{patient_id}_{report_uuid.hex[:8]}{file_ext}"
    saved_filepath = os.path.join(UPLOAD_DIR, saved_filename)

    with open(saved_filepath, "wb") as f:
        f.write(image_bytes)

    image_url = f"/api/reports/images/{saved_filename}"

    # 6. Persist pending Lab_Report record (HITL: 0 BiomarkerRecords committed yet!)
    new_report = LabReport(
        report_id=report_uuid,
        patient_id=patient_id,
        image_url=image_url,
        verification_status="pending",
        lab_name=detected_lab_name,
        report_type=detected_report_type,
    )
    db.add(new_report)
    db.commit()
    db.refresh(new_report)

    # 7. Deliver real extracted candidates to client ValidationUI without committing BiomarkerRecords
    return ReportUploadResponse(
        report_id=str(new_report.report_id),
        patient_id=str(patient_id),
        image_url=image_url,
        extracted_biomarkers=candidate_biomarkers,
        blur_score=blur_score,
        lab_name=detected_lab_name,
        report_type=detected_report_type,
        extraction_engine=extraction_engine,
        overall_confidence=overall_confidence,
        status="pending_verification",
        disclaimer=(
            "Review and verify extracted biomarker values below. "
            "Nothing is permanently saved until you confirm."
        )
    )


@router.put(
    "/reports/{id}/verify",
    response_model=ReportVerifyResponse,
    status_code=status.HTTP_200_OK,
    summary="Human-in-the-Loop (HITL) confirmation: Persist verified biomarker observations"
)
async def verify_and_commit_report(
    id: UUID,
    request: ReportVerifyRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Realizes US-07 and enforces NFR-C-01:
    Only commits biomarker observations once the patient explicitly confirms
    or edits candidate values in the ValidationUI.
    Performs transactional insert into Biomarker_Record and updates Lab_Report.verification_status.
    """
    if not request.confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification rejected: Explicit confirmation flag (confirm: true) is required to commit records."
        )

    # Find the report
    report = db.query(LabReport).filter(LabReport.report_id == id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lab report with ID {id} not found."
        )
    if current_user.get("role") == "patient" and str(report.patient_id) != current_user.get("user_id"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You can only verify your own lab reports."
        )

    try:
        # Clear any prior records for idempotency
        db.query(BiomarkerRecord).filter(BiomarkerRecord.report_id == id).delete()

        # Load reference ranges for dynamic risk flag recalculation on user edits
        refs = {r.marker_name.lower(): r for r in db.query(MedicalReference).all()}

        saved_records = []
        for item in (request.edited_biomarkers or []):
            rec_id = uuid.uuid4()
            flag = item.risk_flag
            ref = refs.get(item.marker_name.lower().strip())
            if ref:
                min_v = float(ref.min_value)
                max_v = float(ref.max_value)
                val = float(item.extracted_value)
                if val < min_v:
                    flag = "low"
                elif val > max_v * 1.8:
                    flag = "critical"
                elif val > max_v:
                    flag = "high"
                else:
                    flag = "normal"

            record = BiomarkerRecord(
                record_id=rec_id,
                report_id=id,
                marker_name=item.marker_name,
                extracted_value=item.extracted_value,
                unit=item.unit,
                risk_flag=flag
            )
            db.add(record)
            saved_records.append(SavedBiomarkerRecord(
                record_id=str(rec_id),
                marker_name=item.marker_name,
                extracted_value=item.extracted_value,
                unit=item.unit,
                risk_flag=flag
            ))

        # Update report status to 'verified' and store metadata
        report.verification_status = "verified"
        if request.lab_name:
            report.lab_name = request.lab_name
        if request.report_type:
            report.report_type = request.report_type
        db.commit()

        return ReportVerifyResponse(
            status="success",
            report_id=str(id),
            verification_status="verified",
            saved_records_count=len(saved_records),
            saved_records=saved_records,
            message="Verified observations successfully persisted to longitudinal medical database."
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database transactional commit failed: {str(e)}"
        )


@router.get(
    "/reports/{id}",
    response_model=LabReportDetailResponse,
    summary="Fetch lab report details and its verified biomarkers"
)
async def get_lab_report_detail(
    id: UUID,
    db: Session = Depends(get_db)
):
    """Retrieves single report by ID along with its verified biomarker records."""
    report = db.query(LabReport).filter(LabReport.report_id == id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lab report {id} not found."
        )

    biomarkers = [
        SavedBiomarkerRecord(
            record_id=str(b.record_id),
            marker_name=b.marker_name,
            extracted_value=float(b.extracted_value),
            unit=b.unit,
            risk_flag=b.risk_flag
        ) for b in report.biomarkers
    ]

    return LabReportDetailResponse(
        report_id=str(report.report_id),
        patient_id=str(report.patient_id),
        image_url=report.image_url,
        upload_timestamp=report.upload_timestamp.isoformat() if report.upload_timestamp else "",
        verification_status=report.verification_status,
        biomarkers=biomarkers
    )


@router.get("/reports/images/{filename}", include_in_schema=False)
async def get_report_image(filename: str):
    """Serves uploaded report images."""
    filepath = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Image scan not found.")
    return FileResponse(filepath)


@router.get(
    "/patients/{patient_id}/dashboard",
    summary="Fetch complete live patient dashboard data (profile, health score, alerts, reports, trends, recommendations)"
)
async def get_patient_dashboard_data(
    patient_id: UUID,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Aggregates live database records for the Patient Mobile Dashboard, Trends, and Timeline screens.
    Enforces strict JWT ownership (or active 24h doctor consent link).
    """
    from app.services.trend_service import generate_patient_delta_summary

    role = current_user.get("role")
    if role == "patient" and current_user.get("user_id") != str(patient_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Cannot access another patient's dashboard.")
    elif role == "doctor":
        if not get_active_doctor_patient_link(db, current_user["entity"].doctor_id, patient_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access expired or revoked by patient.")

    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found."
        )

    # Fetch all verified reports ordered newest first
    verified_reports = (
        db.query(LabReport)
        .filter(LabReport.patient_id == patient_id, LabReport.verification_status == "verified")
        .order_by(desc(LabReport.upload_timestamp))
        .all()
    )

    refs = {r.marker_name.lower(): r for r in db.query(MedicalReference).all()}

    total_biomarkers = 0
    latest_report_payload = None
    abnormal_alerts = []
    marker_history = {}  # marker_name -> list of {value, unit, flag, date, min, max}

    for idx, rep in enumerate(verified_reports):
        records = db.query(BiomarkerRecord).filter(BiomarkerRecord.report_id == rep.report_id).all()
        total_biomarkers += len(records)
        rep_date_str = rep.upload_timestamp.strftime("%b %d, %Y") if rep.upload_timestamp else "Recent"

        rep_biomarkers = []
        abn_count = 0
        norm_count = 0

        for r in records:
            val = float(r.extracted_value)
            pretty_unit = format_scientific_unit(r.unit)
            ref = refs.get(r.marker_name.lower().strip())
            raw_min = float(ref.min_value) if ref else 0.0
            raw_max = float(ref.max_value) if ref else 100.0
            min_ref, max_ref = scale_reference_bounds_for_unit(
                raw_min, raw_max, ref.standard_unit if ref else None, pretty_unit
            )
            ref_str = f"{min_ref:g}–{max_ref:g}" if ref else "Standard"

            if r.risk_flag in ("low", "high", "critical"):
                abn_count += 1
                if idx == 0:
                    abnormal_alerts.append({
                        "marker_name": r.marker_name,
                        "value": f"{val:g} {pretty_unit}",
                        "raw_value": val,
                        "unit": pretty_unit,
                        "reference_range": ref_str,
                        "risk_flag": r.risk_flag,
                    })
            else:
                norm_count += 1

            rep_biomarkers.append({
                "record_id": str(r.record_id),
                "marker_name": r.marker_name,
                "extracted_value": val,
                "unit": pretty_unit,
                "risk_flag": r.risk_flag,
                "reference_range": ref_str,
                "min_ref": min_ref,
                "max_ref": max_ref,
            })

            marker_history.setdefault(r.marker_name, []).append({
                "value": val,
                "unit": pretty_unit,
                "risk_flag": r.risk_flag,
                "date": rep_date_str,
                "timestamp": rep.upload_timestamp.isoformat() if rep.upload_timestamp else "",
                "min_ref": min_ref,
                "max_ref": max_ref,
            })

        if idx == 0:
            latest_report_payload = {
                "report_id": str(rep.report_id),
                "date": rep_date_str,
                "upload_timestamp": rep.upload_timestamp.isoformat() if rep.upload_timestamp else "",
                "lab_name": getattr(rep, "lab_name", None) or "Diagnostic Laboratory",
                "report_type": getattr(rep, "report_type", None) or "Blood & Diagnostic Panel",
                "total_count": len(records),
                "abnormal_count": abn_count,
                "normal_count": norm_count,
                "biomarkers": rep_biomarkers,
            }

    # Compute dynamic health score
    if not verified_reports:
        health_score = None
        health_status = "No Reports Yet"
        health_subtitle = "Upload your first lab report to calculate your Health Score"
    else:
        latest_total = latest_report_payload["total_count"] if latest_report_payload else 1
        latest_abn = latest_report_payload["abnormal_count"] if latest_report_payload else 0
        penalty = int((latest_abn / max(latest_total, 1)) * 45)
        health_score = max(40, min(98, 96 - penalty))
        if health_score >= 85:
            health_status = "● Optimal"
        elif health_score >= 70:
            health_status = "● Fair"
        else:
            health_status = "● Needs Attention"
        health_subtitle = f"Based on {total_biomarkers} biomarkers · Updated {latest_report_payload['date']}"

    # Build sparkline & trend items (chronological oldest -> newest)
    sparklines = []
    for m_name, series_desc in marker_history.items():
        series_asc = list(reversed(series_desc))
        latest_item = series_asc[-1]
        points = [pt["value"] for pt in series_asc]
        if len(points) == 1:
            points = [points[0], points[0]]
        direction = "✓"
        if latest_item["risk_flag"] in ("high", "critical"):
            direction = "↑" if len(series_asc) < 2 or series_asc[-1]["value"] >= series_asc[-2]["value"] else "↓"
        elif latest_item["risk_flag"] == "low":
            direction = "↓"

        sparklines.append({
            "marker_name": m_name,
            "latest_value": latest_item["value"],
            "unit": latest_item["unit"],
            "display_value": f"{latest_item['value']:g} {direction}",
            "risk_flag": latest_item["risk_flag"],
            "min_ref": latest_item["min_ref"],
            "max_ref": latest_item["max_ref"],
            "points": points,
            "series": series_asc,
        })

    # AI Longitudinal Summary
    if verified_reports:
        delta_res = generate_patient_delta_summary(patient_id, db)
        ai_summary_text = delta_res.delta_summary_text
    else:
        ai_summary_text = (
            "Welcome to HealthSync! Once you scan or upload your first laboratory report, "
            "our AI Triage & Trend engine will automatically analyze your biomarkers and generate personalized longitudinal insights here."
        )

    # Latest Doctor Recommendation
    recs = (
        db.query(ClinicalRecommendation)
        .filter(ClinicalRecommendation.patient_id == patient_id)
        .order_by(desc(ClinicalRecommendation.created_at))
        .all()
    )
    recs_payload = []
    for r in recs:
        doc = r.doctor
        doc_name = doc.full_name if doc else "Consulting Physician"
        raw_urgency = (getattr(r, "urgency_level", None) or "Medium").strip()
        recs_payload.append({
            "recommendation_id": str(r.recommendation_id),
            "doctor_name": doc_name,
            "specialty": doc.specialization if doc else "Clinical Specialist",
            "clinical_notes": r.clinical_notes,
            "rec_type": getattr(r, "rec_type", None) or "Follow-up Test",
            "urgency_level": raw_urgency,
            "urgency": raw_urgency.upper(),
            "notify_immediately": bool(getattr(r, "notify_immediately", True)),
            "follow_up_date": r.follow_up_date.isoformat() if r.follow_up_date else None,
            "created_at": r.created_at.strftime("%b %d, %Y") if r.created_at else "Recent",
        })

    return {
        "patient": patient.to_dict(),
        "health_score": health_score,
        "health_status": health_status,
        "health_subtitle": health_subtitle,
        "total_reports": len(verified_reports),
        "total_biomarkers": total_biomarkers,
        "abnormal_alerts": abnormal_alerts,
        "latest_report": latest_report_payload,
        "ai_summary": ai_summary_text,
        "sparklines": sparklines,
        "recommendations": recs_payload,
    }


@router.get(
    "/patients/{patient_id}/reports",
    summary="Fetch all verified lab reports and recommendations for patient timeline"
)
async def get_patient_reports_history(
    patient_id: UUID,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Returns chronological list of verified lab reports and clinical recommendations."""
    role = current_user.get("role")
    if role == "patient" and current_user.get("user_id") != str(patient_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: Cannot access another patient's reports.")
    elif role == "doctor":
        if not get_active_doctor_patient_link(db, current_user["entity"].doctor_id, patient_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access expired or revoked by patient.")
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found."
        )

    reports = (
        db.query(LabReport)
        .filter(LabReport.patient_id == patient_id, LabReport.verification_status == "verified")
        .order_by(desc(LabReport.upload_timestamp))
        .all()
    )

    recs = (
        db.query(ClinicalRecommendation)
        .filter(ClinicalRecommendation.patient_id == patient_id)
        .order_by(desc(ClinicalRecommendation.created_at))
        .all()
    )

    return {
        "patient_id": str(patient_id),
        "reports": [r.to_dict() for r in reports],
        "recommendations": [rec.to_dict() for rec in recs]
    }
