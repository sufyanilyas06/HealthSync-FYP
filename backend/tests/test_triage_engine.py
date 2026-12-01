"""
HealthSync Triage Engine & Trend Analytics Test Suite
Validates Sprint 3 & Sprint 4 deliverables:
- Unit Normalization (mmol/L to mg/dL, g/L to g/dL, etc.)
- Gender/Age stratified risk flag evaluation
- Decision-Tree Clinical Specialty Triage (TC-07: High Creatinine -> Nephrology)
- 30-Day Duplicate Testing Redundancy Detection (TC-08)
- Longitudinal Time-Series Trends & Plain-Language Delta Narrative (US-09, US-10)
"""

import sys
import os
import uuid
from datetime import datetime, timezone, timedelta, date
import pytest
from fastapi.testclient import TestClient

# Ensure backend root on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from app.services.triage_service import (
    normalize_biomarker_unit,
    evaluate_risk_flag,
    check_redundant_testing
)
from app.ml.triage_model import predict_specialty
from database.connection import SessionLocal
from database.models import Patient, LabReport, BiomarkerRecord, MedicalReference

client = TestClient(app)


def create_mock_patient(name="Ayesha Khan", gender="Female") -> str:
    """Helper creating a test patient in DB."""
    db = SessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        patient = Patient(
            firebase_uid=f"test_uid_{suffix}",
            full_name=f"{name} {suffix}",
            email_address=f"patient.{suffix}@healthsync.pk",
            date_of_birth=date(1974, 5, 12),
            gender=gender
        )
        db.add(patient)
        db.commit()
        db.refresh(patient)
        return str(patient.patient_id)
    finally:
        db.close()


def test_unit_normalization():
    """Verifies standard unit conversions for Pakistani lab reports."""
    # 1. Glucose: 8.0 mmol/L -> 144.15 mg/dL
    val, unit = normalize_biomarker_unit("Fasting Glucose", 8.0, "mmol/L")
    assert unit == "mg/dL"
    assert abs(val - 144.15) < 0.5

    # 2. Hemoglobin: 140 g/L -> 14.0 g/dL
    val_hb, unit_hb = normalize_biomarker_unit("Hemoglobin", 140.0, "g/L")
    assert unit_hb == "g/dL"
    assert val_hb == 14.0

    # 3. Already standard unit
    val_norm, unit_norm = normalize_biomarker_unit("Serum Creatinine", 1.2, "mg/dL")
    assert unit_norm == "mg/dL"
    assert val_norm == 1.2


def test_gender_adjusted_risk_flag_evaluation():
    """Verifies that reference range checks adapt according to patient gender."""
    # Male with 12.0 g/dL Hemoglobin -> LOW (Male normal: 13.5 - 17.5)
    flag_m, min_m, max_m = evaluate_risk_flag("Hemoglobin", 12.0, "g/dL", patient_gender="Male")
    assert flag_m == "low"
    assert min_m == 13.5

    # Female with 12.5 g/dL Hemoglobin -> NORMAL (Female normal: 12.0 - 15.5)
    flag_f, min_f, max_f = evaluate_risk_flag("Hemoglobin", 12.5, "g/dL", patient_gender="Female")
    assert flag_f == "normal"
    assert min_f == 12.0

    # Critical glucose (> 1.5x max bound)
    flag_crit, _, _ = evaluate_risk_flag("Fasting Blood Sugar", 280.0, "mg/dL")
    assert flag_crit == "critical"


def test_tc07_triage_decision_tree_nephrology_suggestion():
    """
    TC-07: Save a patient with a high creatinine flag and request triage ->
    'Nephrology' suggested with confidence score and non-diagnostic disclaimer (NFR-C-02).
    """
    patient_id = create_mock_patient("Kidney Patient")

    payload = {
        "abnormal_flags": [
            {"marker_name": "Serum Creatinine", "risk_flag": "high", "value": 1.9, "unit": "mg/dL"},
            {"marker_name": "Blood Urea Nitrogen (BUN)", "risk_flag": "high", "value": 28.0, "unit": "mg/dL"}
        ]
    }

    response = client.post(f"/api/triage/{patient_id}", json=payload)
    assert response.status_code == 200
    data = response.json()

    print(f"\n[TC-07 Triage Output]: Specialty={data['specialty']} (Confidence={data['confidence']})")
    assert data["specialty"] == "Nephrology"
    assert data["confidence"] >= 0.80
    assert "not a medical diagnosis" in data["disclaimer"].lower()
    assert len(data["flagged_biomarkers"]) > 0


def test_triage_endocrinology_suggestion():
    """Verifies Endocrinology triage for diabetes & thyroid abnormalities."""
    patient_id = create_mock_patient("Diabetic Patient")

    payload = {
        "abnormal_flags": [
            {"marker_name": "HbA1c", "risk_flag": "high", "value": 8.4, "unit": "%"},
            {"marker_name": "Fasting Blood Sugar (FBS)", "risk_flag": "high", "value": 172.0, "unit": "mg/dL"}
        ]
    }

    response = client.post(f"/api/triage/{patient_id}", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["specialty"] == "Endocrinology"
    assert data["confidence"] >= 0.85


def test_tc08_30_day_redundancy_alert():
    """
    TC-08: Upload/Check a CBC when a CBC exists from 10 days ago ->
    Redundant-test alert shown; indicates days since last test.
    """
    db = SessionLocal()
    patient_id_str = create_mock_patient("Redundancy Test Patient")
    patient_uuid = uuid.UUID(patient_id_str)

    try:
        # Create a verified CBC report uploaded 10 days ago
        ten_days_ago = datetime.now(timezone.utc) - timedelta(days=10)
        report_id = uuid.uuid4()
        old_report = LabReport(
            report_id=report_id,
            patient_id=patient_uuid,
            image_url="/uploads/cbc_10days_ago.png",
            upload_timestamp=ten_days_ago,
            verification_status="verified"
        )
        db.add(old_report)

        # Add CBC biomarkers (Hemoglobin, Platelets)
        hb_rec = BiomarkerRecord(
            record_id=uuid.uuid4(),
            report_id=report_id,
            marker_name="Hemoglobin",
            extracted_value=13.2,
            unit="g/dL",
            risk_flag="normal"
        )
        db.add(hb_rec)
        db.commit()

        # 1. Check duplicate for Complete Blood Count -> Should trigger alert!
        check_payload = {
            "patient_id": patient_id_str,
            "test_category": "Complete Blood Count (CBC)"
        }
        res = client.post("/api/redundancy/check", json=check_payload)
        assert res.status_code == 200
        data = res.json()

        print(f"\n[TC-08 Redundancy Check]: is_redundant={data['is_redundant']}, Days Ago={data['days_since_last_test']}")
        assert data["is_redundant"] is True
        assert data["days_since_last_test"] == 10
        assert "duplicate" in data["message"].lower() or "redundant" in data["message"].lower()

        # 2. Check test that does NOT exist (e.g. Thyroid Panel) -> No redundancy alert
        safe_payload = {
            "patient_id": patient_id_str,
            "test_category": "Thyroid Panel"
        }
        safe_res = client.post("/api/redundancy/check", json=safe_payload)
        assert safe_res.status_code == 200
        safe_data = safe_res.json()
        assert safe_data["is_redundant"] is False
        assert "no redundant" in safe_data["message"].lower()
    finally:
        db.close()


def test_longitudinal_trend_time_series_and_summary():
    """
    US-09 & US-10:
    Creates 3 sequential reports across 3 months with rising HbA1c (7.2% -> 7.5% -> 7.8%)
    Verifies time-series graph endpoint and automated plain-language delta health summary.
    """
    db = SessionLocal()
    patient_id_str = create_mock_patient("Timeline Patient")
    patient_uuid = uuid.UUID(patient_id_str)

    try:
        now = datetime.now(timezone.utc)
        timeline_data = [
            (now - timedelta(days=90), 7.2, 1.1, 11.5),
            (now - timedelta(days=45), 7.5, 1.3, 11.3),
            (now - timedelta(days=2), 7.8, 1.6, 11.2)  # Latest: HbA1c 7.8, Creatinine 1.6
        ]

        for rep_date, hba1c_val, creat_val, hb_val in timeline_data:
            rep_id = uuid.uuid4()
            rep = LabReport(
                report_id=rep_id,
                patient_id=patient_uuid,
                image_url="/uploads/mock.png",
                upload_timestamp=rep_date,
                verification_status="verified"
            )
            db.add(rep)

            db.add(BiomarkerRecord(
                record_id=uuid.uuid4(),
                report_id=rep_id,
                marker_name="HbA1c",
                extracted_value=hba1c_val,
                unit="%",
                risk_flag="high"
            ))
            db.add(BiomarkerRecord(
                record_id=uuid.uuid4(),
                report_id=rep_id,
                marker_name="Serum Creatinine",
                extracted_value=creat_val,
                unit="mg/dL",
                risk_flag="high" if creat_val > 1.2 else "normal"
            ))
            db.add(BiomarkerRecord(
                record_id=uuid.uuid4(),
                report_id=rep_id,
                marker_name="Hemoglobin",
                extracted_value=hb_val,
                unit="g/dL",
                risk_flag="low" if hb_val < 12.0 else "normal"
            ))
        db.commit()

        # 1. Test Trends endpoint for HbA1c
        trend_res = client.get(f"/api/biomarkers/{patient_id_str}/trends?marker_name=HbA1c&range=6M")
        assert trend_res.status_code == 200
        t_data = trend_res.json()
        assert t_data["marker_name"] == "HbA1c"
        assert len(t_data["series"]) == 3
        assert t_data["current_value"] == 7.8
        assert "0.6" in t_data["delta_text"]
        safe_str = t_data['delta_text'].encode('ascii', errors='replace').decode('ascii')
        print(f"\n[US-09 Trend Output]: Current={t_data['current_value']}%, DeltaText='{safe_str}'")

        # 2. Test Plain-language Delta Summary endpoint (US-10)
        summary_res = client.get(f"/api/summary/{patient_id_str}")
        assert summary_res.status_code == 200
        s_data = summary_res.json()
        assert s_data["report_count"] == 3
        print(f"\n[US-10 Delta Summary]: {s_data['delta_summary_text']}")
        assert "hba1c rose from 7.2% to 7.8%" in s_data["delta_summary_text"].lower()
        assert "creatinine" in s_data["delta_summary_text"].lower()
    finally:
        db.close()
