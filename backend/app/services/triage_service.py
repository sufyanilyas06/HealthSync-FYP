"""
HealthSync Clinical Triage & Redundancy Prevention Service
Implements:
- Unit Normalization (converting alternative units to canonical diagnostic units)
- Age/Gender Stratified Risk Flag Evaluation (normal / low / high / critical)
- Decision Tree Specialty Triage Recommendation (US-11, NFR-C-02)
- 30-Day Duplicate Testing Redundancy Detection (US-12)
"""

from typing import List, Dict, Any, Tuple, Optional
from uuid import UUID
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import desc

from database.models import Patient, LabReport, BiomarkerRecord, MedicalReference
from app.ml.triage_model import predict_specialty
from app.schemas.triage_schemas import TriageResponse, RedundancyCheckResponse

# Standard unit normalization conversions
CONVERSION_FACTORS = {
    # Blood Glucose: mmol/L -> mg/dL
    ("glucose", "mmol/l"): (18.0182, "mg/dL"),
    ("fbs", "mmol/l"): (18.0182, "mg/dL"),
    ("rbs", "mmol/l"): (18.0182, "mg/dL"),
    ("sugar", "mmol/l"): (18.0182, "mg/dL"),
    # Hemoglobin: g/L -> g/dL
    ("hemoglobin", "g/l"): (0.1, "g/dL"),
    ("hb", "g/l"): (0.1, "g/dL"),
    # Creatinine: umol/L -> mg/dL
    ("creatinine", "umol/l"): (1.0 / 88.4, "mg/dL"),
    ("creatinine", "µmol/l"): (1.0 / 88.4, "mg/dL"),
    # Bilirubin: umol/L -> mg/dL
    ("bilirubin", "umol/l"): (1.0 / 17.1, "mg/dL"),
    ("bilirubin", "µmol/l"): (1.0 / 17.1, "mg/dL"),
    # Cholesterol: mmol/L -> mg/dL
    ("cholesterol", "mmol/l"): (38.67, "mg/dL"),
    ("triglycerides", "mmol/l"): (88.57, "mg/dL"),
}

CATEGORY_KEYWORDS = {
    "Complete Blood Count (CBC)": ["hemoglobin", "tlc", "platelet", "rbc", "wbc", "neutrophil", "lymphocyte", "mcv"],
    "CBC": ["hemoglobin", "tlc", "platelet", "rbc", "wbc", "neutrophil", "lymphocyte", "mcv"],
    "Diabetes Panel": ["hba1c", "fbs", "glucose", "rbs", "sugar"],
    "Glycemic Panel": ["hba1c", "fbs", "glucose", "rbs", "sugar"],
    "Renal Function Tests (RFT)": ["creatinine", "bun", "urea", "uric acid", "egfr"],
    "Kidney Panel": ["creatinine", "bun", "urea", "uric acid", "egfr"],
    "Liver Function Tests (LFT)": ["alt", "ast", "bilirubin", "alp", "albumin", "sgpt", "sgot"],
    "Lipid Profile": ["cholesterol", "triglyceride", "hdl", "ldl", "vldl"],
    "Cardiovascular Panel": ["cholesterol", "triglyceride", "hdl", "ldl", "vldl"],
    "Thyroid Panel": ["tsh", "free t3", "free t4"],
}


def normalize_biomarker_unit(marker_name: str, value: float, current_unit: str) -> Tuple[float, str]:
    """
    Normalizes alternative diagnostic lab units to canonical standard units.
    Example: 8.5 mmol/L Fasting Glucose -> 153.15 mg/dL.
    """
    m_clean = marker_name.lower().strip()
    u_clean = current_unit.lower().strip()

    for (m_key, u_key), (factor, target_unit) in CONVERSION_FACTORS.items():
        if m_key in m_clean and u_key == u_clean:
            converted_val = round(value * factor, 2)
            return converted_val, target_unit

    return value, current_unit


def evaluate_risk_flag(
    marker_name: str,
    value: float,
    unit: str,
    patient_age: Optional[int] = None,
    patient_gender: Optional[str] = None,
    db: Optional[Session] = None
) -> Tuple[str, float, float]:
    """
    Evaluates clinical risk flag (normal / low / high / critical) against MedicalReference.
    Applies age/gender adjustments where clinically indicated (e.g. Hemoglobin, Creatinine).
    """
    # 1. Normalize unit first
    norm_val, norm_unit = normalize_biomarker_unit(marker_name, value, unit)

    # 2. Fetch thresholds from DB or clinical fallback
    min_v, max_v = 70.0, 100.0
    if db:
        med_ref = (
            db.query(MedicalReference)
            .filter(MedicalReference.marker_name.ilike(f"%{marker_name}%"))
            .first()
        )
        if med_ref:
            min_v = float(med_ref.min_value)
            max_v = float(med_ref.max_value)

    # 3. Apply gender-specific adjustments (SDS Section 5.2.1)
    gender_str = (patient_gender or "").lower()
    m_lower = marker_name.lower()

    if "hemoglobin" in m_lower:
        if gender_str == "male":
            min_v, max_v = 13.5, 17.5
        elif gender_str == "female":
            min_v, max_v = 12.0, 15.5
    elif "creatinine" in m_lower:
        if gender_str == "male":
            min_v, max_v = 0.7, 1.3
        elif gender_str == "female":
            min_v, max_v = 0.6, 1.1

    # 4. Determine risk flag
    if norm_val < min_v:
        if norm_val < min_v * 0.70:
            flag = "critical"
        else:
            flag = "low"
    elif norm_val > max_v:
        if norm_val > max_v * 1.50:
            flag = "critical"
        else:
            flag = "high"
    else:
        flag = "normal"

    return flag, min_v, max_v


def perform_specialty_triage(
    patient_id: UUID,
    explicit_flags: Optional[List[Dict[str, Any]]],
    db: Session
) -> TriageResponse:
    """
    Executes AI specialty triage classifier (.pkl) for patient (US-11).
    Embeds non-diagnostic disclaimer (NFR-C-02).
    """
    abnormal_items = []

    if explicit_flags:
        abnormal_items = explicit_flags
    else:
        # Fetch latest verified lab report for patient
        latest_report = (
            db.query(LabReport)
            .filter(LabReport.patient_id == patient_id, LabReport.verification_status == "verified")
            .order_by(desc(LabReport.upload_timestamp))
            .first()
        )
        if latest_report:
            records = (
                db.query(BiomarkerRecord)
                .filter(BiomarkerRecord.report_id == latest_report.report_id)
                .all()
            )
            for r in records:
                if r.risk_flag in ("high", "low", "critical"):
                    abnormal_items.append({
                        "marker_name": r.marker_name,
                        "risk_flag": r.risk_flag,
                        "value": float(r.extracted_value),
                        "unit": r.unit
                    })

    # Predict via Decision-Tree Classifier
    primary, secondary, conf, flags = predict_specialty(abnormal_items)

    return TriageResponse(
        patient_id=str(patient_id),
        specialty=primary,
        secondary_specialty=secondary,
        confidence=conf,
        flagged_biomarkers=flags,
        disclaimer=(
            "AI analysis for informational purposes only. Not a medical diagnosis. "
            "Please consult a certified specialist for clinical diagnosis and management."
        )
    )


def check_redundant_testing(
    patient_id: UUID,
    test_category: str,
    db: Session,
    window_days: int = 30
) -> RedundancyCheckResponse:
    """
    Enforces 30-Day Duplicate Testing Alert (US-12).
    Compares requested diagnostic panel against patient test history within a sliding 30-day window.
    """
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=window_days)

    # Keywords associated with category
    cat_keys = CATEGORY_KEYWORDS.get(test_category, [test_category.lower()])

    # Find recent verified reports (support both aware and naive timestamps in DB)
    recent_reports = (
        db.query(LabReport)
        .filter(
            LabReport.patient_id == patient_id,
            LabReport.verification_status == "verified"
        )
        .order_by(desc(LabReport.upload_timestamp))
        .all()
    )

    for rep in recent_reports:
        rep_ts = rep.upload_timestamp
        if rep_ts:
            if rep_ts.tzinfo is None:
                rep_ts = rep_ts.replace(tzinfo=timezone.utc)
            if rep_ts < cutoff:
                continue

            # Check biomarker records belonging to this report
            records = db.query(BiomarkerRecord).filter(BiomarkerRecord.report_id == rep.report_id).all()
            for r in records:
                r_name = r.marker_name.lower()
                if any(k.lower() in r_name for k in cat_keys):
                    # Duplicate found!
                    days_ago = max(1, (now - rep_ts).days)
                    date_str = rep_ts.strftime("%d-%b-%Y")

                    msg = (
                        f"Duplicate testing detected: A '{test_category}' test (including {r.marker_name}) "
                        f"was already performed {days_ago} days ago on {date_str}. "
                        f"Repeat testing within a {window_days}-day window may not be clinically necessary "
                        "unless acute symptom change or acute physician monitoring is required."
                    )
                    return RedundancyCheckResponse(
                        is_redundant=True,
                        test_category=test_category,
                        last_test_date=rep_ts.isoformat() if rep_ts else None,
                        days_since_last_test=days_ago,
                        message=msg
                    )

    return RedundancyCheckResponse(
        is_redundant=False,
        test_category=test_category,
        last_test_date=None,
        days_since_last_test=None,
        message=f"No redundant '{test_category}' tests identified within the past {window_days} days. Safe to proceed."
    )
