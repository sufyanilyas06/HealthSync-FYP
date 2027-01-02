"""
HealthSync Role-Based Access Control (RBAC) & Dependencies
Provides FastAPI security dependencies to enforce JWT session validation and role authorization.
Separates 'patient' and 'doctor' scopes as defined in SDS Section 3.1.1 and Section 10.2.
"""

from typing import Dict, Any, List, Optional
from uuid import UUID
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose import JWTError

from app.auth.security import decode_token
from app.config import settings
from database.connection import get_db
from database.models import Patient, Doctor

# HTTP Bearer scheme
security_scheme = HTTPBearer(auto_error=False)


async def get_current_user_payload(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme)
) -> Dict[str, Any]:
    """
    Extracts and validates JWT Bearer token from request Authorization header.
    Returns the decoded token payload dictionary.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization token required. Please sign in.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = credentials.credentials
    try:
        payload = decode_token(token)
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired session token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user_id = payload.get("sub")
    role = payload.get("role")
    token_type = payload.get("type")

    if not user_id or not role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token claims: missing sub or role",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Scoped QR tokens have their own specific handling
    if token_type not in ("access", "scoped_qr"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type for API access. Refresh tokens cannot access endpoints directly.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return payload


async def get_current_user(
    payload: Dict[str, Any] = Depends(get_current_user_payload),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Resolves the authenticated user instance from the database (Patient or Doctor).
    Returns a unified dict containing user details, role, and the ORM entity.
    """
    user_id_str = payload.get("sub")
    role = payload.get("role")

    try:
        user_uuid = UUID(user_id_str)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user ID format in token"
        )

    if role == "patient":
        patient = db.query(Patient).filter(Patient.patient_id == user_uuid).first()
        if not patient:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient account not found or has been deactivated"
            )
        return {
            "user_id": str(patient.patient_id),
            "email": patient.email_address,
            "full_name": patient.full_name,
            "role": "patient",
            "entity": patient
        }

    elif role == "doctor":
        doctor = db.query(Doctor).filter(Doctor.doctor_id == user_uuid).first()
        if not doctor:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Physician account not found or has been deactivated"
            )
        if (doctor.verification_status or "approved") != "approved":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Physician account is not currently approved for clinical portal access."
            )
        return {
            "user_id": str(doctor.doctor_id),
            "email": doctor.email_address or doctor.full_name,
            "full_name": doctor.full_name,
            "pmdc_number": doctor.pmdc_number,
            "specialization": doctor.specialization,
            "role": "doctor",
            "entity": doctor
        }

    elif role == "scoped_doctor_view":
        # Scoped guest access token for a specific patient
        patient_id = payload.get("patient_id")
        return {
            "user_id": str(user_id_str),
            "patient_id": patient_id,
            "role": "scoped_doctor_view",
            "entity": None
        }

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"Unrecognized role scope: {role}"
    )


def require_role(allowed_roles: List[str] | str):
    """
    Factory dependency enforcing role-based access control (RBAC).
    Usage:
        @router.get("/patient/data", dependencies=[Depends(require_role("patient"))])
        @router.post("/doctor/recs", dependencies=[Depends(require_role(["doctor", "admin"]))])
    """
    if isinstance(allowed_roles, str):
        allowed_roles = [allowed_roles]

    async def role_checker(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        user_role = current_user.get("role")
        if user_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Requires one of roles: {', '.join(allowed_roles)}. Your role is '{user_role}'."
            )
        return current_user

    return role_checker


async def get_current_super_admin(
    payload: Dict[str, Any] = Depends(get_current_user_payload),
) -> Dict[str, Any]:
    """
    Strictly enforces Super Admin JWT authentication locked to settings.SUPER_ADMIN_EMAIL.
    """
    role = payload.get("role")
    email = (payload.get("email") or "").strip().lower()
    expected_email = (settings.SUPER_ADMIN_EMAIL or "").strip().lower()

    if role != "super_admin" or not expected_email or email != expected_email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Super Admin authorization required.",
        )

    return {
        "user_id": payload.get("sub") or "super_admin",
        "role": "super_admin",
        "email": email,
        "full_name": "HealthSync Super Admin",
    }
