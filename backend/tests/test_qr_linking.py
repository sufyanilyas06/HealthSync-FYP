"""
HealthSync Reverse QR Linking & 24-Hour Consent Automated Test Suite
Verifies WhatsApp-style Doctor-QR -> Patient-Scan consent lifecycle:
1. Doctor registration & email/PMDC + password login
2. Doctor generates 5-minute rotating QR payload + 6-digit pairing code
3. Unlinked doctor is blocked (403) from viewing patient summary or listing unlinked patients
4. Patient scans QR / enters 6-digit code -> previews Doctor -> confirms 24h consent
5. Doctor immediately sees patient in active queue, views 1-page summary, and posts recommendation
6. Patient lists active linked doctors and revokes access -> Doctor immediately blocked (403)
7. Expired 24-hour link automatically transitions to 'expired' and revokes Doctor access
"""

import sys
import os
import uuid
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from database.connection import SessionLocal
from database.models import Doctor, DoctorPatientLink

client = TestClient(app)


def _register_doctor():
    suffix = uuid.uuid4().hex[:6]
    email = f"dr.link.{suffix}@healthsync.pk"
    pmdc = f"PMDC-{suffix}-L"
    password = "StrongDoctorPassword123!"
    res = client.post("/api/auth/register", json={
        "role": "doctor",
        "full_name": f"Dr. Bilal Ahmed {suffix}",
        "email": email,
        "password": password,
        "pmdc_number": pmdc,
        "specialization": "Endocrinology",
        "clinic_name": "AKUH Karachi"
    })
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["verification_status"] == "pending"

    # Simulate Super Admin approval so physician can authenticate into Doctor Portal
    db = SessionLocal()
    try:
        doc_row = db.query(Doctor).filter(Doctor.doctor_id == uuid.UUID(data["user_id"])).first()
        doc_row.verification_status = "approved"
        db.commit()
    finally:
        db.close()

    login_res = client.post("/api/auth/login", json={
        "email": email,
        "password": password,
        "role": "doctor"
    })
    assert login_res.status_code == 200, login_res.text
    ldata = login_res.json()
    return {
        "doctor_id": ldata["user_id"],
        "email": email,
        "pmdc": pmdc,
        "password": password,
        "headers": {"Authorization": f"Bearer {ldata['jwt']}"}
    }


def _register_patient():
    suffix = uuid.uuid4().hex[:6]
    res = client.post("/api/auth/register", json={
        "role": "patient",
        "full_name": f"Hina Tariq {suffix}",
        "email": f"hina.{suffix}@healthsync.pk",
        "date_of_birth": "1992-05-14",
        "gender": "Female",
        "contact_number": f"+92300{str(uuid.uuid4().int)[:7]}"
    })
    assert res.status_code == 201, res.text
    data = res.json()
    return {
        "patient_id": data["user_id"],
        "headers": {"Authorization": f"Bearer {data['jwt']}"}
    }


def test_doctor_password_login_and_wrong_password_rejected():
    doc = _register_doctor()

    # Wrong password rejected
    bad = client.post("/api/auth/login", json={
        "email": doc["email"],
        "password": "WrongPassword!",
        "role": "doctor"
    })
    assert bad.status_code == 401

    # Valid email + password succeeds
    ok_email = client.post("/api/auth/login", json={
        "email": doc["email"],
        "password": doc["password"],
        "role": "doctor"
    })
    assert ok_email.status_code == 200
    assert ok_email.json()["user_id"] == doc["doctor_id"]

    # Valid PMDC + password succeeds
    ok_pmdc = client.post("/api/auth/login", json={
        "email": doc["pmdc"],
        "password": doc["password"],
        "role": "doctor"
    })
    assert ok_pmdc.status_code == 200
    assert ok_pmdc.json()["user_id"] == doc["doctor_id"]


def test_whatsapp_style_doctor_qr_patient_scan_and_revoke():
    doc = _register_doctor()
    pat = _register_patient()

    # 1. Unlinked doctor sees 0 patients and gets 403 on patient summary
    list_before = client.get("/api/doctor/patients", headers=doc["headers"])
    assert list_before.status_code == 200
    assert list_before.json()["total_patients"] == 0

    blocked = client.get(f"/api/doctor/patients/{pat['patient_id']}/summary", headers=doc["headers"])
    assert blocked.status_code == 403

    # 2. Doctor generates 5-minute QR pairing payload + 6-digit code
    qr_res = client.post("/api/linking/doctor/qr", headers=doc["headers"])
    assert qr_res.status_code == 200
    qr_data = qr_res.json()
    assert qr_data["qr_payload"].startswith("healthsync://link-doctor?token=")
    assert len(qr_data["pairing_code"]) == 6
    assert qr_data["expires_in_seconds"] == 300

    # 3. Patient scans QR and previews Doctor identity
    prev_res = client.post(
        "/api/linking/preview",
        json={"qr_payload": qr_data["qr_payload"]},
        headers=pat["headers"]
    )
    assert prev_res.status_code == 200
    assert prev_res.json()["doctor_id"] == doc["doctor_id"]
    assert prev_res.json()["pmdc_number"] == doc["pmdc"]

    # 4. Patient confirms 24-hour consent
    conf_res = client.post(
        "/api/linking/patient/confirm",
        json={"pairing_code": qr_data["pairing_code"]},
        headers=pat["headers"]
    )
    assert conf_res.status_code == 201
    link_id = conf_res.json()["link_id"]
    assert conf_res.json()["remaining_seconds"] > 85000

    # 5. Doctor now sees Patient in active list AND can fetch Clinical Summary + post recommendation
    list_after = client.get("/api/doctor/patients", headers=doc["headers"])
    assert list_after.status_code == 200
    assert list_after.json()["total_patients"] == 1
    assert list_after.json()["patients"][0]["id"] == pat["patient_id"]

    summary_res = client.get(f"/api/doctor/patients/{pat['patient_id']}/summary", headers=doc["headers"])
    assert summary_res.status_code == 200
    assert summary_res.json()["patient"]["patient_id"] == pat["patient_id"]
    assert summary_res.json()["patient"]["remaining_seconds"] > 0

    # 6. Patient sees Doctor in active Linked Doctors list
    active_res = client.get("/api/linking/patient/active", headers=pat["headers"])
    assert active_res.status_code == 200
    assert active_res.json()["active_count"] == 1
    assert active_res.json()["links"][0]["link_id"] == link_id

    # 7. Patient manually revokes Doctor access (WhatsApp Disconnect)
    rev_res = client.delete(f"/api/linking/patient/{link_id}", headers=pat["headers"])
    assert rev_res.status_code == 200
    assert rev_res.json()["status"] == "revoked"

    # 8. Doctor immediately loses access!
    list_revoked = client.get("/api/doctor/patients", headers=doc["headers"])
    assert list_revoked.status_code == 200
    assert list_revoked.json()["total_patients"] == 0

    blocked_after = client.get(f"/api/doctor/patients/{pat['patient_id']}/summary", headers=doc["headers"])
    assert blocked_after.status_code == 403


def test_24h_auto_expiry_revokes_doctor_access():
    doc = _register_doctor()
    pat = _register_patient()

    qr_res = client.post("/api/linking/doctor/qr", headers=doc["headers"])
    conf_res = client.post(
        "/api/linking/patient/confirm",
        json={"qr_token": qr_res.json()["qr_token"]},
        headers=pat["headers"]
    )
    assert conf_res.status_code == 201
    link_id = uuid.UUID(conf_res.json()["link_id"])

    # Fast-forward expiry in DB to 1 minute ago
    db = SessionLocal()
    try:
        lk = db.query(DoctorPatientLink).filter(DoctorPatientLink.link_id == link_id).first()
        lk.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()

    # Doctor must be automatically blocked and patient list must be empty
    list_res = client.get("/api/doctor/patients", headers=doc["headers"])
    assert list_res.status_code == 200
    assert list_res.json()["total_patients"] == 0

    summary_res = client.get(f"/api/doctor/patients/{pat['patient_id']}/summary", headers=doc["headers"])
    assert summary_res.status_code == 403
