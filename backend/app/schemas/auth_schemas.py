"""
HealthSync Authentication & Authorization Pydantic Schemas
Defines request and response schemas for registration, login, token refresh, and QR linking.
"""

from typing import Optional, Literal
from datetime import date, datetime
from pydantic import BaseModel, Field, EmailStr, model_validator


class PatientProfileData(BaseModel):
    """Profile attributes specific to patients."""
    date_of_birth: date = Field(..., description="Birth date (YYYY-MM-DD) for age-adjusted reference ranges")
    gender: Literal["Male", "Female", "Other"] = Field(..., description="Gender for gender-stratified ranges")
    contact_number: Optional[str] = Field(None, max_length=20, description="Phone contact number")


class DoctorProfileData(BaseModel):
    """Profile attributes specific to registered physicians."""
    pmdc_number: str = Field(..., min_length=4, max_length=30, description="PMDC medical license / registration number")
    specialization: str = Field(..., min_length=2, max_length=60, description="Clinical specialty (e.g. Endocrinology)")
    clinic_name: Optional[str] = Field(None, max_length=120, description="Affiliated hospital or clinic name")


class UserRegisterRequest(BaseModel):
    """Unified user registration request payload (SDS Section 6)."""
    role: Literal["patient", "doctor"] = Field(..., description="User role to register ('patient' or 'doctor')")
    full_name: str = Field(..., min_length=2, max_length=100, description="Full legal name")
    email: EmailStr = Field(..., description="User email address")
    firebase_token: Optional[str] = Field(None, description="Client Firebase Auth ID Token (if using Firebase)")
    password: Optional[str] = Field(None, min_length=6, description="Optional direct password if local auth mode")
    contact_number: Optional[str] = Field(None, max_length=20)
    
    # Patient fields
    date_of_birth: Optional[date] = None
    gender: Optional[Literal["Male", "Female", "Other"]] = None
    
    # Doctor fields
    pmdc_number: Optional[str] = None
    specialization: Optional[str] = None
    clinic_name: Optional[str] = None

    @model_validator(mode="after")
    def validate_role_fields(self):
        if self.role == "patient":
            if not self.date_of_birth:
                raise ValueError("date_of_birth is mandatory for patient registration.")
            if not self.gender:
                raise ValueError("gender is mandatory for patient registration.")
        elif self.role == "doctor":
            if not self.pmdc_number:
                raise ValueError("pmdc_number is mandatory for physician registration.")
            if not self.specialization:
                raise ValueError("specialization is mandatory for physician registration.")
        return self


class UserLoginRequest(BaseModel):
    """Login request payload via Firebase ID Token or email/PMDC + password."""
    firebase_token: Optional[str] = Field(None, description="Firebase identity token")
    id_token: Optional[str] = Field(None, description="Legacy alias for firebase_token")
    email: Optional[str] = Field(None, description="Email address or PMDC number for credential login")
    identifier: Optional[str] = Field(None, description="Alias for email or PMDC license number")
    phone_number: Optional[str] = Field(None, description="Phone number for mobile login")
    password: Optional[str] = Field(None, description="Password for direct credential login")
    role: Optional[Literal["patient", "doctor"]] = Field("patient", description="Target role context")

    @model_validator(mode="after")
    def validate_login_source(self):
        if self.id_token and not self.firebase_token:
            self.firebase_token = self.id_token
        if self.identifier and not self.email:
            self.email = self.identifier
        if not self.firebase_token and not self.email and not self.phone_number:
            raise ValueError("Either 'firebase_token', 'email', or 'phone_number' must be supplied.")
        return self


class SendOtpRequest(BaseModel):
    """Request to generate and dispatch a 6-digit OTP to a Pakistani SIM number."""
    phone_number: str = Field(..., min_length=7, max_length=25, description="Mobile phone number")


class SendOtpResponse(BaseModel):
    """Response containing SIM OTP metadata and user registration state."""
    status: str = "sent"
    phone_number: str
    otp_code: str = Field(..., description="6-digit OTP code for SIM SMS dispatch")
    expires_in: int = 300
    is_existing_user: bool = False
    has_pin: bool = False
    full_name: Optional[str] = None
    sms_message: str


class VerifyOtpRequest(BaseModel):
    """Request to verify the 6-digit OTP sent to the user's SIM."""
    phone_number: str = Field(..., min_length=7, max_length=25)
    otp_code: str = Field(..., min_length=4, max_length=8)


class VerifyOtpResponse(BaseModel):
    """Response after OTP verification indicating whether profile/PIN setup is needed."""
    status: str = "verified"
    phone_number: str
    is_new_user: bool
    has_pin: bool
    user_id: Optional[str] = None
    role: str = "patient"
    full_name: Optional[str] = None
    jwt: Optional[str] = None
    refresh_token: Optional[str] = None
    profile: Optional[dict] = None


class CompleteProfileRequest(BaseModel):
    """Completes registration for a new phone-verified patient and sets their 4-digit PIN."""
    phone_number: str = Field(..., min_length=7, max_length=25)
    full_name: str = Field(..., min_length=2, max_length=100)
    date_of_birth: date = Field(..., description="YYYY-MM-DD")
    gender: Literal["Male", "Female", "Other"] = Field(default="Male")
    blood_group: Optional[str] = Field(default="O+")
    chronic_conditions: Optional[str] = Field(default="None reported")
    current_medications: Optional[str] = Field(default="None reported")
    allergies: Optional[str] = Field(default="No known allergies")
    pin: str = Field(..., min_length=4, max_length=6, description="4-digit security PIN")
    email: Optional[str] = None


class SetPinRequest(BaseModel):
    """Sets or updates a user's 4-digit security PIN."""
    user_id: Optional[str] = None
    phone_number: Optional[str] = None
    pin: str = Field(..., min_length=4, max_length=6, description="4-digit security PIN")


class PinLoginRequest(BaseModel):
    """Authenticates an existing session using the user's 4-digit PIN."""
    user_id: Optional[str] = None
    phone_number: Optional[str] = None
    pin: str = Field(..., min_length=4, max_length=6, description="4-digit security PIN")


class UpdateProfileRequest(BaseModel):
    """Updates patient demographic and medical history profile."""
    full_name: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[Literal["Male", "Female", "Other"]] = None
    blood_group: Optional[str] = None
    chronic_conditions: Optional[str] = None
    current_medications: Optional[str] = None
    allergies: Optional[str] = None
    contact_number: Optional[str] = None


class TokenResponse(BaseModel):
    """Authentication response payload containing signed session tokens."""
    user_id: str
    role: str
    full_name: str
    jwt: str = Field(..., description="HealthSync 60-minute signed access token")
    refresh_token: str = Field(..., description="HealthSync 7-day refresh token")
    token_type: str = "Bearer"
    expires_in: int = Field(3600, description="Access token expiration lifespan in seconds")
    profile: Optional[dict] = None


class RefreshTokenRequest(BaseModel):
    """Token refresh request."""
    refresh_token: str = Field(..., description="Valid signed HealthSync refresh token")


class QRTokenResponse(BaseModel):
    """Scoped QR payload response for secure doctor-patient linking."""
    patient_id: str
    qr_payload: str = Field(..., description="Deep-link or portal URL embedded into the QR code")
    scoped_access_token: str = Field(..., description="24-hour scoped JWT granting read-only access to doctor")
    expires_at: str = Field(..., description="ISO 8601 expiration timestamp")


class UserProfileResponse(BaseModel):
    """User profile response."""
    user_id: str
    role: str
    full_name: str
    email: str
    created_at: Optional[str] = None
    extra_details: dict = Field(default_factory=dict)
