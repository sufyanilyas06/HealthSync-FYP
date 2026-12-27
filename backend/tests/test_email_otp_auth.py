"""
HealthSync Production Auth Flow Tests
Verifies:
  1. Real Email OTP Sign Up (with 409 conflict rejection for duplicate phone/email)
  2. Strict separation between Sign Up and Sign In (no accidental profile overwrite)
  3. Returning user Sign In via Phone or Email + 4-Digit PIN
  4. Brute-force PIN lockout (5 wrong tries -> 423 Locked for 15 min)
  5. Forgot PIN recovery via Email OTP -> signed pin_reset token -> unlocks & keeps reports
  6. Authenticated Change PIN requiring current PIN verification
"""

import uuid
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings

client = TestClient(app)


def _unique_phone_and_email():
    suffix = uuid.uuid4().hex[:7]
    # 7 random digits -> +92300XXXXXXX
    digits = "".join(str(int(c, 16) % 10) for c in suffix)
    phone = f"+92300{digits}"
    email = f"patient_{suffix}@gmail.com"
    return phone, email


def test_full_signup_signin_lockout_forgot_pin_and_change_pin():
    phone, email = _unique_phone_and_email()

    # 1. Sign Up: Request Email OTP
    r_otp = client.post(
        "/api/auth/send-otp",
        json={"phone_number": phone, "email": email, "purpose": "signup"},
    )
    assert r_otp.status_code == 200, r_otp.text
    otp_data = r_otp.json()
    assert otp_data["purpose"] == "signup"
    assert otp_data["delivery_channel"] == "dev_log"
    assert otp_data["masked_email"].endswith("@gmail.com")
    otp_code = otp_data["otp_code"]
    assert otp_code and len(otp_code) == 6

    # 2. Wrong OTP fails with remaining attempts
    r_bad = client.post(
        "/api/auth/verify-otp",
        json={"phone_number": phone, "otp_code": "000000", "purpose": "signup"},
    )
    assert r_bad.status_code == 401
    assert "remaining" in r_bad.json()["detail"].lower()

    # 3. Verify correct OTP -> receive signed signup action_token
    r_ver = client.post(
        "/api/auth/verify-otp",
        json={"phone_number": phone, "otp_code": otp_code, "purpose": "signup"},
    )
    assert r_ver.status_code == 200, r_ver.text
    ver_data = r_ver.json()
    assert ver_data["is_new_user"] is True
    signup_token = ver_data["action_token"]
    assert signup_token

    # 4. Complete profile + set 4-digit PIN (1234)
    r_comp = client.post(
        "/api/auth/complete-profile",
        json={
            "phone_number": phone,
            "email": email,
            "full_name": "Sufyan Patient",
            "date_of_birth": "1998-06-15",
            "gender": "Male",
            "blood_group": "B+",
            "pin": "1234",
            "signup_token": signup_token,
        },
    )
    assert r_comp.status_code == 201, r_comp.text
    created = r_comp.json()
    patient_id = created["user_id"]
    jwt_token = created["jwt"]
    assert created["profile"]["email_address"] == email

    # 5. Re-registering the SAME phone or email on Sign Up MUST return 409 Conflict!
    r_dup_phone = client.post(
        "/api/auth/send-otp",
        json={"phone_number": phone, "email": f"other_{uuid.uuid4().hex[:6]}@gmail.com", "purpose": "signup"},
    )
    assert r_dup_phone.status_code == 409

    r_dup_email = client.post(
        "/api/auth/send-otp",
        json={"phone_number": "+923119988776", "email": email, "purpose": "signup"},
    )
    assert r_dup_email.status_code == 409

    # 6. Returning user Sign In via Phone + PIN (no OTP needed!)
    r_login_phone = client.post(
        "/api/auth/pin-login",
        json={"phone_number": phone, "pin": "1234"},
    )
    assert r_login_phone.status_code == 200, r_login_phone.text
    assert r_login_phone.json()["user_id"] == patient_id

    # 7. Returning user Sign In via Email + PIN
    r_login_email = client.post(
        "/api/auth/pin-login",
        json={"identifier": email, "pin": "1234"},
    )
    assert r_login_email.status_code == 200
    assert r_login_email.json()["user_id"] == patient_id

    # 8. Brute-force PIN protection: 5 wrong attempts -> 423 Locked
    for i in range(4):
        r_wrong = client.post("/api/auth/pin-login", json={"phone_number": phone, "pin": "9999"})
        assert r_wrong.status_code == 401
    r_lock = client.post("/api/auth/pin-login", json={"phone_number": phone, "pin": "9999"})
    assert r_lock.status_code == 423

    # Even the correct PIN is blocked while locked
    r_still_locked = client.post("/api/auth/pin-login", json={"phone_number": phone, "pin": "1234"})
    assert r_still_locked.status_code == 423

    # 9. Forgot PIN via Email OTP -> unlocks & sets new PIN (5678) without wiping profile!
    r_forgot = client.post(
        "/api/auth/send-otp",
        json={"identifier": phone, "purpose": "reset_pin"},
    )
    assert r_forgot.status_code == 200, r_forgot.text
    reset_otp = r_forgot.json()["otp_code"]
    assert reset_otp

    r_ver_reset = client.post(
        "/api/auth/verify-otp",
        json={"phone_number": phone, "otp_code": reset_otp, "purpose": "reset_pin"},
    )
    assert r_ver_reset.status_code == 200, r_ver_reset.text
    reset_token = r_ver_reset.json()["action_token"]
    assert reset_token

    r_reset = client.post(
        "/api/auth/reset-pin",
        json={"phone_number": phone, "reset_token": reset_token, "new_pin": "5678"},
    )
    assert r_reset.status_code == 200, r_reset.text
    assert r_reset.json()["user_id"] == patient_id
    assert r_reset.json()["full_name"] == "Sufyan Patient"
    new_jwt = r_reset.json()["jwt"]

    # New PIN works & account is unlocked
    r_new_login = client.post("/api/auth/pin-login", json={"phone_number": phone, "pin": "5678"})
    assert r_new_login.status_code == 200

    # 10. In-app Change PIN requires valid JWT + correct current PIN
    r_bad_change = client.post(
        "/api/auth/change-pin",
        headers={"Authorization": f"Bearer {new_jwt}"},
        json={"current_pin": "0000", "new_pin": "4321"},
    )
    assert r_bad_change.status_code == 401

    r_good_change = client.post(
        "/api/auth/change-pin",
        headers={"Authorization": f"Bearer {new_jwt}"},
        json={"current_pin": "5678", "new_pin": "4321"},
    )
    assert r_good_change.status_code == 200
    assert client.post("/api/auth/pin-login", json={"phone_number": phone, "pin": "4321"}).status_code == 200


def test_production_never_leaks_otp_when_unconfigured(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "BREVO_API_KEY", "")
    monkeypatch.setattr(settings, "SMTP_USER", "")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "")
    monkeypatch.setattr(settings, "ALLOW_DEV_OTP_FALLBACK", False)

    phone, email = _unique_phone_and_email()
    resp = client.post(
        "/api/auth/send-otp",
        json={"phone_number": phone, "email": email, "purpose": "signup"},
    )
    assert resp.status_code == 503
    assert "otp_code" not in resp.text
