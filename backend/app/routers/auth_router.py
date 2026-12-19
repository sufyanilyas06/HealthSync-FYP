"""
HealthSync Authentication Router
Implements REST endpoints for user registration, session login, token refresh, and scoped QR linking.
Complies with SDS Section 6 API Contracts and Section 10.2 Security requirements.
"""

import random
import re
from datetime import datetime, timezone, timedelta
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.auth.security import (
    create_access_token,
    create_refresh_token,
    create_scoped_qr_token,
    decode_token,
    verify_firebase_id_token,
    hash_pin,
    verify_pin,
    hash_password_pbkdf2,
    verify_password_pbkdf2
)
from app.auth.rbac import get_current_user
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
            clinic_name=request.clinic_name.strip() if request.clinic_name else None
        )
        db.add(new_doctor)
        db.commit()
        db.refresh(new_doctor)

        user_id = str(new_doctor.doctor_id)
        role = "doctor"
        name = new_doctor.full_name
        profile_dict = new_doctor.to_dict()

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

@router.post(
    "/auth/send-otp",
    response_model=SendOtpResponse,
    summary="Generate 6-digit SIM OTP code for mobile number verification"
)
async def send_mobile_otp(
    request: SendOtpRequest,
    db: Session = Depends(get_db)
):
    """
    Generates a fresh 6-digit OTP code with a 5-minute validity window.
    Returns the OTP payload so the Android device can transmit it directly via SIM SmsManager
    (or external SMS gateway when configured).
    """
    norm_phone = normalize_pakistani_phone(request.phone_number)
    if len(norm_phone) < 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid 10-digit Pakistani mobile number (e.g. 312 345 6789)."
        )

    otp_code = f"{random.randint(100000, 999999)}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)

    record = db.query(OtpVerification).filter(OtpVerification.phone_number == norm_phone).first()
    if record:
        record.otp_code = otp_code
        record.expires_at = expires_at
        record.verified = "false"
    else:
        record = OtpVerification(
            phone_number=norm_phone,
            otp_code=otp_code,
            expires_at=expires_at,
            verified="false"
        )
        db.add(record)
    db.commit()

    existing_patient = _find_patient_by_phone(db, norm_phone)
    sms_msg = f"HealthSync: Your verification OTP is {otp_code}. Valid for 5 minutes. Do not share this code."

    return SendOtpResponse(
        status="sent",
        phone_number=norm_phone,
        otp_code=otp_code,
        expires_in=300,
        is_existing_user=existing_patient is not None,
        has_pin=bool(existing_patient and existing_patient.pin_hash),
        full_name=existing_patient.full_name if existing_patient else None,
        sms_message=sms_msg
    )


@router.post(
    "/auth/verify-otp",
    response_model=VerifyOtpResponse,
    summary="Verify 6-digit SIM OTP code and resolve patient account state"
)
async def verify_mobile_otp(
    request: VerifyOtpRequest,
    db: Session = Depends(get_db)
):
    """
    Verifies the 6-digit OTP code sent to the user's SIM.
    - If existing patient: issues JWT + refresh token and returns profile + has_pin flag.
    - If new patient: returns is_new_user=True so the mobile app prompts for profile & 4-digit PIN setup.
    """
    norm_phone = normalize_pakistani_phone(request.phone_number)
    entered_code = request.otp_code.strip()

    record = db.query(OtpVerification).filter(OtpVerification.phone_number == norm_phone).first()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No OTP was requested for this phone number. Please request a new OTP."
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

    if record.otp_code != entered_code:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid OTP code. Please check the SMS on your SIM and try again."
        )

    record.verified = "true"
    db.commit()

    patient = _find_patient_by_phone(db, norm_phone)
    if patient:
        # Normalize stored contact_number if needed
        if patient.contact_number != norm_phone:
            patient.contact_number = norm_phone
            db.commit()
            db.refresh(patient)

        user_id = str(patient.patient_id)
        token_claims = {"sub": user_id, "role": "patient", "name": patient.full_name}
        access_token = create_access_token(token_claims)
        refresh_token = create_refresh_token(token_claims)

        return VerifyOtpResponse(
            status="verified",
            phone_number=norm_phone,
            is_new_user=False,
            has_pin=bool(patient.pin_hash),
            user_id=user_id,
            role="patient",
            full_name=patient.full_name,
            jwt=access_token,
            refresh_token=refresh_token,
            profile=patient.to_dict()
        )

    return VerifyOtpResponse(
        status="verified",
        phone_number=norm_phone,
        is_new_user=True,
        has_pin=False,
        user_id=None,
        role="patient",
        full_name=None,
        jwt=None,
        refresh_token=None,
        profile=None
    )


@router.post(
    "/auth/complete-profile",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Complete new patient registration after first-time OTP verification and set 4-digit PIN"
)
async def complete_patient_profile(
    request: CompleteProfileRequest,
    db: Session = Depends(get_db)
):
    """
    Creates (or updates) a patient profile associated with an OTP-verified phone number,
    stores their hashed 4-digit security PIN, and issues session JWT tokens.
    """
    norm_phone = normalize_pakistani_phone(request.phone_number)
    digits_only = norm_phone.replace("+", "")

    patient = _find_patient_by_phone(db, norm_phone)
    pin_hashed = hash_pin(request.pin)

    if patient:
        patient.full_name = request.full_name.strip()
        patient.date_of_birth = request.date_of_birth
        patient.gender = request.gender
        patient.contact_number = norm_phone
        patient.blood_group = request.blood_group or "O+"
        patient.chronic_conditions = request.chronic_conditions or "None reported"
        patient.current_medications = request.current_medications or "None reported"
        patient.allergies = request.allergies or "No known allergies"
        patient.pin_hash = pin_hashed
        db.commit()
        db.refresh(patient)
    else:
        email_addr = request.email or f"user_{digits_only}@healthsync.pk"
        # Ensure unique email & firebase_uid
        if db.query(Patient).filter(Patient.email_address == email_addr).first():
            email_addr = f"user_{digits_only}_{random.randint(100, 999)}@healthsync.pk"
        fb_uid = f"sim_{digits_only}_{random.randint(1000, 9999)}"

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
            pin_hash=pin_hashed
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
    "/auth/set-pin",
    summary="Set or update 4-digit security PIN for persistent mobile login"
)
async def set_patient_pin(
    request: SetPinRequest,
    db: Session = Depends(get_db)
):
    """Sets or updates the 4-digit PIN for an existing patient."""
    patient = None
    if request.user_id:
        try:
            patient = db.query(Patient).filter(Patient.patient_id == UUID(request.user_id)).first()
        except Exception:
            pass
    if not patient and request.phone_number:
        patient = _find_patient_by_phone(db, request.phone_number)

    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient account not found."
        )

    patient.pin_hash = hash_pin(request.pin)
    db.commit()
    db.refresh(patient)

    user_id = str(patient.patient_id)
    token_claims = {"sub": user_id, "role": "patient", "name": patient.full_name}
    access_token = create_access_token(token_claims)
    refresh_token = create_refresh_token(token_claims)

    return {
        "status": "pin_set",
        "user_id": user_id,
        "full_name": patient.full_name,
        "jwt": access_token,
        "refresh_token": refresh_token,
        "profile": patient.to_dict()
    }


@router.post(
    "/auth/pin-login",
    response_model=TokenResponse,
    summary="Authenticate returning user via 4-digit PIN without requiring SIM OTP"
)
async def login_with_pin(
    request: PinLoginRequest,
    db: Session = Depends(get_db)
):
    """
    Authenticates a returning user using their 4-digit PIN.
    Allows instant login on subsequent app launches until the user explicitly logs out.
    """
    patient = None
    if request.user_id:
        try:
            patient = db.query(Patient).filter(Patient.patient_id == UUID(request.user_id)).first()
        except Exception:
            pass
    if not patient and request.phone_number:
        patient = _find_patient_by_phone(db, request.phone_number)

    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found. Please log in with your phone number."
        )

    if not patient.pin_hash or not verify_pin(request.pin, patient.pin_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect 4-digit PIN. Please try again."
        )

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
