"""
HealthSync Super Admin Router — Physician Credential Verification Console
Provides:
  - Passwordless Email-OTP login locked exclusively to settings.SUPER_ADMIN_EMAIL (msufyanilyas66@gmail.com)
  - Physician registration queue & KPI metrics (pending / approved / rejected / all)
  - Approve & Reject actions with automatic transactional email notifications to physicians via Brevo
"""

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.auth.rbac import get_current_super_admin
from app.auth.security import create_access_token
from app.config import settings
from app.services.email_service import (
    EmailDeliveryError,
    EmailServiceNotConfiguredError,
    mask_email,
    send_doctor_verification_decision_email,
    send_super_admin_otp_email,
)
from database.connection import get_db
from database.models import Doctor, OtpVerification

logger = logging.getLogger("healthsync.admin")

router = APIRouter(prefix="/api/admin", tags=["Super Admin Physician Verification"])

ADMIN_OTP_COOLDOWN_SECONDS = 30
ADMIN_OTP_EXPIRY_MINUTES = 5
ADMIN_MAX_OTP_ATTEMPTS = 5


class AdminSendOtpRequest(BaseModel):
    email: Optional[str] = Field(
        None,
        description="Optional email confirmation; if provided must match the authorized Super Admin email",
    )


class AdminVerifyOtpRequest(BaseModel):
    otp_code: str = Field(..., min_length=4, max_length=8, description="6-digit OTP sent to Super Admin email")


class RejectDoctorRequest(BaseModel):
    reason: Optional[str] = Field(
        default="",
        max_length=500,
        description="Optional reason for rejecting the physician registration",
    )


def _get_authorized_admin_email() -> str:
    email = (settings.SUPER_ADMIN_EMAIL or "").strip().lower()
    if not email:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Super Admin email is not configured on the server.",
        )
    return email


def _otp_storage_key(admin_email: str) -> str:
    # Fits cleanly inside OtpVerification.phone_number (VARCHAR 25)
    return "superadmin:otp"


@router.get(
    "/auth/config",
    summary="Returns safe masked Super Admin identity for the hidden login console",
)
async def get_admin_auth_config():
    admin_email = _get_authorized_admin_email()
    return {
        "masked_email": mask_email(admin_email),
        "auth_method": "email_otp",
    }


@router.post(
    "/auth/send-otp",
    summary="Dispatch a real 6-digit Super Admin security OTP exclusively to the authorized email",
)
async def send_admin_otp(
    request: Optional[AdminSendOtpRequest] = None,
    db: Session = Depends(get_db),
):
    admin_email = _get_authorized_admin_email()

    if request and request.email and request.email.strip():
        if request.email.strip().lower() != admin_email:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Only the authorized HealthSync Super Admin email can authenticate here.",
            )

    now_utc = datetime.now(timezone.utc)
    storage_key = _otp_storage_key(admin_email)
    existing = db.query(OtpVerification).filter(OtpVerification.phone_number == storage_key).first()

    if existing and existing.last_sent_at:
        last_sent = existing.last_sent_at
        if last_sent.tzinfo is None:
            last_sent = last_sent.replace(tzinfo=timezone.utc)
        elapsed = (now_utc - last_sent).total_seconds()
        if elapsed < ADMIN_OTP_COOLDOWN_SECONDS:
            wait_sec = int(ADMIN_OTP_COOLDOWN_SECONDS - elapsed) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {wait_sec} seconds before requesting another Super Admin code.",
            )

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    expires_at = now_utc + timedelta(minutes=ADMIN_OTP_EXPIRY_MINUTES)

    try:
        delivery_channel = send_super_admin_otp_email(to_email=admin_email, otp_code=otp_code)
    except EmailServiceNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unable to deliver Super Admin OTP email right now. ({exc})",
        ) from exc

    if existing:
        existing.otp_code = otp_code
        existing.email = admin_email
        existing.purpose = "super_admin"
        existing.attempts = 0
        existing.expires_at = expires_at
        existing.last_sent_at = now_utc
        existing.verified = "false"
    else:
        db.add(
            OtpVerification(
                phone_number=storage_key,
                email=admin_email,
                purpose="super_admin",
                otp_code=otp_code,
                attempts=0,
                expires_at=expires_at,
                last_sent_at=now_utc,
                verified="false",
            )
        )
    db.commit()

    is_prod = settings.ENVIRONMENT.lower() == "production"
    masked = mask_email(admin_email)
    return {
        "status": "sent",
        "masked_email": masked,
        "delivery_channel": delivery_channel,
        "expires_in": ADMIN_OTP_EXPIRY_MINUTES * 60,
        "otp_code": None if is_prod else (otp_code if delivery_channel == "dev_log" else None),
        "message": f"A 6-digit Super Admin verification code has been sent to {masked}.",
    }


@router.post(
    "/auth/verify-otp",
    summary="Verify 6-digit Super Admin OTP and issue a 60-minute super_admin JWT",
)
async def verify_admin_otp(
    request: AdminVerifyOtpRequest,
    db: Session = Depends(get_db),
):
    admin_email = _get_authorized_admin_email()
    storage_key = _otp_storage_key(admin_email)
    entered_code = request.otp_code.strip()

    record = db.query(OtpVerification).filter(OtpVerification.phone_number == storage_key).first()
    if not record or record.verified == "true" or record.purpose != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active Super Admin OTP found. Please request a fresh security code.",
        )

    now_utc = datetime.now(timezone.utc)
    exp = record.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)

    if now_utc > exp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Security code has expired. Please request a new code.",
        )

    if (record.attempts or 0) >= ADMIN_MAX_OTP_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many incorrect attempts. Please request a new Super Admin code.",
        )

    if not secrets.compare_digest(record.otp_code, entered_code):
        record.attempts = (record.attempts or 0) + 1
        db.commit()
        remaining = max(0, ADMIN_MAX_OTP_ATTEMPTS - record.attempts)
        if remaining == 0:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many incorrect attempts. Please request a new Super Admin code.",
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid verification code. {remaining} attempt{'s' if remaining != 1 else ''} remaining.",
        )

    record.verified = "true"
    record.otp_code = "USED"
    db.commit()

    access_token = create_access_token(
        {
            "sub": "super_admin",
            "role": "super_admin",
            "email": admin_email,
            "name": "HealthSync Super Admin",
        }
    )

    return {
        "status": "authenticated",
        "role": "super_admin",
        "email": admin_email,
        "masked_email": mask_email(admin_email),
        "jwt": access_token,
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@router.get(
    "/doctors",
    summary="List physician registrations with pending/approved/rejected counts",
)
async def list_doctors_for_verification(
    status_filter: str = Query("all", alias="status", description="pending | approved | rejected | all"),
    admin_user: dict = Depends(get_current_super_admin),
    db: Session = Depends(get_db),
):
    all_doctors = db.query(Doctor).order_by(desc(Doctor.created_at)).all()

    counts = {"pending": 0, "approved": 0, "rejected": 0, "total": len(all_doctors)}
    filtered = []
    norm_filter = (status_filter or "all").strip().lower()

    for doc in all_doctors:
        st = (doc.verification_status or "approved").lower()
        if st in counts:
            counts[st] += 1
        if norm_filter == "all" or st == norm_filter:
            filtered.append(doc.to_dict())

    return {
        "admin_email": admin_user["email"],
        "counts": counts,
        "doctors": filtered,
    }


@router.post(
    "/doctors/{doctor_id}/approve",
    summary="Approve a physician registration and email approval confirmation",
)
async def approve_doctor_registration(
    doctor_id: UUID,
    admin_user: dict = Depends(get_current_super_admin),
    db: Session = Depends(get_db),
):
    doctor = db.query(Doctor).filter(Doctor.doctor_id == doctor_id).first()
    if not doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Physician not found.")

    doctor.verification_status = "approved"
    doctor.verified_at = datetime.now(timezone.utc)
    doctor.verified_by = admin_user["email"]
    doctor.rejection_reason = None
    db.commit()
    db.refresh(doctor)

    email_sent = False
    email_channel = "none"
    email_error = None
    if doctor.email_address:
        try:
            email_channel = send_doctor_verification_decision_email(
                to_email=doctor.email_address,
                full_name=doctor.full_name,
                pmdc_number=doctor.pmdc_number,
                approved=True,
            )
            email_sent = True
        except Exception as exc:
            logger.warning("Failed to send approval email to %s: %s", doctor.email_address, exc)
            email_error = str(exc)

    return {
        "status": "approved",
        "doctor": doctor.to_dict(),
        "email_sent": email_sent,
        "email_channel": email_channel,
        "email_error": email_error,
        "message": f"{doctor.full_name} has been verified and approved.",
    }


@router.post(
    "/doctors/{doctor_id}/reject",
    summary="Reject a physician registration with an optional reason and notify by email",
)
async def reject_doctor_registration(
    doctor_id: UUID,
    payload: Optional[RejectDoctorRequest] = None,
    admin_user: dict = Depends(get_current_super_admin),
    db: Session = Depends(get_db),
):
    doctor = db.query(Doctor).filter(Doctor.doctor_id == doctor_id).first()
    if not doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Physician not found.")

    reason = (payload.reason or "").strip() if payload else ""
    doctor.verification_status = "rejected"
    doctor.verified_at = datetime.now(timezone.utc)
    doctor.verified_by = admin_user["email"]
    doctor.rejection_reason = reason or "PMDC credentials could not be verified."
    db.commit()
    db.refresh(doctor)

    email_sent = False
    email_channel = "none"
    email_error = None
    if doctor.email_address:
        try:
            email_channel = send_doctor_verification_decision_email(
                to_email=doctor.email_address,
                full_name=doctor.full_name,
                pmdc_number=doctor.pmdc_number,
                approved=False,
                rejection_reason=doctor.rejection_reason or "",
            )
            email_sent = True
        except Exception as exc:
            logger.warning("Failed to send rejection email to %s: %s", doctor.email_address, exc)
            email_error = str(exc)

    return {
        "status": "rejected",
        "doctor": doctor.to_dict(),
        "email_sent": email_sent,
        "email_channel": email_channel,
        "email_error": email_error,
        "message": f"{doctor.full_name} registration has been rejected.",
    }
