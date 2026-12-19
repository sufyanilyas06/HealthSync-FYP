"""
HealthSync Reverse QR Pairing & 24-Hour Patient Consent Router
Implements the WhatsApp Web-style doctor-patient linking flow:
1. Doctor Desktop Portal displays a rotating 5-minute QR code + 6-digit pairing code.
2. Patient Mobile App scans the Doctor's QR code (or enters the 6-digit code).
3. Patient previews the verified Doctor identity and confirms 24-hour access consent.
4. Access automatically expires after 24 hours OR immediately when revoked by the Patient.
"""

import random
import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional, List
from urllib.parse import urlparse, parse_qs
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import desc

from database.connection import get_db
from database.models import Doctor, Patient, DoctorPairingCode, DoctorPatientLink
from app.auth.rbac import require_role

router = APIRouter(prefix="/api/linking", tags=["Doctor-Patient QR Consent Linking"])

PAIRING_CODE_TTL_MINUTES = 5
CONSENT_LINK_TTL_HOURS = 24


class PairingLookupRequest(BaseModel):
    qr_payload: Optional[str] = Field(None, description="Raw QR URI scanned by mobile camera")
    qr_token: Optional[str] = Field(None, description="Extracted QR token")
    pairing_code: Optional[str] = Field(None, description="6-digit fallback code typed by patient")


class PairingConfirmRequest(PairingLookupRequest):
    duration_hours: int = Field(default=CONSENT_LINK_TTL_HOURS, ge=1, le=24)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _extract_token_or_code(req: PairingLookupRequest):
    token = (req.qr_token or "").strip() or None
    code = (req.pairing_code or "").replace("-", "").replace(" ", "").strip() or None

    raw = (req.qr_payload or "").strip()
    if raw:
        if raw.startswith("healthsync://") or "token=" in raw or "code=" in raw:
            parsed = urlparse(raw)
            qs = parse_qs(parsed.query)
            if not token and "token" in qs and qs["token"]:
                token = qs["token"][0].strip()
            if not code and "code" in qs and qs["code"]:
                code = qs["code"][0].strip()
        elif raw.isdigit() and len(raw) == 6:
            code = raw
        elif not token:
            token = raw

    return token, code


def _resolve_valid_pairing(db: Session, req: PairingLookupRequest) -> DoctorPairingCode:
    token, code = _extract_token_or_code(req)
    if not token and not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please scan a valid HealthSync Doctor QR code or enter the 6-digit pairing code."
        )

    pairing = None
    if token:
        pairing = db.query(DoctorPairingCode).filter(DoctorPairingCode.qr_token == token).first()
    if not pairing and code:
        pairing = db.query(DoctorPairingCode).filter(DoctorPairingCode.pairing_code == code).first()

    if not pairing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid QR code or pairing code. Ask your doctor to refresh their QR code."
        )

    now = _utc_now()
    if _as_utc(pairing.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This Doctor QR code has expired (5-minute limit). Please ask your doctor to refresh it."
        )

    return pairing


def expire_stale_links(db: Session, doctor_id: Optional[UUID] = None, patient_id: Optional[UUID] = None):
    """Marks any active links whose 24-hour window has elapsed as 'expired'."""
    now = _utc_now()
    q = db.query(DoctorPatientLink).filter(DoctorPatientLink.status == "active")
    if doctor_id:
        q = q.filter(DoctorPatientLink.doctor_id == doctor_id)
    if patient_id:
        q = q.filter(DoctorPatientLink.patient_id == patient_id)

    changed = False
    for link in q.all():
        if _as_utc(link.expires_at) <= now:
            link.status = "expired"
            changed = True
    if changed:
        db.commit()


def get_active_doctor_patient_link(
    db: Session,
    doctor_id: UUID,
    patient_id: UUID
) -> Optional[DoctorPatientLink]:
    """Returns the active, non-expired DoctorPatientLink if consent is currently valid."""
    expire_stale_links(db, doctor_id=doctor_id, patient_id=patient_id)
    now = _utc_now()
    link = (
        db.query(DoctorPatientLink)
        .filter(
            DoctorPatientLink.doctor_id == doctor_id,
            DoctorPatientLink.patient_id == patient_id,
            DoctorPatientLink.status == "active"
        )
        .order_by(desc(DoctorPatientLink.granted_at))
        .first()
    )
    if link and _as_utc(link.expires_at) > now:
        return link
    return None


@router.post(
    "/doctor/qr",
    summary="Generate a 5-minute rotating QR code and 6-digit pairing code for the authenticated Doctor"
)
def generate_doctor_pairing_qr(
    current_user: dict = Depends(require_role("doctor")),
    db: Session = Depends(get_db)
):
    """
    Called by the Doctor Desktop Web Portal to display a fresh QR code on screen.
    Auto-rotates every 5 minutes to prevent screenshot replay attacks.
    """
    doctor: Doctor = current_user["entity"]
    now = _utc_now()
    expires_at = now + timedelta(minutes=PAIRING_CODE_TTL_MINUTES)

    # Clean up expired pairing codes for this doctor
    old_codes = db.query(DoctorPairingCode).filter(
        DoctorPairingCode.doctor_id == doctor.doctor_id
    ).all()
    for oc in old_codes:
        if _as_utc(oc.expires_at) <= now:
            db.delete(oc)

    # Generate unique qr_token and 6-digit pairing_code
    qr_token = secrets.token_urlsafe(24)
    pairing_code = f"{random.randint(100000, 999999)}"
    while db.query(DoctorPairingCode).filter(DoctorPairingCode.pairing_code == pairing_code).first():
        pairing_code = f"{random.randint(100000, 999999)}"

    entry = DoctorPairingCode(
        doctor_id=doctor.doctor_id,
        qr_token=qr_token,
        pairing_code=pairing_code,
        expires_at=expires_at
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    qr_payload = f"healthsync://link-doctor?token={qr_token}&code={pairing_code}"

    return {
        "pairing_id": str(entry.pairing_id),
        "qr_payload": qr_payload,
        "qr_token": qr_token,
        "pairing_code": pairing_code,
        "doctor_id": str(doctor.doctor_id),
        "doctor_name": doctor.full_name,
        "pmdc_number": doctor.pmdc_number,
        "specialization": doctor.specialization,
        "clinic_name": doctor.clinic_name or "HealthSync Affiliated Clinic",
        "expires_at": expires_at.isoformat(),
        "expires_in_seconds": PAIRING_CODE_TTL_MINUTES * 60,
    }


@router.post(
    "/preview",
    summary="Preview verified Doctor details after scanning QR code (before confirming consent)"
)
def preview_doctor_from_qr(
    request: PairingLookupRequest,
    current_user: dict = Depends(require_role("patient")),
    db: Session = Depends(get_db)
):
    """Allows the Patient Mobile App to display who the doctor is before granting 24-hour access."""
    pairing = _resolve_valid_pairing(db, request)
    doctor = db.query(Doctor).filter(Doctor.doctor_id == pairing.doctor_id).first()
    if not doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor account no longer exists.")

    return {
        "doctor_id": str(doctor.doctor_id),
        "doctor_name": doctor.full_name,
        "pmdc_number": doctor.pmdc_number,
        "specialization": doctor.specialization,
        "clinic_name": doctor.clinic_name or "HealthSync Affiliated Clinic",
        "qr_token": pairing.qr_token,
        "pairing_code": pairing.pairing_code,
        "access_duration_hours": CONSENT_LINK_TTL_HOURS,
    }


@router.post(
    "/patient/confirm",
    status_code=status.HTTP_201_CREATED,
    summary="Patient confirms consent to sync records with the scanned Doctor for 24 hours"
)
def confirm_patient_doctor_link(
    request: PairingConfirmRequest,
    current_user: dict = Depends(require_role("patient")),
    db: Session = Depends(get_db)
):
    """
    Grants the scanned Doctor read/consultation access to the authenticated Patient's records
    for 24 hours (auto-expiring, and manually revocable anytime by the Patient).
    """
    patient: Patient = current_user["entity"]
    pairing = _resolve_valid_pairing(db, request)
    doctor = db.query(Doctor).filter(Doctor.doctor_id == pairing.doctor_id).first()
    if not doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor account not found.")

    now = _utc_now()
    expires_at = now + timedelta(hours=request.duration_hours)

    # Check if an active link already exists -> refresh its 24h window
    existing = get_active_doctor_patient_link(db, doctor.doctor_id, patient.patient_id)
    if existing:
        existing.granted_at = now
        existing.expires_at = expires_at
        existing.revoked_at = None
        existing.status = "active"
        db.commit()
        db.refresh(existing)
        link = existing
    else:
        link = DoctorPatientLink(
            doctor_id=doctor.doctor_id,
            patient_id=patient.patient_id,
            granted_at=now,
            expires_at=expires_at,
            status="active"
        )
        db.add(link)
        db.commit()
        db.refresh(link)

    remaining = max(0, int((_as_utc(link.expires_at) - _utc_now()).total_seconds()))

    return {
        "status": "linked",
        "link_id": str(link.link_id),
        "doctor_id": str(doctor.doctor_id),
        "doctor_name": doctor.full_name,
        "pmdc_number": doctor.pmdc_number,
        "specialization": doctor.specialization,
        "clinic_name": doctor.clinic_name or "HealthSync Affiliated Clinic",
        "granted_at": _as_utc(link.granted_at).isoformat(),
        "expires_at": _as_utc(link.expires_at).isoformat(),
        "remaining_seconds": remaining,
        "message": f"Your health records are now synced with {doctor.full_name} for {request.duration_hours} hours."
    }


@router.get(
    "/patient/active",
    summary="List all active linked doctors for the authenticated Patient (WhatsApp Linked Devices view)"
)
def list_patient_active_doctor_links(
    current_user: dict = Depends(require_role("patient")),
    db: Session = Depends(get_db)
):
    """Returns all currently active doctor access sessions with remaining countdown time."""
    patient: Patient = current_user["entity"]
    expire_stale_links(db, patient_id=patient.patient_id)
    now = _utc_now()

    links = (
        db.query(DoctorPatientLink)
        .filter(
            DoctorPatientLink.patient_id == patient.patient_id,
            DoctorPatientLink.status == "active"
        )
        .order_by(desc(DoctorPatientLink.granted_at))
        .all()
    )

    active_list = []
    for lk in links:
        exp = _as_utc(lk.expires_at)
        if exp <= now:
            continue
        doc = lk.doctor
        active_list.append({
            "link_id": str(lk.link_id),
            "doctor_id": str(lk.doctor_id),
            "doctor_name": doc.full_name if doc else "Consulting Physician",
            "pmdc_number": doc.pmdc_number if doc else "",
            "specialization": doc.specialization if doc else "General Medicine",
            "clinic_name": (doc.clinic_name or "HealthSync Clinic") if doc else "HealthSync Clinic",
            "granted_at": _as_utc(lk.granted_at).isoformat(),
            "expires_at": exp.isoformat(),
            "remaining_seconds": max(0, int((exp - now).total_seconds())),
        })

    return {
        "patient_id": str(patient.patient_id),
        "active_count": len(active_list),
        "links": active_list
    }


@router.delete(
    "/patient/{link_id}",
    summary="Immediately revoke a Doctor's access session (WhatsApp-style Logout Device)"
)
def revoke_doctor_access_link(
    link_id: UUID,
    current_user: dict = Depends(require_role("patient")),
    db: Session = Depends(get_db)
):
    """Immediately terminates the specified doctor's access to this patient's records."""
    patient: Patient = current_user["entity"]
    link = (
        db.query(DoctorPatientLink)
        .filter(
            DoctorPatientLink.link_id == link_id,
            DoctorPatientLink.patient_id == patient.patient_id
        )
        .first()
    )
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Linked doctor session not found."
        )

    link.status = "revoked"
    link.revoked_at = _utc_now()
    db.commit()

    doc_name = link.doctor.full_name if link.doctor else "Doctor"
    return {
        "status": "revoked",
        "link_id": str(link.link_id),
        "message": f"Access for {doc_name} has been revoked immediately."
    }
