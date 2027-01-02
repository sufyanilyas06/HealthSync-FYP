"""
HealthSync SQLAlchemy ORM Models
Direct translation of SDS Phase II Section 5.2 Schema Specification.
Supports PostgreSQL (Supabase) in production and SQLite in local fallback.
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Integer,
    String,
    Text,
    Date,
    DateTime,
    Numeric,
    ForeignKey,
    Index,
    CheckConstraint,
    Uuid,
    func
)
from sqlalchemy.orm import relationship
from .connection import Base


class Patient(Base):
    """
    Patient Entity (SDS 5.2.1)
    Stores registered patient demographic records.
    Auth credentials are fully delegated to Firebase Auth.
    """
    __tablename__ = "patients"

    patient_id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        doc="Unique patient identifier"
    )
    firebase_uid = Column(
        String(128),
        unique=True,
        nullable=False,
        index=True,
        doc="Reference to Firebase Auth identity (no plaintext password stored)"
    )
    full_name = Column(
        String(100),
        nullable=False,
        doc="Patient full name"
    )
    email_address = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
        doc="Login / contact email"
    )
    date_of_birth = Column(
        Date,
        nullable=False,
        doc="Used for age-adjusted reference ranges"
    )
    gender = Column(
        String(10),
        nullable=False,
        doc="Used for gender-adjusted reference ranges ('Male', 'Female', 'Other')"
    )
    contact_number = Column(
        String(20),
        nullable=True,
        index=True,
        doc="Phone contact"
    )
    pin_hash = Column(
        String(255),
        nullable=True,
        doc="Hashed 4-digit security PIN for persistent mobile login"
    )
    failed_pin_attempts = Column(
        Integer,
        default=0,
        nullable=False,
        doc="Consecutive failed PIN login attempts for brute-force lockout"
    )
    pin_locked_until = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp until which PIN login is temporarily locked after 5 failed tries"
    )
    blood_group = Column(
        String(10),
        nullable=True,
        default="O+",
        doc="Patient blood group (e.g. O+, A+, B+)"
    )
    chronic_conditions = Column(
        Text,
        nullable=True,
        default="None reported",
        doc="Comma-separated or free-text chronic conditions"
    )
    current_medications = Column(
        Text,
        nullable=True,
        default="None reported",
        doc="Current active medications"
    )
    allergies = Column(
        Text,
        nullable=True,
        default="No known allergies",
        doc="Known drug or food allergies"
    )
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        doc="Account creation time"
    )

    # Relationships
    lab_reports = relationship(
        "LabReport",
        back_populates="patient",
        cascade="all, delete-orphan",
        order_by="desc(LabReport.upload_timestamp)"
    )
    recommendations = relationship(
        "ClinicalRecommendation",
        back_populates="patient",
        cascade="all, delete-orphan",
        order_by="desc(ClinicalRecommendation.created_at)"
    )

    __table_args__ = (
        CheckConstraint(
            "gender IN ('Male', 'Female', 'Other')",
            name="chk_patient_gender"
        ),
    )

    def to_dict(self):
        return {
            "patient_id": str(self.patient_id),
            "firebase_uid": self.firebase_uid,
            "full_name": self.full_name,
            "email_address": self.email_address,
            "date_of_birth": self.date_of_birth.isoformat() if self.date_of_birth else None,
            "gender": self.gender,
            "contact_number": self.contact_number,
            "blood_group": self.blood_group or "O+",
            "chronic_conditions": self.chronic_conditions or "None reported",
            "current_medications": self.current_medications or "None reported",
            "allergies": self.allergies or "No known allergies",
            "has_pin": bool(self.pin_hash),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<Patient {self.full_name} ({self.email_address})>"


class Doctor(Base):
    """
    Doctor Entity (SDS 5.2.2)
    Maintains verified physicians registered with PMDC.
    """
    __tablename__ = "doctors"

    doctor_id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        doc="Unique physician identifier"
    )
    firebase_uid = Column(
        String(128),
        unique=True,
        nullable=False,
        index=True,
        doc="Firebase Auth identity reference"
    )
    full_name = Column(
        String(100),
        nullable=False,
        doc="Physician name"
    )
    email_address = Column(
        String(255),
        unique=True,
        nullable=True,
        index=True,
        doc="Doctor login email address"
    )
    password_hash = Column(
        String(255),
        nullable=True,
        doc="Hashed password for Doctor Portal authentication"
    )
    pmdc_number = Column(
        String(30),
        unique=True,
        nullable=False,
        index=True,
        doc="Medical license / PMDC registration number"
    )
    specialization = Column(
        String(60),
        nullable=False,
        index=True,
        doc="Clinical specialty (e.g. Endocrinology, Nephrology, Cardiology)"
    )
    clinic_name = Column(
        String(120),
        nullable=True,
        doc="Affiliated clinic / hospital name"
    )
    verification_status = Column(
        String(20),
        nullable=False,
        default="pending",
        index=True,
        doc="Super Admin credential verification status ('pending', 'approved', 'rejected')"
    )
    verified_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when Super Admin approved or rejected this physician"
    )
    verified_by = Column(
        String(255),
        nullable=True,
        doc="Super Admin email who reviewed this physician"
    )
    rejection_reason = Column(
        Text,
        nullable=True,
        doc="Optional reason provided when a physician registration is rejected"
    )
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        doc="Account creation time"
    )

    # Relationships
    recommendations = relationship(
        "ClinicalRecommendation",
        back_populates="doctor",
        order_by="desc(ClinicalRecommendation.created_at)"
    )

    def to_dict(self):
        return {
            "doctor_id": str(self.doctor_id),
            "firebase_uid": self.firebase_uid,
            "full_name": self.full_name,
            "email_address": self.email_address,
            "pmdc_number": self.pmdc_number,
            "specialization": self.specialization,
            "clinic_name": self.clinic_name,
            "verification_status": self.verification_status or "approved",
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
            "verified_by": self.verified_by,
            "rejection_reason": self.rejection_reason,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<Doctor {self.full_name} (PMDC: {self.pmdc_number})>"


class LabReport(Base):
    """
    Lab_Report Entity (SDS 5.2.3)
    Represents an uploaded diagnostic document instance linked to a patient.
    """
    __tablename__ = "lab_reports"

    report_id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        doc="Unique report identifier"
    )
    patient_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Foreign Key -> Patient owning this report"
    )
    image_url = Column(
        Text,
        nullable=False,
        doc="Storage URL of captured report image"
    )
    upload_timestamp = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
        doc="When the report was uploaded"
    )
    verification_status = Column(
        String(15),
        default="pending",
        nullable=False,
        doc="pending / verified / rejected (HITL enforcement)"
    )
    lab_name = Column(
        String(120),
        default="Diagnostic Laboratory",
        nullable=True,
        doc="Diagnostic center or lab name"
    )
    report_type = Column(
        String(80),
        default="Blood Test",
        nullable=True,
        doc="Category of diagnostic report"
    )

    # Relationships
    patient = relationship("Patient", back_populates="lab_reports")
    biomarkers = relationship(
        "BiomarkerRecord",
        back_populates="lab_report",
        cascade="all, delete-orphan",
        order_by="BiomarkerRecord.marker_name"
    )

    __table_args__ = (
        CheckConstraint(
            "verification_status IN ('pending', 'verified', 'rejected')",
            name="chk_report_verification_status"
        ),
    )

    def to_dict(self):
        return {
            "report_id": str(self.report_id),
            "patient_id": str(self.patient_id),
            "image_url": self.image_url,
            "upload_timestamp": self.upload_timestamp.isoformat() if self.upload_timestamp else None,
            "verification_status": self.verification_status,
            "lab_name": self.lab_name or "Diagnostic Laboratory",
            "report_type": self.report_type or "Blood Test",
            "biomarkers": [b.to_dict() for b in self.biomarkers] if self.biomarkers else []
        }

    def __repr__(self):
        return f"<LabReport {self.report_id} - Patient {self.patient_id} ({self.verification_status})>"


class BiomarkerRecord(Base):
    """
    Biomarker_Record Entity (SDS 5.2.4)
    Persists verified individual numerical lab observations extracted from reports.
    """
    __tablename__ = "biomarker_records"

    record_id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        doc="Unique biomarker record identifier"
    )
    report_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("lab_reports.report_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Foreign Key -> Lab_Report source"
    )
    marker_name = Column(
        String(60),
        nullable=False,
        index=True,
        doc="Name of biomarker (e.g. Hemoglobin, HbA1c, Creatinine)"
    )
    extracted_value = Column(
        Numeric(10, 2),
        nullable=False,
        doc="Verified numeric test value"
    )
    unit = Column(
        String(20),
        nullable=False,
        doc="Unit of measurement (e.g. g/dL, %, mg/dL)"
    )
    risk_flag = Column(
        String(12),
        nullable=False,
        doc="normal / low / high / critical"
    )

    # Relationships
    lab_report = relationship("LabReport", back_populates="biomarkers")

    __table_args__ = (
        CheckConstraint(
            "risk_flag IN ('normal', 'low', 'high', 'critical')",
            name="chk_biomarker_risk_flag"
        ),
    )

    def to_dict(self):
        return {
            "record_id": str(self.record_id),
            "report_id": str(self.report_id),
            "marker_name": self.marker_name,
            "extracted_value": float(self.extracted_value) if self.extracted_value is not None else None,
            "unit": self.unit,
            "risk_flag": self.risk_flag,
        }

    def __repr__(self):
        return f"<BiomarkerRecord {self.marker_name}={self.extracted_value} {self.unit} ({self.risk_flag})>"


class MedicalReference(Base):
    """
    Medical_Reference Entity (SDS 5.2.5)
    Canonical dictionary of biomarker thresholds and clinical specialties.
    """
    __tablename__ = "medical_references"

    reference_id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        doc="Reference range identifier"
    )
    marker_name = Column(
        String(60),
        nullable=False,
        unique=True,
        index=True,
        doc="Biomarker name this range applies to"
    )
    min_value = Column(
        Numeric(10, 2),
        nullable=False,
        doc="Lower bound of normal physiological range"
    )
    max_value = Column(
        Numeric(10, 2),
        nullable=False,
        doc="Upper bound of normal physiological range"
    )
    standard_unit = Column(
        String(20),
        nullable=False,
        doc="Canonical standardized unit for normalization"
    )
    assoc_specialty = Column(
        String(60),
        nullable=False,
        index=True,
        doc="Specialty associated with abnormality (e.g. Endocrinology, Nephrology)"
    )

    def to_dict(self):
        return {
            "reference_id": str(self.reference_id),
            "marker_name": self.marker_name,
            "min_value": float(self.min_value),
            "max_value": float(self.max_value),
            "standard_unit": self.standard_unit,
            "assoc_specialty": self.assoc_specialty,
        }

    def __repr__(self):
        return f"<MedicalReference {self.marker_name} [{self.min_value}-{self.max_value} {self.standard_unit}] -> {self.assoc_specialty}>"


class ClinicalRecommendation(Base):
    """
    Clinical_Recommendation Entity (SDS 5.2.6)
    Structured or free-text consultation instructions provided by a physician.
    """
    __tablename__ = "clinical_recommendations"

    recommendation_id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        doc="Unique recommendation identifier"
    )
    patient_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Foreign Key -> Target Patient"
    )
    doctor_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("doctors.doctor_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        doc="Foreign Key -> Authoring Physician"
    )
    clinical_notes = Column(
        Text,
        nullable=False,
        doc="Structured or free-text follow-up instructions"
    )
    urgency_level = Column(
        String(20),
        default="Medium",
        nullable=True,
        doc="Priority level: Low, Medium, High"
    )
    rec_type = Column(
        String(40),
        default="Follow-up Test",
        nullable=True,
        doc="Recommendation category"
    )
    notify_immediately = Column(
        Boolean,
        default=True,
        nullable=False,
        doc="Whether to trigger an immediate heads-up alert on patient mobile app"
    )
    follow_up_date = Column(
        Date,
        nullable=True,
        doc="Suggested follow-up date"
    )
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
        doc="Timestamp of entry"
    )

    # Relationships
    patient = relationship("Patient", back_populates="recommendations")
    doctor = relationship("Doctor", back_populates="recommendations")

    def to_dict(self):
        return {
            "recommendation_id": str(self.recommendation_id),
            "patient_id": str(self.patient_id),
            "doctor_id": str(self.doctor_id),
            "doctor_name": self.doctor.full_name if self.doctor else None,
            "specialization": self.doctor.specialization if self.doctor else None,
            "clinical_notes": self.clinical_notes,
            "urgency_level": self.urgency_level or "Medium",
            "rec_type": self.rec_type or "Follow-up Test",
            "notify_immediately": bool(self.notify_immediately if self.notify_immediately is not None else True),
            "follow_up_date": self.follow_up_date.isoformat() if self.follow_up_date else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<ClinicalRecommendation {self.recommendation_id} - Doctor {self.doctor_id} to Patient {self.patient_id}>"


class OtpVerification(Base):
    """
    OTP Verification Entity
    Stores short-lived 6-digit Email OTP codes for account sign-up and PIN reset.
    """
    __tablename__ = "otp_verifications"

    phone_number = Column(
        String(30),
        primary_key=True,
        doc="Normalized E.164 phone number (+923XXXXXXXXX)"
    )
    email = Column(
        String(255),
        nullable=True,
        doc="Destination email address where the real 6-digit OTP was dispatched"
    )
    purpose = Column(
        String(20),
        default="signup",
        nullable=False,
        doc="OTP flow purpose: 'signup' | 'reset_pin'"
    )
    otp_code = Column(
        String(10),
        nullable=False,
        doc="6-digit verification code"
    )
    attempts = Column(
        Integer,
        default=0,
        nullable=False,
        doc="Number of failed verification attempts against this OTP"
    )
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
        doc="Expiration timestamp (5 minutes from creation)"
    )
    last_sent_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp of last OTP dispatch for resend rate-limiting"
    )
    verified = Column(
        String(10),
        default="false",
        nullable=False,
        doc="Whether this OTP has been verified"
    )
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class DoctorPairingCode(Base):
    """
    Short-lived (5-minute) rotating pairing token & 6-digit code displayed on the
    Doctor Desktop Portal as a QR code for the Patient Mobile App to scan.
    """
    __tablename__ = "doctor_pairing_codes"

    pairing_id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    doctor_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("doctors.doctor_id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    qr_token = Column(
        String(128),
        unique=True,
        nullable=False,
        index=True,
        doc="Opaque cryptographic token encoded in Doctor's QR code"
    )
    pairing_code = Column(
        String(12),
        unique=True,
        nullable=False,
        index=True,
        doc="Human-readable 6-digit fallback pairing code"
    )
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
        doc="5-minute expiry timestamp for anti-replay security"
    )
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    doctor = relationship("Doctor")


class DoctorPatientLink(Base):
    """
    WhatsApp-style 24-Hour Patient-Consented Access Session.
    Created when a Patient scans a Doctor's QR code and confirms consent.
    Automatically expires after 24 hours OR immediately when revoked by the Patient.
    """
    __tablename__ = "doctor_patient_links"

    link_id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    doctor_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("doctors.doctor_id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    patient_id = Column(
        Uuid(as_uuid=True),
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    granted_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        doc="24 hours from consent grant; access automatically terminates after this time"
    )
    revoked_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when patient manually disconnected this doctor"
    )
    status = Column(
        String(15),
        default="active",
        nullable=False,
        index=True,
        doc="active | revoked | expired"
    )

    doctor = relationship("Doctor")
    patient = relationship("Patient")

    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'revoked', 'expired')",
            name="chk_link_status"
        ),
    )
