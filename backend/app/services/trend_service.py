"""
HealthSync Longitudinal Trends & Delta Summary Analytics Service
Computes multi-month biomarker trajectories, range filtering (3M, 6M, 1Y, ALL),
threshold comparisons, and plain-language delta health summaries (US-09, US-10).
"""

from typing import List, Optional, Tuple
from uuid import UUID
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc

from database.models import Patient, LabReport, BiomarkerRecord, MedicalReference
from app.utils.unit_formatter import format_scientific_unit
from app.schemas.triage_schemas import (
    BiomarkerTrendResponse,
    TrendSeriesPoint,
    ReferenceRangeInfo,
    DeltaSummaryResponse
)


def get_biomarker_time_series(
    patient_id: UUID,
    marker_name: str,
    range_filter: str,
    db: Session
) -> BiomarkerTrendResponse:
    """
    Builds chronological observations for GraphVisualization component (US-09).
    Filters by temporal window (3M, 6M, 1Y, ALL) and overlays target reference boundaries.
    """
    # 1. Fetch reference threshold
    med_ref = (
        db.query(MedicalReference)
        .filter(MedicalReference.marker_name.ilike(f"%{marker_name}%"))
        .first()
    )
    if not med_ref:
        # Fallback reference range if not explicitly in table
        ref_info = ReferenceRangeInfo(
            min_value=70.0,
            max_value=100.0,
            standard_unit="mg/dL",
            assoc_specialty="General Medicine"
        )
        canonical_name = marker_name
    else:
        ref_info = ReferenceRangeInfo(
            min_value=float(med_ref.min_value),
            max_value=float(med_ref.max_value),
            standard_unit=format_scientific_unit(med_ref.standard_unit),
            assoc_specialty=med_ref.assoc_specialty
        )
        canonical_name = med_ref.marker_name

    # 2. Compute date cutoff
    now = datetime.now(timezone.utc)
    rf = (range_filter or "all").upper()
    cutoff_date = None
    if rf == "3M":
        cutoff_date = now - timedelta(days=90)
    elif rf == "6M":
        cutoff_date = now - timedelta(days=180)
    elif rf == "1Y":
        cutoff_date = now - timedelta(days=365)

    # 3. Query historical records for verified reports
    query = (
        db.query(BiomarkerRecord, LabReport.upload_timestamp)
        .join(LabReport, BiomarkerRecord.report_id == LabReport.report_id)
        .filter(
            LabReport.patient_id == patient_id,
            LabReport.verification_status == "verified",
            BiomarkerRecord.marker_name.ilike(f"%{canonical_name}%")
        )
    )

    if cutoff_date:
        query = query.filter(LabReport.upload_timestamp >= cutoff_date)

    query = query.order_by(asc(LabReport.upload_timestamp))
    results = query.all()

    points: List[TrendSeriesPoint] = []
    for rec, upload_ts in results:
        points.append(TrendSeriesPoint(
            record_id=str(rec.record_id),
            timestamp=upload_ts.isoformat() if upload_ts else now.isoformat(),
            value=float(rec.extracted_value),
            unit=format_scientific_unit(rec.unit),
            risk_flag=rec.risk_flag
        ))

    # 4. Compute delta indicator text
    current_val = points[-1].value if points else None
    current_flag = points[-1].risk_flag if points else None
    delta_text = None

    if len(points) >= 2:
        first_pt = points[0]
        last_pt = points[-1]
        diff = round(last_pt.value - first_pt.value, 2)
        diff_str = f"+{diff}" if diff > 0 else f"{diff}"
        
        # Calculate time span in months/days
        t0 = datetime.fromisoformat(first_pt.timestamp.replace("Z", "+00:00"))
        t1 = datetime.fromisoformat(last_pt.timestamp.replace("Z", "+00:00"))
        days_span = max(1, (t1 - t0).days)
        months_span = max(1, round(days_span / 30))

        if abs(diff) < 0.05:
            delta_text = f"Stable across {months_span} month{'s' if months_span > 1 else ''}"
        elif diff > 0:
            delta_text = f"▲ {diff_str} {ref_info.standard_unit} over {months_span} month{'s' if months_span > 1 else ''}"
        else:
            delta_text = f"▼ {diff_str} {ref_info.standard_unit} over {months_span} month{'s' if months_span > 1 else ''}"

    return BiomarkerTrendResponse(
        patient_id=str(patient_id),
        marker_name=canonical_name,
        standard_unit=ref_info.standard_unit,
        reference_range=ref_info,
        current_value=current_val,
        current_flag=current_flag,
        delta_text=delta_text,
        series=points
    )


def generate_patient_delta_summary(
    patient_id: UUID,
    db: Session
) -> DeltaSummaryResponse:
    """
    Generates a natural-language clinical delta summary across a patient's historical records (US-10).
    Requires >= 3 reports to establish a longitudinal baseline.
    """
    # 1. Count verified reports
    reports = (
        db.query(LabReport)
        .filter(LabReport.patient_id == patient_id, LabReport.verification_status == "verified")
        .order_by(asc(LabReport.upload_timestamp))
        .all()
    )
    report_count = len(reports)

    if report_count == 0:
        return DeltaSummaryResponse(
            patient_id=str(patient_id),
            report_count=0,
            delta_summary_text="No verified laboratory reports found. Upload and confirm lab reports to generate health trend insights.",
            updated_at=datetime.now(timezone.utc).isoformat()
        )

    if report_count < 3:
        # Fewer than 3 reports: provide initial baseline message
        latest_report = reports[-1]
        latest_markers = (
            db.query(BiomarkerRecord)
            .filter(BiomarkerRecord.report_id == latest_report.report_id)
            .all()
        )
        abnormal = [f"{b.marker_name} ({b.extracted_value} {b.unit})" for b in latest_markers if b.risk_flag != "normal"]
        
        if abnormal:
            text = (
                f"You currently have {report_count} verified report{'s' if report_count > 1 else ''}. "
                f"Recent elevated/abnormal values include: {', '.join(abnormal)}. "
                f"A full longitudinal delta trajectory will activate once 3 reports are on file."
            )
        else:
            text = (
                f"You currently have {report_count} verified report{'s' if report_count > 1 else ''}. "
                "All recent biomarkers are within normal reference limits. "
                "Full delta trajectory analysis will activate once 3 reports are recorded."
            )

        return DeltaSummaryResponse(
            patient_id=str(patient_id),
            report_count=report_count,
            delta_summary_text=text,
            updated_at=datetime.now(timezone.utc).isoformat()
        )

    # 2. Full longitudinal delta analysis (>= 3 reports)
    def _normalize_dt(dt):
        if not dt:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    t_start = _normalize_dt(reports[0].upload_timestamp)
    t_end = _normalize_dt(reports[-1].upload_timestamp)
    days = max(1, (t_end - t_start).days) if t_start and t_end else 90
    months = max(1, round(days / 30))

    # Fetch all records across reports
    all_records = (
        db.query(BiomarkerRecord, LabReport.upload_timestamp)
        .join(LabReport, BiomarkerRecord.report_id == LabReport.report_id)
        .filter(LabReport.patient_id == patient_id, LabReport.verification_status == "verified")
        .order_by(asc(LabReport.upload_timestamp))
        .all()
    )

    # Group by marker name
    marker_history = {}
    for rec, ts in all_records:
        marker_history.setdefault(rec.marker_name, []).append((float(rec.extracted_value), rec.unit, rec.risk_flag))

    findings = []
    # Check HbA1c
    for m in ["HbA1c", "Glycated Hemoglobin"]:
        if m in marker_history and len(marker_history[m]) >= 2:
            first_v = marker_history[m][0][0]
            last_v = marker_history[m][-1][0]
            if last_v > first_v:
                findings.append(f"your HbA1c rose from {first_v}% to {last_v}%")
            elif last_v < first_v:
                findings.append(f"your HbA1c improved from {first_v}% to {last_v}%")
            break

    # Check Creatinine
    for m in ["Serum Creatinine", "Creatinine"]:
        if m in marker_history:
            last_v, unit, flag = marker_history[m][-1]
            if flag in ("high", "critical"):
                findings.append(f"serum creatinine is above reference range at {last_v} {unit}")
            break

    # Check Glucose
    for m in ["Fasting Blood Sugar (FBS)", "Fasting Glucose", "FBS"]:
        if m in marker_history and len(marker_history[m]) >= 2:
            first_v = marker_history[m][0][0]
            last_v = marker_history[m][-1][0]
            diff = round(last_v - first_v, 1)
            if abs(diff) >= 5:
                direction = "increased" if diff > 0 else "decreased"
                findings.append(f"fasting glucose {direction} by {abs(diff)} mg/dL")
            break

    # Check Hemoglobin
    for m in ["Hemoglobin"]:
        if m in marker_history:
            last_v, unit, flag = marker_history[m][-1]
            if flag == "low":
                findings.append(f"hemoglobin remains slightly low at {last_v} {unit}")
            elif flag == "normal":
                findings.append(f"hemoglobin is stable at {last_v} {unit}")
            break

    # Check Lipids (Cholesterol)
    for m in ["Total Cholesterol", "LDL Cholesterol"]:
        if m in marker_history:
            last_v, unit, flag = marker_history[m][-1]
            if flag in ("high", "critical"):
                findings.append(f"{m.lower()} is elevated at {last_v} {unit}")
            break

    if findings:
        delta_narrative = (
            f"Over {months} months across {report_count} diagnostic reports, "
            + ", and ".join(findings)
            + ". Worth a clinical check-in with your consulting physician."
        )
    else:
        delta_narrative = (
            f"Over {months} months across {report_count} diagnostic reports, "
            "your biomarker trajectories remain steady with no critical fluctuations detected."
        )

    return DeltaSummaryResponse(
        patient_id=str(patient_id),
        report_count=report_count,
        delta_summary_text=delta_narrative,
        updated_at=datetime.now(timezone.utc).isoformat()
    )
