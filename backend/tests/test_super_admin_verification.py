"""
HealthSync Super Admin Physician Verification & Locked Email-OTP Test Suite
Verifies:
1. Newly signed-up doctors enter 'pending' state with NO session JWT
2. Pending doctors are blocked (403) from signing into Doctor Portal
3. Super Admin OTP is locked exclusively to settings.SUPER_ADMIN_EMAIL (rejects any other email)
4. Invalid OTP fails (401), valid OTP mints super_admin JWT
5. Non-admin users cannot access /api/admin/* endpoints (403)
6. Super Admin can list pending doctors, reject with reason (blocks login with reason),
   and approve (sends email & unlocks Doctor Portal login + QR generation)
7. Revoking an approved doctor immediately blocks existing doctor JWT (403)
"""

import os
import sys
import uuid
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from database.connection import SessionLocal
from database.models import OtpVerification

client = TestClient(app)


def _clear_admin_otp_cooldown():
    db = SessionLocal()
    try:
        db.query(OtpVerification).filter(OtpVerification.phone_number == "superadmin:otp").delete()
        db.commit()
    finally:
        db.close()


def _create_pending_doctor(prefix: str = "verify"):
    sfx = uuid.uuid4().hex[:6]
    email = f"dr.{prefix}.{sfx}@healthsync.pk"
    pmdc = f"PMDC-{sfx}-V"
    password = "DoctorSecurePassword123!"
    res = client.post(
        "/api/auth/register",
        json={
            "role": "doctor",
            "full_name": f"Dr. Sana {prefix.title()} {sfx}",
            "email": email,
            "password": password,
            "pmdc_number": pmdc,
            "specialization": "Cardiology",
            "clinic_name": "Shaukat Khanum Hospital",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["verification_status"] == "pending"
    assert data["requires_verification"] is True
    assert data["jwt"] == ""
    return {
        "doctor_id": data["user_id"],
        "email": email,
        "pmdc": pmdc,
        "password": password,
    }


def test_full_super_admin_otp_and_doctor_approval_rejection_flow():
    _clear_admin_otp_cooldown()

    # 1. Two doctors sign up -> both must be pending and blocked from login
    doc_approve = _create_pending_doctor("approve")
    doc_reject = _create_pending_doctor("reject")

    pending_login = client.post(
        "/api/auth/login",
        json={"email": doc_approve["email"], "password": doc_approve["password"], "role": "doctor"},
    )
    assert pending_login.status_code == 403
    assert pending_login.json()["detail"]["error"] == "DoctorPendingVerification"

    # 2. Unauthorized email cannot request Super Admin OTP
    bad_email_otp = client.post("/api/admin/auth/send-otp", json={"email": "hacker@evil.com"})
    assert bad_email_otp.status_code == 403

    # 3. Authorized Super Admin requests real OTP
    otp_res = client.post("/api/admin/auth/send-otp", json={})
    assert otp_res.status_code == 200, otp_res.text
    otp_data = otp_res.json()
    assert otp_data["status"] == "sent"
    assert "@" in otp_data["masked_email"]

    # Fetch stored OTP from DB (in dev test mode, also returned in otp_data["otp_code"])
    otp_code = otp_data.get("otp_code")
    if not otp_code:
        db = SessionLocal()
        try:
            rec = db.query(OtpVerification).filter(OtpVerification.phone_number == "superadmin:otp").first()
            otp_code = rec.otp_code
        finally:
            db.close()
    assert otp_code and len(otp_code) == 6

    # 4. Wrong OTP rejected
    wrong_res = client.post("/api/admin/auth/verify-otp", json={"otp_code": "000000"})
    assert wrong_res.status_code == 401

    # 5. Correct OTP authenticates Super Admin
    verify_res = client.post("/api/admin/auth/verify-otp", json={"otp_code": otp_code})
    assert verify_res.status_code == 200, verify_res.text
    admin_jwt = verify_res.json()["jwt"]
    admin_headers = {"Authorization": f"Bearer {admin_jwt}"}

    # 6. Regular patient cannot access /api/admin/doctors
    pat_sfx = uuid.uuid4().hex[:6]
    pat_res = client.post(
        "/api/auth/register",
        json={
            "role": "patient",
            "full_name": "Regular Patient",
            "email": f"pat.{pat_sfx}@healthsync.pk",
            "date_of_birth": "1995-01-01",
            "gender": "Male",
        },
    )
    pat_headers = {"Authorization": f"Bearer {pat_res.json()['jwt']}"}
    assert client.get("/api/admin/doctors", headers=pat_headers).status_code == 403

    # 7. Super Admin sees both pending doctors in queue
    queue_res = client.get("/api/admin/doctors?status=pending", headers=admin_headers)
    assert queue_res.status_code == 200, queue_res.text
    pending_ids = {d["doctor_id"] for d in queue_res.json()["doctors"]}
    assert doc_approve["doctor_id"] in pending_ids
    assert doc_reject["doctor_id"] in pending_ids

    # 8. Super Admin rejects doc_reject with reason -> login blocked with reason
    rej_res = client.post(
        f"/api/admin/doctors/{doc_reject['doctor_id']}/reject",
        json={"reason": "PMDC license number not found in registry."},
        headers=admin_headers,
    )
    assert rej_res.status_code == 200, rej_res.text
    assert rej_res.json()["status"] == "rejected"

    rej_login = client.post(
        "/api/auth/login",
        json={"email": doc_reject["email"], "password": doc_reject["password"], "role": "doctor"},
    )
    assert rej_login.status_code == 403
    assert rej_login.json()["detail"]["error"] == "DoctorRejected"
    assert "PMDC license number" in rej_login.json()["detail"]["message"]

    # 9. Super Admin approves doc_approve -> login succeeds + QR works!
    app_res = client.post(
        f"/api/admin/doctors/{doc_approve['doctor_id']}/approve",
        headers=admin_headers,
    )
    assert app_res.status_code == 200, app_res.text
    assert app_res.json()["status"] == "approved"

    ok_login = client.post(
        "/api/auth/login",
        json={"email": doc_approve["email"], "password": doc_approve["password"], "role": "doctor"},
    )
    assert ok_login.status_code == 200, ok_login.text
    doc_headers = {"Authorization": f"Bearer {ok_login.json()['jwt']}"}

    qr_res = client.post("/api/linking/doctor/qr", headers=doc_headers)
    assert qr_res.status_code == 200

    # 10. Revoking doc_approve immediately invalidates their existing session token!
    revoke_res = client.post(
        f"/api/admin/doctors/{doc_approve['doctor_id']}/reject",
        json={"reason": "License suspended pending audit."},
        headers=admin_headers,
    )
    assert revoke_res.status_code == 200
    assert client.post("/api/linking/doctor/qr", headers=doc_headers).status_code == 403
