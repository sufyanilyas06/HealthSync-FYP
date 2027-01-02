"""
HealthSync Authentication Router
Implements REST endpoints for user registration, session login, token refresh, and scoped QR linking.
Complies with SDS Section 6 API Contracts and Section 10.2 Security requirements.
"""

import random
import re
import secrets
from datetime import datetime, timezone, timedelta
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.auth.security import (
    create_access_token,
    create_refresh_token,
    create_scoped_qr_token,
    create_action_token,
    verify_action_token,
    decode_token,
    verify_firebase_id_token,
    hash_pin,
    verify_pin,
    hash_password_pbkdf2,
    verify_password_pbkdf2
)
from app.auth.rbac import get_current_user
from app.services.email_service import (
    send_otp_email,
    send_new_doctor_alert_to_admin,
    mask_email,
    EmailServiceNotConfiguredError,
    EmailDeliveryError,
)
from app.schemas.auth_schemas import (
    UserRegisterRequest,
    UserLoginRequest,
    TokenResponse,
    RefreshTokenRequest,
    QRTokenResponse,
    UserProfileResponse,
    SendOtpRequest,
    SendOtpResponse,
    VerifyOtpRequest,
    VerifyOtpResponse,
    CompleteProfileRequest,
    SetPinRequest,
    ResetPinRequest,
    ChangePinRequest,
    PinLoginRequest,
    UpdateProfileRequest
)
from database.connection import get_db
from database.models import Patient, Doctor, OtpVerification

router = APIRouter(prefix="/api", tags=["Authentication & Profiles"])


def normalize_pakistani_phone(phone: str) -> str:
    """Normalizes any Pakistani phone number input into E.164 format (+923XXXXXXXXX)."""
    digits = re.sub(r"[^\d]", "", phone or "")
    if digits.startswith("0092"):
        digits = digits[4:]
    elif digits.startswith("92") and len(digits) >= 12:
        digits = digits[2:]
    elif digits.startswith("0"):
        digits = digits[1:]
    return f"+92{digits}"


def _find_patient_by_phone(db: Session, raw_phone: str):
    """Finds a patient matching normalized or raw phone number formats."""
    norm = normalize_pakistani_phone(raw_phone)
    digits_10 = norm.replace("+92", "")
    candidates = [
        norm,
        f"+92 {digits_10}",
        f"0{digits_10}",
        digits_10,
        raw_phone.strip()
    ]
    if len(digits_10) == 10:
        candidates.append(f"+92 {digits_10[:3]} {digits_10[3:6]} {digits_10[6:]}")
    return db.query(Patient).filter(Patient.contact_number.in_(candidates)).first()


@router.post(
    "/auth/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new Patient or Physician"
)
async def register_user(
    request: UserRegisterRequest,
    db: Session = Depends(get_db)
):
    """
    Registers a new patient or doctor account in compliance with US-01 and US-02.
    Ensures unique email addresses and PMDC numbers.
    Issues a 60-minute HealthSync JWT upon successful creation.
    """
    # 1. Resolve Firebase UID if provided
    firebase_uid = None
    if request.firebase_token:
        try:
            fb_info = verify_firebase_id_token(request.firebase_token)
            firebase_uid = fb_info.get("uid")
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Firebase token verification failed: {str(e)}"
            )
    else:
        # Generate clean synthetic UID for direct registration
        firebase_uid = f"hs_{request.role}_{request.email.split('@')[0]}"

    profile_dict = None

    # 2. Patient Registration Branch
    if request.role == "patient":
        # Check duplicate email
        existing_patient = db.query(Patient).filter(Patient.email_address == str(request.email)).first()
        if existing_patient:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A patient with this email address is already registered."
            )
        
        # Check duplicate firebase_uid
        existing_uid = db.query(Patient).filter(Patient.firebase_uid == firebase_uid).first()
        if existing_uid:
            firebase_uid = f"{firebase_uid}_{datetime.now().strftime('%M%S')}"

        new_patient = Patient(
            firebase_uid=firebase_uid,
            full_name=request.full_name,
            email_address=str(request.email),
            date_of_birth=request.date_of_birth,
            gender=request.gender,
            contact_number=request.contact_number
        )
        db.add(new_patient)
        db.commit()
        db.refresh(new_patient)

        user_id = str(new_patient.patient_id)
        role = "patient"
        name = new_patient.full_name
        profile_dict = new_patient.to_dict()

    # 3. Doctor Registration Branch
    elif request.role == "doctor":
        doc_email = str(request.email).lower().strip()
        pmdc_clean = request.pmdc_number.strip()

        # Check duplicate PMDC number
        existing_pmdc = db.query(Doctor).filter(Doctor.pmdc_number == pmdc_clean).first()
        if existing_pmdc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"PMDC number '{pmdc_clean}' is already registered with another physician."
            )

        # Check duplicate Doctor email
        existing_doc_email = db.query(Doctor).filter(Doctor.email_address == doc_email).first()
        if existing_doc_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A physician with this email address is already registered."
            )

        # Check duplicate firebase_uid
        existing_uid = db.query(Doctor).filter(Doctor.firebase_uid == firebase_uid).first()
        if existing_uid:
            firebase_uid = f"{firebase_uid}_{datetime.now().strftime('%M%S')}"

        pwd_hash = hash_password_pbkdf2(request.password) if request.password else None

        new_doctor = Doctor(
            firebase_uid=firebase_uid,
            full_name=request.full_name.strip(),
            email_address=doc_email,
            password_hash=pwd_hash,
            pmdc_number=pmdc_clean,
            specialization=request.specialization.strip(),
            clinic_name=request.clinic_name.strip() if request.clinic_name else None,
            verification_status="pending",
        )
        db.add(new_doctor)
        db.commit()
        db.refresh(new_doctor)

        # Best-effort notification to Super Admin email (never blocks physician signup)
        try:
            admin_email = (settings.SUPER_ADMIN_EMAIL or "").strip()
            if admin_email:
                send_new_doctor_alert_to_admin(
                    admin_email=admin_email,
                    doctor_name=new_doctor.full_name,
                    doctor_email=doc_email,
                    pmdc_number=pmdc_clean,
                    specialization=new_doctor.specialization,
                    clinic_name=new_doctor.clinic_name or "",
                )
        except Exception:
            pass

        # Physicians MUST be verified & approved by Super Admin before receiving an active session JWT
        return TokenResponse(
            user_id=str(new_doctor.doctor_id),
            role="doctor",
            full_name=new_doctor.full_name,
            jwt="",
            refresh_token="",
            expires_in=0,
            verification_status="pending",
            requires_verification=True,
            message=(
                "Your physician registration has been submitted for PMDC credential review. "
                "You will receive an email confirmation once our verification team approves your account."
            ),
            profile=new_doctor.to_dict(),
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Role must be either 'patient' or 'doctor'"
        )

    # 4. Mint Session Tokens (60-minute access token + 7-day refresh token)
    token_claims = {"sub": user_id, "role": role, "name": name}
    access_token = create_access_token(token_claims)
    refresh_token = create_refresh_token(token_claims)

    return TokenResponse(
        user_id=user_id,
        role=role,
        full_name=name,
        jwt=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        profile=profile_dict
    )


@router.post(
    "/auth/login",
    response_model=TokenResponse,
    summary="Authenticate and issue session JWT tokens"
)
async def login_user(
    request: UserLoginRequest,
    db: Session = Depends(get_db)
):
    """
    Authenticates a user via Firebase ID Token or email lookup.
    Issues a signed 60-minute JWT session token and refresh token.
    """
    user_id = None
    role = request.role or "patient"
    full_name = None

    # Case A: Firebase Token Authentication
    if request.firebase_token:
        try:
            fb_info = verify_firebase_id_token(request.firebase_token)
            firebase_uid = fb_info.get("uid")
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Firebase identity verification failed: {str(e)}"
            )

        # Look up user by firebase_uid
        if role == "doctor":
            doctor = db.query(Doctor).filter(Doctor.firebase_uid == firebase_uid).first()
            if doctor:
                user_id = str(doctor.doctor_id)
                full_name = doctor.full_name
        else:
            patient = db.query(Patient).filter(Patient.firebase_uid == firebase_uid).first()
            if patient:
                user_id = str(patient.patient_id)
                full_name = patient.full_name
                role = "patient"

        # Fallback check across both tables if not found in primary role
        if not user_id:
            patient = db.query(Patient).filter(Patient.firebase_uid == firebase_uid).first()
            if patient:
                user_id = str(patient.patient_id)
                full_name = patient.full_name
                role = "patient"
            else:
                doctor = db.query(Doctor).filter(Doctor.firebase_uid == firebase_uid).first()
                if doctor:
                    user_id = str(doctor.doctor_id)
                    full_name = doctor.full_name
                    role = "doctor"

        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Account not found. Please register first."
            )

    # Case B: Direct Email / PMDC Credential Lookup
    elif request.email:
        identifier = str(request.email).strip()
        profile_dict = None
        if role == "doctor":
            doctor = db.query(Doctor).filter(
                (Doctor.email_address == identifier.lower()) | (Doctor.pmdc_number == identifier)
            ).first()
            if not doctor:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="No physician account found for that email or PMDC license ID. Please register first."
                )
            if doctor.password_hash:
                if not request.password or not verify_password_pbkdf2(request.password, doctor.password_hash):
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Invalid password. Please verify your credentials."
                    )
            doc_status = (doctor.verification_status or "approved").lower()
            if doc_status == "pending":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={
                        "error": "DoctorPendingVerification",
                        "verification_status": "pending",
                        "message": (
                            "Your physician account is still under review by the HealthSync Verification Team. "
                            "You will receive an email as soon as your PMDC credentials are approved."
                        ),
                    },
                )
            if doc_status == "rejected":
                reason = (doctor.rejection_reason or "").strip()
                reason_suffix = f" Reason: {reason}" if reason else ""
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={
                        "error": "DoctorRejected",
                        "verification_status": "rejected",
                        "rejection_reason": reason,
                        "message": (
                            f"Your physician registration was not approved by the verification team.{reason_suffix} "
                            "Please contact HealthSync support for assistance."
                        ),
                    },
                )
            user_id = str(doctor.doctor_id)
            full_name = doctor.full_name
            profile_dict = doctor.to_dict()
        else:
            patient = db.query(Patient).filter(Patient.email_address == identifier).first()
            if patient:
                user_id = str(patient.patient_id)
                full_name = patient.full_name
                role = "patient"
                profile_dict = patient.to_dict()
            else:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Patient not found with specified email address"
                )
    else:
        profile_dict = None

    # Mint Tokens
    token_claims = {"sub": user_id, "role": role, "name": full_name}
    access_token = create_access_token(token_claims)
    refresh_token = create_refresh_token(token_claims)

    return TokenResponse(
        user_id=user_id,
        role=role,
        full_name=full_name,
        jwt=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        profile=profile_dict
    )


@router.post(
    "/auth/refresh",
    summary="Renew expired access token using refresh token"
)
async def refresh_access_token(
    request: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """
    Exchanges a valid refresh token for a newly signed 60-minute access token.
    Validates token signature and ensures token type is 'refresh'.
    """
    try:
        payload = decode_token(request.refresh_token)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired refresh token: {str(e)}"
        )

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provided token is not a refresh token"
        )

    user_id = payload.get("sub")
    role = payload.get("role")
    name = payload.get("name", "")

    # Mint new access token
    new_access_token = create_access_token({"sub": user_id, "role": role, "name": name})
    return {"jwt": new_access_token, "token_type": "Bearer", "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60}


@router.get(
    "/patients/{id}/qr",
    response_model=QRTokenResponse,
    summary="Generate secure QR code and scoped access token for doctor linking"
)
async def generate_patient_qr_access(
    id: UUID,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Realizes US-04:
    Generates a per-patient QR payload and 24-hour scoped access token.
    Enforces that patients can only generate QR linking tokens for their own records.
    """
    patient_id_str = str(id)

    # Security check: User must be this patient or a clinician
    if current_user.get("role") == "patient" and current_user.get("user_id") != patient_id_str:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You can only generate a sharing QR code for your own medical record."
        )

    # Verify patient exists
    patient = db.query(Patient).filter(Patient.patient_id == id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )

    # Mint 24-hour scoped token
    scoped_token = create_scoped_qr_token(patient_id_str, expires_hours=settings.QR_TOKEN_EXPIRE_HOURS)
    expiry_time = datetime.now(timezone.utc) + timedelta(hours=settings.QR_TOKEN_EXPIRE_HOURS)
    
    # URL encoded in QR
    qr_url = f"https://portal.healthsync.app/patient/{patient_id_str}?token={scoped_token}"

    return QRTokenResponse(
        patient_id=patient_id_str,
        qr_payload=qr_url,
        scoped_access_token=scoped_token,
        expires_at=expiry_time.isoformat()
    )


@router.get(
    "/auth/me",
    response_model=UserProfileResponse,
    summary="Retrieve authenticated user profile"
)
async def get_current_user_profile(
    current_user: dict = Depends(get_current_user)
):
    """Returns the profile information of the currently authenticated session."""
    entity = current_user.get("entity")
    extra_details = {}
    
    if current_user.get("role") == "patient" and entity:
        extra_details = {
            "date_of_birth": entity.date_of_birth.isoformat() if entity.date_of_birth else None,
            "gender": entity.gender,
            "contact_number": entity.contact_number,
            "blood_group": getattr(entity, "blood_group", "O+") or "O+",
            "chronic_conditions": getattr(entity, "chronic_conditions", "None reported") or "None reported",
            "current_medications": getattr(entity, "current_medications", "None reported") or "None reported",
            "allergies": getattr(entity, "allergies", "No known allergies") or "No known allergies",
            "has_pin": bool(getattr(entity, "pin_hash", None)),
        }
    elif current_user.get("role") == "doctor" and entity:
        extra_details = {
            "pmdc_number": entity.pmdc_number,
            "specialization": entity.specialization,
            "clinic_name": entity.clinic_name,
        }

    return UserProfileResponse(
        user_id=current_user.get("user_id"),
        role=current_user.get("role"),
        full_name=current_user.get("full_name") or current_user.get("email"),
        email=current_user.get("email"),
        created_at=entity.created_at.isoformat() if entity and hasattr(entity, "created_at") else None,
        extra_details=extra_details
    )


# ─────────────────────────────────────────────────────────────────────────────
# Market-Ready Mobile Phone OTP + 4-Digit Persistent PIN Authentication
# ─────────────────────────────────────────────────────────────────────────────

MAX_PIN_ATTEMPTS = 5
PIN_LOCKOUT_MINUTES = 15
MAX_OTP_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 45


def _find_patient_by_identifier(db: Session, identifier: str):
    """Finds a patient by email address or Pakistani phone number."""
    cleaned = (identifier or "").strip()
    if not cleaned:
        return None
    if "@" in cleaned:
        return db.query(Patient).filter(Patient.email_address == cleaned.lower()).first()
    return _find_patient_by_phone(db, cleaned)


def _is_valid_4_digit_pin(pin: str) -> bool:
    return bool(re.fullmatch(r"\d{4,6}", (pin or "").strip()))


@router.post(
    "/auth/send-otp",
    response_model=SendOtpResponse,
    summary="Generate and dispatch a real 6-digit Email OTP (Sign Up or Forgot PIN)"
)
async def send_mobile_otp(
    request: SendOtpRequest,
    db: Session = Depends(get_db)
):
    """
    Dispatches a real server-side 6-digit OTP via Email (Brevo API / SMTP):
    - purpose='signup': Ensures phone & email are NOT already registered (409 if existing),
      then sends a real 6-digit OTP to the provided email.
    - purpose='reset_pin': Looks up the existing patient by phone/email (404 if not found),
      then sends a real 6-digit PIN-reset OTP to their registered email.
    Never leaks otp_code in production responses.
    """
    purpose = request.purpose or "signup"
    now_utc = datetime.now(timezone.utc)

    if purpose == "signup":
        if not request.phone_number:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please enter your Pakistani mobile number to sign up."
            )
        norm_phone = normalize_pakistani_phone(request.phone_number)
        if len(norm_phone) != 13 or not norm_phone.startswith("+923"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please enter a valid 10-digit Pakistani mobile number (3XX XXX XXXX)."
            )
        if not request.email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please enter your email address to receive your real 6-digit verification code."
            )
        target_email = str(request.email).strip().lower()

        existing_by_phone = _find_patient_by_phone(db, norm_phone)
        if existing_by_phone:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this mobile number already exists. Please switch to Sign In with your 4-digit PIN."
            )
        existing_by_email = db.query(Patient).filter(Patient.email_address == target_email).first()
        if existing_by_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists. Please switch to Sign In instead."
            )
        existing_patient = None
        full_name = ""

    else:  # purpose == "reset_pin"
        lookup = (request.identifier or request.phone_number or (str(request.email) if request.email else "")).strip()
        if not lookup:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please enter your registered mobile number or email address."
            )
        existing_patient = _find_patient_by_identifier(db, lookup)
        if not existing_patient:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No HealthSync account found for that phone number or email. Please Sign Up first."
            )
        norm_phone = normalize_pakistani_phone(existing_patient.contact_number or request.phone_number or "")
        if len(norm_phone) < 12:
            norm_phone = f"email:{existing_patient.email_address.lower()}"

        # Handle legacy placeholder emails (@healthsync.pk) gracefully if user supplies their real email
        stored_email = (existing_patient.email_address or "").strip().lower()
        if stored_email.endswith("@healthsync.pk"):
            if request.email:
                candidate = str(request.email).strip().lower()
                clash = db.query(Patient).filter(
                    Patient.email_address == candidate,
                    Patient.patient_id != existing_patient.patient_id,
                ).first()
                if clash:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="That email address is already linked to another account."
                    )
                target_email = candidate
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="This legacy account does not have a real email linked yet. Please enter your email address to receive the PIN reset code."
                )
        else:
            target_email = stored_email
        full_name = existing_patient.full_name or ""

    # Resend cooldown check (enforced in production when same purpose was just sent)
    record = db.query(OtpVerification).filter(OtpVerification.phone_number == norm_phone).first()
    if record and record.last_sent_at and settings.ENVIRONMENT.lower() == "production":
        last_sent = record.last_sent_at
        if last_sent.tzinfo is None:
            last_sent = last_sent.replace(tzinfo=timezone.utc)
        elapsed = (now_utc - last_sent).total_seconds()
        if elapsed < OTP_RESEND_COOLDOWN_SECONDS and record.purpose == purpose:
            wait_sec = int(OTP_RESEND_COOLDOWN_SECONDS - elapsed)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {wait_sec} seconds before requesting another OTP."
            )

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    expires_at = now_utc + timedelta(minutes=5)

    # Dispatch real Email OTP BEFORE committing record so failed deliveries don't lock cooldown
    try:
        delivery_channel = send_otp_email(
            to_email=target_email,
            otp_code=otp_code,
            purpose=purpose,
            full_name=full_name,
        )
    except EmailServiceNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc)
        ) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not deliver OTP email right now. Please try again in a moment. ({exc})"
        ) from exc

    if record:
        record.email = target_email
        record.purpose = purpose
        record.otp_code = otp_code
        record.attempts = 0
        record.expires_at = expires_at
        record.last_sent_at = now_utc
        record.verified = "false"
    else:
        record = OtpVerification(
            phone_number=norm_phone,
            email=target_email,
            purpose=purpose,
            otp_code=otp_code,
            attempts=0,
            expires_at=expires_at,
            last_sent_at=now_utc,
            verified="false"
        )
        db.add(record)
    db.commit()

    masked = mask_email(target_email)
    is_prod = settings.ENVIRONMENT.lower() == "production"

    return SendOtpResponse(
        status="sent",
        phone_number=norm_phone,
        masked_email=masked,
        delivery_channel=delivery_channel,
        purpose=purpose,
        otp_code=None if is_prod else (otp_code if delivery_channel == "dev_log" else None),
        expires_in=300,
        is_existing_user=existing_patient is not None,
        has_pin=bool(existing_patient and existing_patient.pin_hash),
        full_name=existing_patient.full_name if existing_patient else None,
        message=f"A 6-digit verification code has been sent to {masked}."
    )


@router.post(
    "/auth/verify-otp",
    response_model=VerifyOtpResponse,
    summary="Verify 6-digit Email OTP and mint a signed single-purpose action token"
)
async def verify_mobile_otp(
    request: VerifyOtpRequest,
    db: Session = Depends(get_db)
):
    """
    Verifies the 6-digit OTP code sent via real Email OTP service.
    Enforces expiry (5 min) and max 5 verification attempts per OTP.
    Issues a signed short-lived `action_token`:
    - purpose='signup': type='signup_verified' -> authorizes /api/auth/complete-profile
    - purpose='reset_pin': type='pin_reset' -> authorizes /api/auth/reset-pin
    """
    raw_key = request.phone_number.strip()
    norm_phone = raw_key if raw_key.startswith("email:") else normalize_pakistani_phone(raw_key)
    entered_code = request.otp_code.strip()

    record = db.query(OtpVerification).filter(OtpVerification.phone_number == norm_phone).first()
    if not record or record.verified == "true":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active OTP found for this account. Please request a new code."
        )

    if record.purpose != request.purpose:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP purpose mismatch. Please request a fresh verification code."
        )

    now_utc = datetime.now(timezone.utc)
    exp = record.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)

    if now_utc > exp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired. Please tap Resend to receive a new code."
        )

    if (record.attempts or 0) >= MAX_OTP_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many incorrect OTP attempts. Please request a new verification code."
        )

    if not secrets.compare_digest(record.otp_code, entered_code):
        record.attempts = (record.attempts or 0) + 1
        db.commit()
        remaining = max(0, MAX_OTP_ATTEMPTS - record.attempts)
        if remaining == 0:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many incorrect OTP attempts. Please request a new verification code."
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid OTP code. {remaining} attempt{'s' if remaining != 1 else ''} remaining."
        )

    verified_email = record.email
    record.verified = "true"
    record.otp_code = "USED"
    db.commit()

    if request.purpose == "reset_pin":
        patient = _find_patient_by_phone(db, norm_phone)
        if not patient and verified_email:
            patient = db.query(Patient).filter(Patient.email_address == verified_email.lower()).first()
        if not patient:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient account not found."
            )
        reset_token = create_action_token(
            {
                "sub": str(patient.patient_id),
                "phone_number": norm_phone,
                "email": verified_email,
            },
            token_type="pin_reset",
            expires_minutes=15,
        )
        return VerifyOtpResponse(
            status="verified",
            phone_number=norm_phone,
            email=verified_email,
            purpose="reset_pin",
            action_token=reset_token,
            is_new_user=False,
            has_pin=bool(patient.pin_hash),
            user_id=str(patient.patient_id),
            role="patient",
            full_name=patient.full_name,
            profile=patient.to_dict(),
        )

    # Sign-Up verification path
    signup_token = create_action_token(
        {
            "phone_number": norm_phone,
            "email": verified_email,
        },
        token_type="signup_verified",
        expires_minutes=20,
    )
    return VerifyOtpResponse(
        status="verified",
        phone_number=norm_phone,
        email=verified_email,
        purpose="signup",
        action_token=signup_token,
        is_new_user=True,
        has_pin=False,
        user_id=None,
        role="patient",
        full_name=None,
    )


@router.post(
    "/auth/complete-profile",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Complete NEW patient registration after Email OTP verification and set 4-digit PIN"
)
async def complete_patient_profile(
    request: CompleteProfileRequest,
    db: Session = Depends(get_db)
):
    """
    Creates a brand-new patient profile associated with an OTP-verified phone & email,
    stores their hashed 4-digit security PIN, and issues session JWT tokens.
    Refuses to overwrite existing accounts (returns 409 Conflict).
    """
    if not _is_valid_4_digit_pin(request.pin):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Security PIN must be 4 to 6 numeric digits."
        )

    norm_phone = normalize_pakistani_phone(request.phone_number)
    digits_only = norm_phone.replace("+", "")
    verified_email = str(request.email).strip().lower() if request.email else None

    if request.signup_token:
        try:
            claims = verify_action_token(request.signup_token, "signup_verified")
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
        if claims.get("phone_number") != norm_phone:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Verification token does not match this phone number."
            )
        if claims.get("email"):
            verified_email = claims["email"].strip().lower()
    elif settings.ENVIRONMENT.lower() == "production":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email OTP verification is required before creating an account."
        )

    # STRICT conflict protection: NEVER overwrite an existing patient profile!
    if _find_patient_by_phone(db, norm_phone):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number already exists. Please Sign In with your 4-digit PIN."
        )

    email_addr = verified_email or f"user_{digits_only}@healthsync.pk"
    if db.query(Patient).filter(Patient.email_address == email_addr).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists. Please Sign In instead."
        )

    pin_hashed = hash_pin(request.pin)
    fb_uid = f"hs_pat_{digits_only}_{secrets.token_hex(4)}"

    patient = Patient(
        firebase_uid=fb_uid,
        full_name=request.full_name.strip(),
        email_address=email_addr,
        date_of_birth=request.date_of_birth,
        gender=request.gender,
        contact_number=norm_phone,
        blood_group=request.blood_group or "O+",
        chronic_conditions=request.chronic_conditions or "None reported",
        current_medications=request.current_medications or "None reported",
        allergies=request.allergies or "No known allergies",
        pin_hash=pin_hashed,
        failed_pin_attempts=0,
        pin_locked_until=None,
    )
    db.add(patient)
    db.commit()
    db.refresh(patient)

    user_id = str(patient.patient_id)
    token_claims = {"sub": user_id, "role": "patient", "name": patient.full_name}
    access_token = create_access_token(token_claims)
    refresh_token = create_refresh_token(token_claims)

    return TokenResponse(
        user_id=user_id,
        role="patient",
        full_name=patient.full_name,
        jwt=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        profile=patient.to_dict()
    )


@router.post(
    "/auth/reset-pin",
    response_model=TokenResponse,
    summary="Reset forgotten 4-digit PIN using signed Email OTP reset_token"
)
async def reset_patient_pin(
    request: ResetPinRequest,
    db: Session = Depends(get_db)
):
    """
    Completes Forgot PIN recovery:
    1. Validates the short-lived `pin_reset` token issued after real Email OTP verification.
    2. Updates `pin_hash`, clears brute-force lockout counters, preserves all reports/profile.
    3. Issues fresh session JWT tokens so the patient enters Dashboard immediately.
    """
    if not _is_valid_4_digit_pin(request.new_pin):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New PIN must be 4 to 6 numeric digits."
        )

    try:
        claims = verify_action_token(request.reset_token, "pin_reset")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    patient_id_str = claims.get("sub")
    try:
        patient = db.query(Patient).filter(Patient.patient_id == UUID(patient_id_str)).first()
    except Exception:
        patient = None

    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient account not found."
        )

    # Bind real email if patient had a legacy @healthsync.pk placeholder
    token_email = (claims.get("email") or (str(request.email) if request.email else "")).strip().lower()
    if token_email and patient.email_address.endswith("@healthsync.pk"):
        clash = db.query(Patient).filter(
            Patient.email_address == token_email,
            Patient.patient_id != patient.patient_id,
        ).first()
        if not clash:
            patient.email_address = token_email

    patient.pin_hash = hash_pin(request.new_pin)
    patient.failed_pin_attempts = 0
    patient.pin_locked_until = None
    db.commit()
    db.refresh(patient)

    user_id = str(patient.patient_id)
    token_claims = {"sub": user_id, "role": "patient", "name": patient.full_name}
    access_token = create_access_token(token_claims)
    refresh_token = create_refresh_token(token_claims)

    return TokenResponse(
        user_id=user_id,
        role="patient",
        full_name=patient.full_name,
        jwt=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        profile=patient.to_dict()
    )


@router.post(
    "/auth/change-pin",
    summary="Authenticated in-app PIN change requiring current 4-digit PIN verification"
)
async def change_patient_pin(
    request: ChangePinRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Allows a signed-in patient to update their PIN only after verifying their current PIN."""
    if current_user.get("role") != "patient":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only patients can change mobile PIN.")
    if not _is_valid_4_digit_pin(request.new_pin):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New PIN must be 4 to 6 numeric digits.")

    patient = current_user["entity"]
    if patient.pin_hash and not verify_pin(request.current_pin, patient.pin_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current 4-digit PIN is incorrect."
        )

    patient.pin_hash = hash_pin(request.new_pin)
    patient.failed_pin_attempts = 0
    patient.pin_locked_until = None
    db.commit()
    db.refresh(patient)

    user_id = str(patient.patient_id)
    token_claims = {"sub": user_id, "role": "patient", "name": patient.full_name}
    return {
        "status": "pin_updated",
        "user_id": user_id,
        "full_name": patient.full_name,
        "jwt": create_access_token(token_claims),
        "refresh_token": create_refresh_token(token_claims),
        "profile": patient.to_dict()
    }


@router.post(
    "/auth/set-pin",
    summary="Set or update 4-digit security PIN (requires authenticated JWT)"
)
async def set_patient_pin(
    request: SetPinRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Protected endpoint to update the authenticated patient's 4-digit PIN."""
    if current_user.get("role") != "patient":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patient authentication required.")
    if not _is_valid_4_digit_pin(request.pin):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="PIN must be 4 to 6 numeric digits.")

    patient = current_user["entity"]
    if patient.pin_hash and request.current_pin is not None:
        if not verify_pin(request.current_pin, patient.pin_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Current PIN is incorrect.")

    patient.pin_hash = hash_pin(request.pin)
    patient.failed_pin_attempts = 0
    patient.pin_locked_until = None
    db.commit()
    db.refresh(patient)

    user_id = str(patient.patient_id)
    token_claims = {"sub": user_id, "role": "patient", "name": patient.full_name}
    return {
        "status": "pin_set",
        "user_id": user_id,
        "full_name": patient.full_name,
        "jwt": create_access_token(token_claims),
        "refresh_token": create_refresh_token(token_claims),
        "profile": patient.to_dict()
    }


@router.post(
    "/auth/pin-login",
    response_model=TokenResponse,
    summary="Sign in returning patient via Phone/Email + 4-digit PIN (with brute-force lockout)"
)
async def login_with_pin(
    request: PinLoginRequest,
    db: Session = Depends(get_db)
):
    """
    Authenticates a returning patient using Phone Number (or Email) + 4-digit PIN.
    Enforces brute-force lockout: 5 consecutive wrong attempts lock PIN login for 15 minutes
    (user can still reset immediately via Forgot PIN Email OTP).
    """
    patient = None
    if request.user_id:
        try:
            patient = db.query(Patient).filter(Patient.patient_id == UUID(request.user_id)).first()
        except Exception:
            pass
    if not patient and request.identifier:
        patient = _find_patient_by_identifier(db, request.identifier)
    if not patient and request.phone_number:
        patient = _find_patient_by_phone(db, request.phone_number)
    if not patient and request.email:
        patient = db.query(Patient).filter(Patient.email_address == request.email.strip().lower()).first()

    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found for this phone number or email. Please Sign Up first."
        )

    now_utc = datetime.now(timezone.utc)
    if patient.pin_locked_until:
        locked_until = patient.pin_locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if now_utc < locked_until:
            mins_left = max(1, int((locked_until - now_utc).total_seconds() // 60) + 1)
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Account temporarily locked due to too many failed PIN attempts. Try again in {mins_left} min or tap 'Forgot PIN?' to reset via Email OTP."
            )
        # Lock expired -> reset counter
        patient.failed_pin_attempts = 0
        patient.pin_locked_until = None

    if not patient.pin_hash or not verify_pin(request.pin, patient.pin_hash):
        patient.failed_pin_attempts = (patient.failed_pin_attempts or 0) + 1
        if patient.failed_pin_attempts >= MAX_PIN_ATTEMPTS:
            patient.pin_locked_until = now_utc + timedelta(minutes=PIN_LOCKOUT_MINUTES)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Too many failed PIN attempts. Account locked for {PIN_LOCKOUT_MINUTES} minutes. Tap 'Forgot PIN?' to reset via Email OTP."
            )
        remaining = MAX_PIN_ATTEMPTS - patient.failed_pin_attempts
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Incorrect 4-digit PIN. {remaining} attempt{'s' if remaining != 1 else ''} remaining."
        )

    # Successful login -> reset failure counters
    if patient.failed_pin_attempts or patient.pin_locked_until:
        patient.failed_pin_attempts = 0
        patient.pin_locked_until = None
        db.commit()

    user_id = str(patient.patient_id)
    token_claims = {"sub": user_id, "role": "patient", "name": patient.full_name}
    access_token = create_access_token(token_claims)
    refresh_token = create_refresh_token(token_claims)

    return TokenResponse(
        user_id=user_id,
        role="patient",
        full_name=patient.full_name,
        jwt=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        profile=patient.to_dict()
    )


@router.put(
    "/auth/profile/{patient_id}",
    summary="Update patient profile and medical history"
)
async def update_patient_profile(
    patient_id: UUID,
    request: UpdateProfileRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Updates patient demographic and medical history attributes (owner only)."""
    if current_user.get("user_id") != str(patient_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You can only update your own profile."
        )
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found."
        )

    if request.full_name is not None and request.full_name.strip():
        patient.full_name = request.full_name.strip()
    if request.date_of_birth is not None:
        patient.date_of_birth = request.date_of_birth
    if request.gender is not None:
        patient.gender = request.gender
    if request.blood_group is not None:
        patient.blood_group = request.blood_group
    if request.chronic_conditions is not None:
        patient.chronic_conditions = request.chronic_conditions
    if request.current_medications is not None:
        patient.current_medications = request.current_medications
    if request.allergies is not None:
        patient.allergies = request.allergies
    if request.contact_number is not None:
        patient.contact_number = normalize_pakistani_phone(request.contact_number)

    db.commit()
    db.refresh(patient)
    return {"status": "updated", "profile": patient.to_dict()}
