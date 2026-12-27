"""
HealthSync Authentication & Authorization Automated Test Suite
Validates Sprint 1 deliverables against test cases TC-01, TC-02, TC-03, and US-04.
"""

import sys
import os
import uuid
import pytest
from fastapi.testclient import TestClient

# Ensure backend root on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app

client = TestClient(app)


def test_health_check():
    """Verifies server health and diagnostics endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"


def test_tc01_patient_registration_success():
    """TC-01: Register with a valid, unused email -> Account created & JWT returned."""
    unique_suffix = uuid.uuid4().hex[:6]
    payload = {
        "role": "patient",
        "full_name": "Ayesha Khan",
        "email": f"ayesha.{unique_suffix}@healthsync.pk",
        "date_of_birth": "1974-05-12",
        "gender": "Female",
        "contact_number": "+923001234567"
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "user_id" in data
    assert "jwt" in data
    assert "refresh_token" in data
    assert data["role"] == "patient"
    assert data["full_name"] == "Ayesha Khan"


def test_tc02_patient_registration_duplicate_rejected():
    """TC-02: Register with an already-used email -> Registration rejected with 409 Conflict."""
    unique_suffix = uuid.uuid4().hex[:6]
    test_email = f"ayesha.dup.{unique_suffix}@healthsync.pk"
    payload = {
        "role": "patient",
        "full_name": "Ayesha Duplicate",
        "email": test_email,
        "date_of_birth": "1980-01-01",
        "gender": "Female"
    }
    # First registration
    res1 = client.post("/api/auth/register", json=payload)
    assert res1.status_code == 201

    # Second registration with exact same email
    res2 = client.post("/api/auth/register", json=payload)
    assert res2.status_code == 409
    assert "already registered" in res2.json()["detail"].lower()


def test_doctor_registration_success():
    """Verifies US-02: Physician registration with PMDC and specialization."""
    unique_suffix = uuid.uuid4().hex[:6]
    payload = {
        "role": "doctor",
        "full_name": "Dr. Imran Sheikh",
        "email": f"imran.{unique_suffix}@healthsync.pk",
        "pmdc_number": f"PMDC-{unique_suffix}-P",
        "specialization": "Endocrinology",
        "clinic_name": "National Diabetes Centre Lahore"
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["role"] == "doctor"
    assert "jwt" in data


def test_doctor_duplicate_pmdc_rejected():
    """Verifies rejection of duplicate PMDC registration."""
    unique_suffix = uuid.uuid4().hex[:6]
    pmdc_num = f"PMDC-{unique_suffix}-P"
    payload = {
        "role": "doctor",
        "full_name": "Dr. Imran Sheikh",
        "email": f"doc1.{unique_suffix}@healthsync.pk",
        "pmdc_number": pmdc_num,
        "specialization": "Endocrinology"
    }
    # First registration
    res1 = client.post("/api/auth/register", json=payload)
    assert res1.status_code == 201

    # Second doctor with duplicate PMDC
    payload2 = {
        "role": "doctor",
        "full_name": "Dr. Second Doctor",
        "email": f"doc2.{unique_suffix}@healthsync.pk",
        "pmdc_number": pmdc_num,
        "specialization": "General Medicine"
    }
    res2 = client.post("/api/auth/register", json=payload2)
    assert res2.status_code == 409
    assert "pmdc" in res2.json()["detail"].lower()


def test_login_direct_email():
    """Verifies login via email lookup."""
    unique_suffix = uuid.uuid4().hex[:6]
    test_email = f"ayesha.login.{unique_suffix}@healthsync.pk"
    reg_payload = {
        "role": "patient",
        "full_name": "Ayesha Login",
        "email": test_email,
        "date_of_birth": "1985-02-14",
        "gender": "Female"
    }
    reg_res = client.post("/api/auth/register", json=reg_payload)
    assert reg_res.status_code == 201

    # Now login with the newly created email
    login_payload = {
        "email": test_email,
        "role": "patient"
    }
    response = client.post("/api/auth/login", json=login_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["role"] == "patient"
    assert "jwt" in data


def test_token_refresh():
    """Verifies access token renewal via refresh token."""
    unique_suffix = uuid.uuid4().hex[:6]
    test_email = f"ayesha.ref.{unique_suffix}@healthsync.pk"
    reg_payload = {
        "role": "patient",
        "full_name": "Ayesha Refresh",
        "email": test_email,
        "date_of_birth": "1990-07-20",
        "gender": "Female"
    }
    reg_res = client.post("/api/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    refresh_token = reg_res.json()["refresh_token"]

    # Refresh
    refresh_res = client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
    assert refresh_res.status_code == 200
    assert "jwt" in refresh_res.json()


def test_tc04_qr_token_generation_and_security():
    """Verifies US-04: Patient generating scoped QR token for doctor linking."""
    unique_suffix = uuid.uuid4().hex[:6]
    test_email = f"ayesha.qr.{unique_suffix}@healthsync.pk"
    reg_payload = {
        "role": "patient",
        "full_name": "Ayesha QR",
        "email": test_email,
        "date_of_birth": "1988-11-05",
        "gender": "Female"
    }
    reg_res = client.post("/api/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    jwt_token = reg_res.json()["jwt"]
    patient_id = reg_res.json()["user_id"]

    headers = {"Authorization": f"Bearer {jwt_token}"}
    response = client.get(f"/api/patients/{patient_id}/qr", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["patient_id"] == patient_id
    assert "qr_payload" in data
    assert "scoped_access_token" in data
    assert "portal.healthsync.app" in data["qr_payload"]


def test_tc03_unauthorized_access_protection():
    """TC-03: Access protected endpoint with invalid/expired token returns 401."""
    headers = {"Authorization": "Bearer invalid_or_expired_token"}
    response = client.get("/api/auth/me", headers=headers)
    assert response.status_code == 401


def test_sim_otp_pin_persistent_login_and_dashboard():
    """Verifies first-time Email OTP -> Complete Profile & PIN -> Persistent 4-Digit PIN Login -> Live Dashboard."""
    rand_digits = str(uuid.uuid4().int)[:7]
    test_phone = f"0300{rand_digits}"
    test_email = f"zain_{rand_digits}@gmail.com"

    # 1. Request Email OTP for Sign Up
    otp_res = client.post(
        "/api/auth/send-otp",
        json={"phone_number": test_phone, "email": test_email, "purpose": "signup"}
    )
    assert otp_res.status_code == 200
    otp_data = otp_res.json()
    assert otp_data["status"] == "sent"
    assert len(otp_data["otp_code"]) == 6
    assert otp_data["is_existing_user"] is False

    # 2. Verify OTP (First time -> is_new_user == True + signed signup action_token)
    ver_res = client.post(
        "/api/auth/verify-otp",
        json={"phone_number": test_phone, "otp_code": otp_data["otp_code"], "purpose": "signup"}
    )
    assert ver_res.status_code == 200
    ver_data = ver_res.json()
    assert ver_data["is_new_user"] is True
    signup_token = ver_data["action_token"]

    # 3. Complete Profile & Set 4-Digit PIN
    comp_res = client.post(
        "/api/auth/complete-profile",
        json={
            "phone_number": test_phone,
            "email": test_email,
            "signup_token": signup_token,
            "full_name": "Zain Ul Abideen",
            "date_of_birth": "1998-04-15",
            "gender": "Male",
            "blood_group": "B+",
            "chronic_conditions": "None reported",
            "current_medications": "Vitamin D",
            "allergies": "Penicillin",
            "pin": "4829"
        }
    )
    assert comp_res.status_code == 201
    comp_data = comp_res.json()
    user_id = comp_data["user_id"]
    assert comp_data["full_name"] == "Zain Ul Abideen"
    assert comp_data["profile"]["has_pin"] is True

    # 4. Subsequent Login using only 4-Digit PIN (no OTP required!)
    pin_res = client.post(
        "/api/auth/pin-login",
        json={"user_id": user_id, "pin": "4829"}
    )
    assert pin_res.status_code == 200
    assert pin_res.json()["user_id"] == user_id

    # Wrong PIN rejected
    bad_pin_res = client.post(
        "/api/auth/pin-login",
        json={"user_id": user_id, "pin": "0000"}
    )
    assert bad_pin_res.status_code == 401

    # 5. Live Dynamic Dashboard for newly created user (zero hardcoded static reports)
    dash_res = client.get(
        f"/api/patients/{user_id}/dashboard",
        headers={"Authorization": f"Bearer {pin_res.json()['jwt']}"}
    )
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["patient"]["full_name"] == "Zain Ul Abideen"
    assert dash["patient"]["blood_group"] == "B+"
    assert dash["total_reports"] == 0
    assert dash["health_score"] is None
