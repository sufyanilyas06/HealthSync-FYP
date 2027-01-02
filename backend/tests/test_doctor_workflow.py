"""
HealthSync Doctor Workflow & Clinical Recommendation Test Suite
Validates Sprint 5 deliverables:
- 1-Page Compact Clinical Dashboard (< 5.0 seconds SLA, NFR-P-03)
- Doctor Clinical Recommendation creation & history (US-15, SDS 5.2.6)
- Firebase Cloud Messaging push notification dispatch (US-16)
- Right-to-be-Forgotten & Cascading Health Data Purge (NFR-S-02)
"""

import sys
import os
import uuid
import time
from datetime import datetime, timezone, timedelta, date
import pytest
from fastapi.testclient import TestClient

# Ensure backend root on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from app.auth.security import create_access_token
from database.connection import SessionLocal
from database.models import Patient, Doctor, LabReport, BiomarkerRecord, ClinicalRecommendation, DoctorPatientLink
from app.services.notification_service import send_recommendation_alert

client = TestClient(app)


def _auth_header(user_id: str, role: str) -> dict:
    token = create_access_token({"sub": user_id, "role": role, "name": "Test User"})
    return {"Authorization": f"Bearer {token}"}


def _link_doctor_and_patient(doctor_id: str, patient_id: str):
    db = SessionLocal()
    try:
        link = DoctorPatientLink(
            doctor_id=uuid.UUID(doctor_id),
            patient_id=uuid.UUID(patient_id),
            granted_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
            status="active"
        )
        db.add(link)
        db.commit()
    finally:
        db.close()


def create_test_doctor(name="Dr. Tariq Mahmood", specialty="Endocrinology") -> str:
    """Helper creating a test physician in DB."""
    db = SessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        doctor = Doctor(
            firebase_uid=f"doctor_uid_{suffix}",
            full_name=f"{name} ({suffix})",
            pmdc_number=f"PMDC-{suffix}-A",
            specialization=specialty,
            clinic_name="Shaukat Khanum Diagnostic Clinic",
            verification_status="approved"
        )
        db.add(doctor)
        db.commit()
        db.refresh(doctor)
        return str(doctor.doctor_id)
    finally:
        db.close()


def create_patient_with_reports(name="Zainab Bibi", count=3) -> str:
    """Helper creating a patient with multiple verified reports and abnormal biomarkers."""
    db = SessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        patient = Patient(
            firebase_uid=f"patient_uid_{suffix}",
            full_name=f"{name} {suffix}",
            email_address=f"zainab.{suffix}@healthsync.pk",
            date_of_birth=date(1980, 8, 20),
            gender="Female",
            contact_number="+923001234567"
        )
        db.add(patient)
        db.commit()
        db.refresh(patient)
        p_id = patient.patient_id

        # Add 3 reports across months
        now = datetime.now(timezone.utc)
        for i in range(count):
            rep_id = uuid.uuid4()
            rep = LabReport(
                report_id=rep_id,
                patient_id=p_id,
                image_url=f"/uploads/mock_report_{i}.png",
                upload_timestamp=now - timedelta(days=(count - i) * 30),
                verification_status="verified"
            )
            db.add(rep)

            # Add biomarkers: Fasting Glucose (rising) and HbA1c
            db.add(BiomarkerRecord(
                record_id=uuid.uuid4(),
                report_id=rep_id,
                marker_name="Fasting Glucose",
                extracted_value=130.0 + (i * 15.0),  # 130, 145, 160
                unit="mg/dL",
                risk_flag="high"
            ))
            db.add(BiomarkerRecord(
                record_id=uuid.uuid4(),
                report_id=rep_id,
                marker_name="HbA1c",
                extracted_value=7.1 + (i * 0.4),  # 7.1, 7.5, 7.9
                unit="%",
                risk_flag="high"
            ))
            db.add(BiomarkerRecord(
                record_id=uuid.uuid4(),
                report_id=rep_id,
                marker_name="Hemoglobin",
                extracted_value=12.8,
                unit="g/dL",
                risk_flag="normal"
            ))

        db.commit()
        return str(p_id)
    finally:
        db.close()


def test_clinical_summary_generation_and_sla():
    """
    NFR-P-03: System must generate and deliver 1-page clinical summary within 5 seconds.
    US-13: Doctor accesses linked patient overview with abnormal flags & AI narrative.
    """
    doctor_id = create_test_doctor("Dr. Summary", "Endocrinology")
    patient_id_str = create_patient_with_reports("Summary Patient", count=3)
    _link_doctor_and_patient(doctor_id, patient_id_str)

    start = time.perf_counter()
    response = client.get(
        f"/api/doctor/patients/{patient_id_str}/summary",
        headers=_auth_header(doctor_id, "doctor")
    )
    wall_duration = time.perf_counter() - start

    assert response.status_code == 200
    data = response.json()

    print(f"\n[NFR-P-03 SLA Test]: Wall-clock={wall_duration:.3f}s, Backend reported={data['execution_time_ms']}ms")
    # Verify strict SLA < 5.0 seconds
    assert wall_duration < 5.0
    assert data["execution_time_ms"] < 5000.0

    # Verify Patient Header
    assert data["patient"]["full_name"].startswith("Summary Patient")
    assert data["patient"]["age"] > 0
    assert data["patient"]["gender"] == "Female"

    # Verify Clinical Indicators
    assert len(data["recent_abnormal_flags"]) > 0
    assert len(data["recent_reports"]) == 3
    assert any("Diabetes" in c for c in data["clinical_conditions"])
    assert "hba1c" in data["ai_summary"].lower()
    assert "not a medical diagnosis" in data["disclaimer"].lower()


def test_doctor_recommendation_creation_and_push_notification():
    """
    US-15: Doctor publishes structured advice and suggested follow-up date.
    US-16: Asynchronous push notification triggered via Firebase Cloud Messaging.
    """
    doctor_id = create_test_doctor("Dr. Asim Raza", "Cardiology")
    patient_id = create_patient_with_reports("Follow-up Patient", count=1)
    _link_doctor_and_patient(doctor_id, patient_id)

    follow_up = (date.today() + timedelta(days=14)).isoformat()
    payload = {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "clinical_notes": "Start Metformin 500mg twice daily with meals. Repeat HbA1c and lipid panel in 2 weeks.",
        "follow_up_date": follow_up,
        "urgency_level": "Medium",
        "patient_fcm_token": "fcm_test_device_token_xyz987"
    }

    # 1. Create Recommendation
    res = client.post("/api/recommendations", json=payload, headers=_auth_header(doctor_id, "doctor"))
    assert res.status_code == 201
    rec_data = res.json()

    print(f"\n[US-15 Recommendation Created]: ID={rec_data['recommendation_id']}, Doctor={rec_data['doctor_name']}")
    assert rec_data["doctor_name"].startswith("Dr. Asim Raza")
    assert rec_data["doctor_specialty"] == "Cardiology"
    assert "Metformin" in rec_data["clinical_notes"]
    assert rec_data["follow_up_date"] == follow_up
    assert rec_data["notification_dispatched"] is True

    # 2. Retrieve Patient's Recommendations History
    history_res = client.get(f"/api/recommendations/{patient_id}", headers=_auth_header(patient_id, "patient"))
    assert history_res.status_code == 200
    history = history_res.json()

    assert len(history) >= 1
    latest = history[0]
    assert latest["recommendation_id"] == rec_data["recommendation_id"]
    assert latest["clinical_notes"] == payload["clinical_notes"]


def test_fcm_notification_service_fallback():
    """Verifies that notification_service safely handles missing/empty tokens without crashing."""
    res_empty = send_recommendation_alert(
        patient_fcm_token=None,
        doctor_name="Dr. Test",
        notes_preview="Advice test"
    )
    assert res_empty["dispatched"] is False
    assert "no registered FCM token" in res_empty["reason"]

    # Test with simulated token
    res_valid = send_recommendation_alert(
        patient_fcm_token="valid_mock_token_12345",
        doctor_name="Dr. Test",
        notes_preview="Take prescribed tablets daily"
    )
    assert res_valid["dispatched"] is True
    assert res_valid["message_id"] is not None


def test_account_privacy_erasure_cascading_cleanup():
    """
    NFR-S-02: Permanent Account Deletion & Cascading Health Data Purge.
    Deletes patient and asserts all lab reports, biomarkers, and recommendations are wiped.
    """
    doctor_id = create_test_doctor("Dr. Erasure", "General")
    patient_id = create_patient_with_reports("Erasure Target", count=2)
    _link_doctor_and_patient(doctor_id, patient_id)

    # Add a recommendation
    client.post(
        "/api/recommendations",
        json={
            "patient_id": patient_id,
            "doctor_id": doctor_id,
            "clinical_notes": "Follow-up notes before deletion."
        },
        headers=_auth_header(doctor_id, "doctor")
    )

    # Execute DELETE /api/account/{id} with patient's own JWT
    del_res = client.delete(f"/api/account/{patient_id}", headers=_auth_header(patient_id, "patient"))
    assert del_res.status_code == 200
    del_data = del_res.json()
    assert del_data["success"] is True
    assert del_data["purged_reports_count"] == 2

    # Verify patient is gone from DB
    db = SessionLocal()
    try:
        p_uuid = uuid.UUID(patient_id)
        assert db.query(Patient).filter(Patient.patient_id == p_uuid).first() is None
        assert db.query(LabReport).filter(LabReport.patient_id == p_uuid).count() == 0
        assert db.query(ClinicalRecommendation).filter(ClinicalRecommendation.patient_id == p_uuid).count() == 0
    finally:
        db.close()

    # Subsequent access returns 404
    summary_res = client.get(
        f"/api/doctor/patients/{patient_id}/summary",
        headers=_auth_header(doctor_id, "doctor")
    )
    assert summary_res.status_code == 404
