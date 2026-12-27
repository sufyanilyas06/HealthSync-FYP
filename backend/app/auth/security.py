"""
HealthSync Security & Authentication Utilities
Handles JWT token minting/verification, password hashing, and Firebase Auth verification.
Enforces 60-minute token expiry, 7-day refresh token rotation, and 24-hour scoped QR tokens.
"""

import os
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from jose import jwt, JWTError
from passlib.context import CryptContext

from app.config import settings

# Password Hashing Context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Firebase Admin Global State
_firebase_initialized = False


def hash_password_pbkdf2(password: str) -> str:
    """Hashes a user password using PBKDF2-HMAC-SHA256 with a unique 16-byte random salt."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password_pbkdf2(plain_password: str, stored_hash: Optional[str]) -> bool:
    """Verifies a plaintext password against a stored PBKDF2 or bcrypt hash."""
    if not plain_password or not stored_hash:
        return False
    if stored_hash.startswith("pbkdf2_sha256$"):
        try:
            _, salt, expected_hex = stored_hash.split("$", 2)
            dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 120000)
            return secrets.compare_digest(dk.hex(), expected_hex)
        except Exception:
            return False
    try:
        return pwd_context.verify(plain_password, stored_hash)
    except Exception:
        return False


def hash_pin(pin: str) -> str:
    """Hashes a 4-6 digit security PIN using PBKDF2-HMAC-SHA256."""
    salt = settings.JWT_SECRET_KEY.encode("utf-8")
    dk = hashlib.pbkdf2_hmac("sha256", pin.strip().encode("utf-8"), salt, 100000)
    return dk.hex()


def verify_pin(plain_pin: str, hashed_pin: Optional[str]) -> bool:
    """Verifies a plain PIN against the stored PBKDF2-HMAC-SHA256 hash."""
    if not hashed_pin or not plain_pin:
        return False
    return secrets.compare_digest(hash_pin(plain_pin), hashed_pin)


def get_password_hash(password: str) -> str:
    """Hashes a plaintext password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain password against the stored bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    Generates a signed JWT access token for active sessions.
    Default lifespan: 60 minutes (SDS Section 3.1.1 & US-03).
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "access"
    })
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def create_refresh_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    Generates a long-lived signed JWT refresh token for session renewals.
    Default lifespan: 7 days.
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "refresh"
    })
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def create_scoped_qr_token(patient_id: str, expires_hours: Optional[int] = None) -> str:
    """
    Generates a time-limited scoped access token for doctor linking via QR scan.
    Default lifespan: 24 hours.
    Scope: read-only access to specific patient's timeline, records, and summaries.
    """
    hours = expires_hours if expires_hours is not None else settings.QR_TOKEN_EXPIRE_HOURS
    expire = datetime.now(timezone.utc) + timedelta(hours=hours)
    
    to_encode = {
        "sub": str(patient_id),
        "patient_id": str(patient_id),
        "role": "scoped_doctor_view",
        "scope": "patient:read",
        "type": "scoped_qr",
        "exp": expire,
        "iat": datetime.now(timezone.utc)
    }
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def decode_token(token: str) -> Dict[str, Any]:
    """
    Decodes and validates a HealthSync JWT token.
    Raises JWTError on invalid signature, expiration, or format.
    """
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.ALGORITHM])


def create_action_token(
    data: Dict[str, Any],
    token_type: str,
    expires_minutes: int = 15,
) -> str:
    """
    Creates a short-lived signed single-purpose action token (e.g., 'signup_verified'
    or 'pin_reset') issued only after real server-side Email OTP verification.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": token_type,
    })
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.ALGORITHM)


def verify_action_token(token: str, expected_type: str) -> Dict[str, Any]:
    """
    Verifies a short-lived action token and ensures its type matches `expected_type`.
    Raises ValueError if invalid, expired, or wrong purpose.
    """
    try:
        payload = decode_token(token)
    except JWTError as exc:
        raise ValueError("Verification session expired or invalid. Please request a new OTP.") from exc
    if payload.get("type") != expected_type:
        raise ValueError("Invalid verification token purpose.")
    return payload


def init_firebase_admin():
    """Initializes Firebase Admin SDK if credentials exist."""
    global _firebase_initialized
    if _firebase_initialized:
        return True

    creds_path = settings.FIREBASE_CREDENTIALS_PATH
    if os.path.exists(creds_path):
        try:
            import firebase_admin
            from firebase_admin import credentials
            cred = credentials.Certificate(creds_path)
            firebase_admin.initialize_app(cred)
            _firebase_initialized = True
            return True
        except Exception as e:
            print(f"Warning: Firebase Admin initialization failed: {e}")
            return False
    return False


def verify_firebase_id_token(id_token: str) -> Dict[str, Any]:
    """
    Verifies a Firebase ID token.
    In production: Validates with Firebase Auth public keys via Firebase Admin SDK.
    In development/testing (without active service account json):
    Permits test tokens or structured mock tokens for local developer agility.
    """
    if init_firebase_admin():
        import firebase_admin.auth
        return firebase_admin.auth.verify_id_token(id_token)
    
    # Development Fallback / Testing Mode
    # If client passes a mock token like "mock_token_patient_123" or valid JWT format
    if id_token.startswith("mock_") or settings.DEBUG:
        # Extract or synthesize a mock identity
        uid = id_token if id_token.startswith("uid_") else f"firebase_{id_token[:20]}"
        return {
            "uid": uid,
            "email": f"{uid}@healthsync.dev",
            "firebase": {"sign_in_provider": "password"}
        }

    raise ValueError("Firebase credentials not configured and production verification requested.")
