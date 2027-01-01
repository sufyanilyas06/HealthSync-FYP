"""
HealthSync Report Ingestion & Verification Pydantic Schemas
Defines request and response payloads for report upload, blur quality gating,
PaddleOCR candidate biomarkers, and Human-in-the-Loop (HITL) transactional verification.
"""

from typing import List, Optional, Literal
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, model_validator


class BiomarkerExtractedItem(BaseModel):
    """Represents a single candidate biomarker observation extracted by OCR."""
    marker_name: str = Field(..., min_length=1, max_length=60, description="Biomarker name")
    extracted_value: float = Field(..., description="Observed numerical laboratory measurement")
    unit: str = Field(..., min_length=1, max_length=20, description="Measurement unit (e.g. g/dL, mg/dL, %)")
    reference_range: Optional[str] = Field(None, description="Normal range string if detected (e.g. 12.0 - 16.5)")
    risk_flag: str = Field(
        default="normal",
        description="Assigned clinical status flag"
    )
    confidence_score: float = Field(
        default=0.90,
        ge=0.0,
        le=1.0,
        description="OCR extraction confidence score (0.0 to 1.0)"
    )

    @field_validator("extracted_value")
    @classmethod
    def validate_positive_value(cls, v: float) -> float:
        if v < 0:
            raise ValueError("Biomarker value must be non-negative.")
        return round(v, 2)

    @field_validator("risk_flag", mode="before")
    @classmethod
    def normalize_risk_flag(cls, v: str) -> str:
        val = (str(v) if v else "normal").lower().strip()
        if val in ("normal", "low", "high", "critical"):
            return val
        if val in ("borderline", "elevated", "above_normal"):
            return "high"
        return "normal"


class ReportUploadResponse(BaseModel):
    """
    Response returned by POST /api/reports/upload.
    Delivers OCR-extracted candidate values to the client ValidationUI.
    Enforces HITL (NFR-C-01): Nothing is committed to Biomarker_Record until verified.
    """
    report_id: str = Field(..., description="UUID of pending lab report instance")
    patient_id: str
    image_url: str = Field(..., description="Storage URL of uploaded report scan")
    extracted_biomarkers: List[BiomarkerExtractedItem] = Field(
        default_factory=list,
        description="Candidate biomarkers awaiting human confirmation"
    )
    blur_score: float = Field(..., description="Laplacian variance quality metric")
    lab_name: Optional[str] = Field(default="Diagnostic Laboratory", description="Detected laboratory or hospital name")
    report_type: Optional[str] = Field(default="Blood Test", description="Detected diagnostic panel category")
    extraction_engine: str = Field(default="gemini_vision", description="AI/OCR engine used for extraction")
    overall_confidence: float = Field(default=0.90, description="Average extraction confidence score")
    status: str = Field(default="pending_verification", description="Current report state")
    disclaimer: str = Field(
        default="Review all values carefully against the original report. Data is only saved upon your explicit confirmation.",
        description="HITL instructions banner"
    )


class ReportVerifyRequest(BaseModel):
    """
    Payload sent by client ValidationUI upon patient confirmation (PUT /api/reports/{id}/verify).
    """
    confirm: bool = Field(
        ...,
        description="Must be explicitly True to commit records to database (NFR-C-01)"
    )
    edited_biomarkers: Optional[List[BiomarkerExtractedItem]] = Field(
        default=None,
        description="List of verified and/or user-corrected biomarker rows"
    )
    biomarkers: Optional[List[BiomarkerExtractedItem]] = Field(
        default=None,
        description="Alias for edited_biomarkers from mobile client"
    )
    lab_name: Optional[str] = Field(default="Diagnostic Laboratory")
    report_type: Optional[str] = Field(default="Blood Test")
    report_date: Optional[str] = Field(default=None)

    @model_validator(mode="after")
    def ensure_biomarkers_list(self):
        if self.edited_biomarkers is None and self.biomarkers is not None:
            self.edited_biomarkers = self.biomarkers
        if not self.edited_biomarkers:
            raise ValueError("At least one biomarker must be provided for verification.")
        return self


class SavedBiomarkerRecord(BaseModel):
    """Record saved in Biomarker_Record table."""
    record_id: str
    marker_name: str
    extracted_value: float
    unit: str
    risk_flag: str


class ReportVerifyResponse(BaseModel):
    """Response returned upon successful transactional HITL commitment."""
    status: str = "success"
    report_id: str
    verification_status: Literal["verified", "rejected"]
    saved_records_count: int
    saved_records: List[SavedBiomarkerRecord] = Field(default_factory=list)
    message: str = "All biomarker observations have been verified and persisted to your health record."


class LabReportDetailResponse(BaseModel):
    """Consolidated view of a lab report and its verified observations."""
    report_id: str
    patient_id: str
    image_url: str
    upload_timestamp: str
    verification_status: str
    biomarkers: List[SavedBiomarkerRecord] = Field(default_factory=list)
