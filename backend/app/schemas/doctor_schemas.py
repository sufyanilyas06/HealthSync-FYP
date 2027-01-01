"""
HealthSync Doctor Portal & Clinical Recommendations Schemas
Defines request and response validation models for:
- 1-Page Compact Clinical Dashboard & Summary (NFR-P-03 < 5s)
- Doctor Clinical Recommendation creation & history (SDS 5.2.6, US-15)
"""

import uuid
from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class PatientHeaderInfo(BaseModel):
    """Patient demographics and metadata for Doctor portal header."""
    patient_id: uuid.UUID
    full_name: str
    age: int
    gender: str
    email_address: str
    contact_number: Optional[str] = None
    blood_group: Optional[str] = "O+"
    chronic_conditions: Optional[str] = "None reported"
    current_medications: Optional[str] = "None reported"
    allergies: Optional[str] = "No known allergies"
    linked_since: Optional[datetime] = None
    access_expires_at: Optional[datetime] = None
    remaining_seconds: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class AbnormalFlagItem(BaseModel):
    """Summary representation of an out-of-range biomarker."""
    marker_name: str
    extracted_value: float
    unit: str
    risk_flag: str
    reference_range: Optional[str] = None
    recorded_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class RecentReportSummary(BaseModel):
    """Compact summary of a diagnostic report for doctor timeline."""
    report_id: uuid.UUID
    upload_date: Optional[str] = None
    lab_name: Optional[str] = "Diagnostic Laboratory"
    report_type: Optional[str] = "Lab Panel"
    verification_status: str
    biomarker_count: int
    abnormal_count: int

    model_config = ConfigDict(from_attributes=True)


class BiomarkerSparklineItem(BaseModel):
    """Longitudinal trend series for 1-page clinical summary sparklines."""
    marker_name: str
    latest_value: float
    unit: str
    display_value: str
    risk_flag: str
    min_ref: Optional[float] = None
    max_ref: Optional[float] = None
    points: List[float] = Field(default_factory=list)
    dates: List[str] = Field(default_factory=list)


class RecommendationCreateRequest(BaseModel):
    """
    Doctor Consultation & Advice submission payload (SDS 5.2.6, US-15).
    """
    patient_id: uuid.UUID = Field(..., description="Target patient UUID")
    doctor_id: Optional[uuid.UUID] = Field(None, description="Authoring physician UUID (auto-resolved from JWT if omitted)")
    clinical_notes: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Structured or free-text follow-up instructions (max 2000 chars)"
    )
    follow_up_date: Optional[date] = Field(None, description="Suggested follow-up clinic visit date")
    urgency_level: str = Field("Medium", description="Low, Medium, or High priority")
    rec_type: str = Field("Follow-up Test", description="Category of recommendation")
    notify_immediately: bool = Field(True, description="Trigger immediate heads-up notification on patient app")
    patient_fcm_token: Optional[str] = Field(None, description="Optional target device push notification token")


class RecommendationResponse(BaseModel):
    """
    Structured Clinical Recommendation returned to patient mobile app and doctor portal.
    """
    recommendation_id: uuid.UUID
    patient_id: uuid.UUID
    doctor_id: uuid.UUID
    doctor_name: str
    doctor_specialty: str
    clinical_notes: str
    urgency_level: str = "Medium"
    rec_type: str = "Follow-up Test"
    notify_immediately: bool = True
    follow_up_date: Optional[date] = None
    created_at: datetime
    notification_dispatched: bool = False

    model_config = ConfigDict(from_attributes=True)


class ClinicalSummaryResponse(BaseModel):
    """
    1-Page Compact Clinical Dashboard Payload (SDS Section 3.1.5, US-13, NFR-P-03).
    Must render in under 5 seconds for consulting physicians.
    """
    patient: PatientHeaderInfo
    recent_abnormal_flags: List[AbnormalFlagItem] = Field(default_factory=list)
    recent_reports: List[RecentReportSummary] = Field(default_factory=list)
    clinical_conditions: List[str] = Field(default_factory=list)
    sparklines: List[BiomarkerSparklineItem] = Field(default_factory=list)
    recommendations: List[RecommendationResponse] = Field(default_factory=list)
    ai_summary: str
    disclaimer: str = "AI analysis for informational purposes only. Not a medical diagnosis."
    execution_time_ms: float

    model_config = ConfigDict(from_attributes=True)
