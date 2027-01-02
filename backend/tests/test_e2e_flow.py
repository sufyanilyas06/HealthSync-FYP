"""
HealthSync End-to-End Integration Flow Test Suite (SDS Phase II, Section 9)
Executes the complete Personal Health Record (PHR) and Clinical Consultation lifecycle:
1. Patient Registration & Authentication (JWT token issuance, US-01, US-03)
2. Synthetic Diagnostic Lab Report Ingestion (Multipart POST /api/reports/upload, US-06)
3. Human-in-the-Loop (HITL) Verification (PUT /api/reports/{id}/verify, NFR-C-01, TC-06)
4. Longitudinal Health Trends & Plain-Language Summary (GET /api/biomarkers/{id}/trends, US-09, US-10)
5. Time-Limited Scoped QR Token Generation for Doctor Access (GET /api/patients/{id}/qr, US-04)
6. Doctor Login & 1-Page Clinical Dashboard Retrieval (< 5.0s SLA, NFR-P-03, TC-09)
7. Doctor Recommendation Authoring & FCM Dispatch (POST /api/recommendations, US-15, US-16, TC-10)
"""

import sys
import os
import uuid
import time
from datetime import date, datetime, timedelta
import pytest
from fastapi.testclient import TestClient

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from database.connection import SessionLocal
from database.models import Patient, Doctor, LabReport, BiomarkerRecord, ClinicalRecommendation

client = TestClient(app)

REPORTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data_generator", "output_reports"))


def get_sample_report_image() -> str:
    """Finds a synthetic report PNG for upload simulation."""
    if os.path.exists(REPORTS_DIR):
        for f in os.listdir(REPORTS_DIR):
            if f.endswith(".png"):
                return os.path.join(REPORTS_DIR, f)
    raise FileNotFoundError("Synthetic test report images not found in data_generator/output_reports.")


def test_complete_e2e_patient_doctor_lifecycle(monkeypatch):
    """
    Executes the full 7-step clinical workflow sequentially, verifying data integrity
    and strict compliance across all system boundaries.
    """
    from app.services import ocr_service
    monkeypatch.setattr(
        ocr_service,
        "_extract_with_gemini_vision",
        lambda _img: ocr_service._normalize_gemini_response({
            "is_lab_report": True,
            "detected_document_type": "diagnostic laboratory report",
            "lab_name": "Aga Khan University Hospital Laboratory",
            "report_type": "Blood Test",
            "biomarkers": [
                {"marker_name": "Fasting Glucose", "extracted_value": 168.0, "unit": "mg/dL", "reference_range": "70 - 100", "risk_flag": "high", "confidence_score": 0.95},
                {"marker_name": "HbA1c", "extracted_value": 8.4, "unit": "%", "reference_range": "4.0 - 5.6", "risk_flag": "high", "confidence_score": 0.96},
                {"marker_name": "Serum Creatinine", "extracted_value": 1.6, "unit": "mg/dL", "reference_range": "0.6 - 1.2", "risk_flag": "high", "confidence_score": 0.94},
            ],
        }),
    )
    print("\n=======================================================")
    print("[START] HEALTHSYNC END-TO-END CLINICAL LIFECYCLE TEST")
    print("=======================================================")

    # -----------------------------------------------------------------
    # STEP 1: Patient Registration & Authentication
    # -----------------------------------------------------------------
    unique_suffix = uuid.uuid4().hex[:6]
    patient_email = f"e2e.patient.{unique_suffix}@healthsync.pk"
    patient_password = "SecurePassword123!"

    reg_payload = {
        "email": patient_email,
        "password": patient_password,
        "full_name": f"Fatima Khan {unique_suffix}",
        "role": "patient",
        "date_of_birth": "1966-07-14",
        "gender": "Female"
    }

    reg_resp = client.post("/api/auth/register", json=reg_payload)
    assert reg_resp.status_code == 201, f"Registration failed: {reg_resp.text}"
    patient_data = reg_resp.json()
    assert "user_id" in patient_data
    patient_id = patient_data["user_id"]
    access_token = patient_data["jwt"]
    assert access_token, "No access token issued on registration"

    # Verify Patient Login
    login_resp = client.post("/api/auth/login", json={
        "email": patient_email,
        "password": patient_password,
        "role": "patient"
    })
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    auth_headers = {"Authorization": f"Bearer {login_resp.json()['jwt']}"}
    print(f"[OK] STEP 1: Patient registered & authenticated successfully (Patient ID: {patient_id})")

    # -----------------------------------------------------------------
    # STEP 2: Synthetic Lab Report Ingestion (Upload & OCR Quality Gate)
    # -----------------------------------------------------------------
    sample_img_path = get_sample_report_image()
    assert os.path.exists(sample_img_path), "Sample report image missing"

    with open(sample_img_path, "rb") as img_file:
        files = {"file": (os.path.basename(sample_img_path), img_file, "image/png")}
        data = {"patient_id": patient_id}
        upload_resp = client.post("/api/reports/upload", files=files, data=data, headers=auth_headers)

    assert upload_resp.status_code == 200, f"Report upload failed: {upload_resp.text}"
    upload_json = upload_resp.json()
    report_id = upload_json["report_id"]
    candidate_biomarkers = upload_json.get("extracted_biomarkers", [])
    assert report_id, "Missing report_id in upload response"
    assert upload_json["status"] == "pending_verification", "New report must have 'pending_verification' status"
    print(f"[OK] STEP 2: Report uploaded & processed via PaddleOCR (Report ID: {report_id}, Candidates: {len(candidate_biomarkers)})")

    # -----------------------------------------------------------------
    # STEP 3: Human-in-the-Loop (HITL) Verification & Persistence
    # -----------------------------------------------------------------
    # Verify strict HITL constraint: 0 records in Biomarker_Record before confirmation
    db = SessionLocal()
    try:
        pre_count = db.query(BiomarkerRecord).filter(BiomarkerRecord.report_id == uuid.UUID(report_id)).count()
        assert pre_count == 0, f"HITL breach: {pre_count} records saved before user confirmation!"
    finally:
        db.close()

    # Confirmed/Edited biomarker observations
    verify_payload = {
        "confirm": True,
        "edited_biomarkers": [
            {
                "marker_name": "Fasting Glucose",
                "extracted_value": 168.0,
                "unit": "mg/dL",
                "reference_range": "70-100",
                "risk_flag": "high",
                "confidence_score": 0.95
            },
            {
                "marker_name": "HbA1c",
                "extracted_value": 8.4,
                "unit": "%",
                "reference_range": "<5.7",
                "risk_flag": "high",
                "confidence_score": 0.98
            },
            {
                "marker_name": "LDL",
                "extracted_value": 156.0,
                "unit": "mg/dL",
                "reference_range": "<100",
                "risk_flag": "high",
                "confidence_score": 0.88
            },
            {
                "marker_name": "Serum Creatinine",
                "extracted_value": 0.9,
                "unit": "mg/dL",
                "reference_range": "0.6-1.2",
                "risk_flag": "normal",
                "confidence_score": 0.96
            }
        ]
    }

    verify_resp = client.put(f"/api/reports/{report_id}/verify", json=verify_payload, headers=auth_headers)
    assert verify_resp.status_code == 200, f"Verification failed: {verify_resp.text}"
    verify_json = verify_resp.json()
    assert verify_json["verification_status"] == "verified"
    assert verify_json["saved_records_count"] == 4
    print("[OK] STEP 3: Human-in-the-Loop verification persisted 4 verified biomarkers")

    # -----------------------------------------------------------------
    # STEP 4: Longitudinal Trends & Plain-Language Delta Summary
    # -----------------------------------------------------------------
    trend_resp = client.get(
        f"/api/biomarkers/{patient_id}/trends",
        params={"marker_name": "Fasting Glucose", "range": "6M"}
    )
    assert trend_resp.status_code == 200, f"Trends query failed: {trend_resp.text}"
    trend_json = trend_resp.json()
    assert trend_json["marker_name"] == "Fasting Glucose"
    assert len(trend_json["series"]) >= 1

    summary_resp = client.get(f"/api/summary/{patient_id}")
    assert summary_resp.status_code == 200, f"Summary query failed: {summary_resp.text}"
    summary_json = summary_resp.json()
    assert "delta_summary_text" in summary_json
    print(f"[OK] STEP 4: Longitudinal trend fetched for Fasting Glucose ({len(trend_json['series'])} data points)")

    # -----------------------------------------------------------------
    # STEP 5: Scoped QR Code Token Generation (24-Hour Expiry)
    # -----------------------------------------------------------------
    qr_resp = client.get(f"/api/patients/{patient_id}/qr", headers=auth_headers)
    assert qr_resp.status_code == 200, f"QR generation failed: {qr_resp.text}"
    qr_json = qr_resp.json()
    assert "scoped_access_token" in qr_json
    assert "qr_payload" in qr_json
    assert "expires_at" in qr_json
    print(f"[OK] STEP 5: Scoped QR token generated successfully (Payload: {qr_json['qr_payload']}, Expiry: {qr_json['expires_at']})")

    # -----------------------------------------------------------------
    # STEP 6: Doctor Login & One-Page Clinical Summary (< 5s SLA)
    # -----------------------------------------------------------------
    doc_email = f"dr.ahmed.{unique_suffix}@healthsync.pk"
    doc_reg_resp = client.post("/api/auth/register", json={
        "email": doc_email,
        "password": "DoctorSecret123!",
        "full_name": "Dr. Ahmed Raza",
        "role": "doctor",
        "pmdc_number": f"PMDC-{unique_suffix}-A",
        "specialization": "Endocrinology",
        "clinic_name": "Aga Khan University Hospital"
    })
    assert doc_reg_resp.status_code in [201, 200], f"Doctor registration failed: {doc_reg_resp.text}"
    doctor_id = doc_reg_resp.json()["user_id"]

    # Super Admin approves newly registered doctor before login
    from database.models import Doctor as DoctorModel
    _db = SessionLocal()
    try:
        _doc = _db.query(DoctorModel).filter(DoctorModel.doctor_id == uuid.UUID(doctor_id)).first()
        _doc.verification_status = "approved"
        _db.commit()
    finally:
        _db.close()

    doc_login_resp = client.post("/api/auth/login", json={
        "email": doc_email,
        "password": "DoctorSecret123!",
        "role": "doctor"
    })
    assert doc_login_resp.status_code == 200, f"Doctor login after approval failed: {doc_login_resp.text}"
    doc_headers = {"Authorization": f"Bearer {doc_login_resp.json()['jwt']}"}

    # Reverse QR Pairing: Doctor generates QR -> Patient scans & grants 24-hour consent
    doc_qr_resp = client.post("/api/linking/doctor/qr", headers=doc_headers)
    assert doc_qr_resp.status_code == 200, f"Doctor QR generation failed: {doc_qr_resp.text}"
    confirm_resp = client.post(
        "/api/linking/patient/confirm",
        json={"qr_payload": doc_qr_resp.json()["qr_payload"]},
        headers=auth_headers
    )
    assert confirm_resp.status_code == 201, f"Patient QR consent failed: {confirm_resp.text}"

    # Measure Clinical Summary SLA (NFR-P-03: < 5.0 seconds)
    t_start = time.perf_counter()
    cs_resp = client.get(f"/api/doctor/patients/{patient_id}/summary", headers=doc_headers)
    elapsed_time = time.perf_counter() - t_start

    assert cs_resp.status_code == 200, f"Clinical summary fetch failed: {cs_resp.text}"
    cs_json = cs_resp.json()
    assert cs_json["patient"]["full_name"] == f"Fatima Khan {unique_suffix}"
    assert len(cs_json["recent_abnormal_flags"]) >= 3
    assert elapsed_time < 5.0, f"SLA Violation: Summary took {elapsed_time:.3f}s (Target < 5.0s)"
    print(f"[OK] STEP 6: Doctor accessed Clinical Summary in {elapsed_time*1000:.2f}ms (Well within 5000ms SLA)")

    # -----------------------------------------------------------------
    # STEP 7: Doctor Recommendation Authoring & FCM Push Notification
    # -----------------------------------------------------------------
    rec_payload = {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "clinical_notes": "Adjust Metformin to 750mg BID. Restrict simple sugars and monitor fasting glucose daily. Follow-up in 2 weeks.",
        "follow_up_date": (date.today() + timedelta(days=14)).isoformat(),
        "urgency_level": "High",
        "patient_fcm_token": "simulated_fcm_device_token_xyz"
    }

    rec_resp = client.post("/api/recommendations", json=rec_payload, headers=doc_headers)
    assert rec_resp.status_code in [200, 201], f"Recommendation authoring failed: {rec_resp.text}"
    rec_json = rec_resp.json()
    assert rec_json["notification_dispatched"] is True, "FCM push notification alert was not triggered"
    assert rec_json["clinical_notes"] == rec_payload["clinical_notes"]

    # Verify recommendation is listed in patient consultation timeline
    history_resp = client.get(f"/api/recommendations/{patient_id}", headers=auth_headers)
    assert history_resp.status_code == 200
    assert len(history_resp.json()) >= 1
    print(f"[OK] STEP 7: Clinical recommendation published and FCM alert dispatched (Recommendation ID: {rec_json['recommendation_id']})")

    print("\n=======================================================")
    print("[SUCCESS] ALL 7 E2E CLINICAL LIFECYCLE STEPS PASSED (100%)")
    print("=======================================================\n")
