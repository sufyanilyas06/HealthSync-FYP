-- HealthSync PostgreSQL Migration: 001_initial_schema.sql
-- Direct realization of SDS Phase II Section 5.2 Schema Specification
-- Compatible with PostgreSQL 15+ / Supabase

-- Enable UUID extension if not already present
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Patient Table
CREATE TABLE IF NOT EXISTS patients (
    patient_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firebase_uid VARCHAR(128) NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    email_address VARCHAR(255) NOT NULL UNIQUE,
    date_of_birth DATE NOT NULL,
    gender VARCHAR(10) NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    contact_number VARCHAR(20) NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_patients_firebase_uid ON patients(firebase_uid);
CREATE INDEX IF NOT EXISTS idx_patients_email ON patients(email_address);

-- 2. Doctor Table
CREATE TABLE IF NOT EXISTS doctors (
    doctor_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firebase_uid VARCHAR(128) NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    pmdc_number VARCHAR(30) NOT NULL UNIQUE,
    specialization VARCHAR(60) NOT NULL,
    clinic_name VARCHAR(120) NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_doctors_firebase_uid ON doctors(firebase_uid);
CREATE INDEX IF NOT EXISTS idx_doctors_pmdc ON doctors(pmdc_number);
CREATE INDEX IF NOT EXISTS idx_doctors_specialty ON doctors(specialization);

-- 3. Lab_Report Table
CREATE TABLE IF NOT EXISTS lab_reports (
    report_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    image_url TEXT NOT NULL,
    upload_timestamp TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    verification_status VARCHAR(15) DEFAULT 'pending' NOT NULL CHECK (verification_status IN ('pending', 'verified', 'rejected'))
);

CREATE INDEX IF NOT EXISTS idx_lab_reports_patient ON lab_reports(patient_id);
CREATE INDEX IF NOT EXISTS idx_lab_reports_timestamp ON lab_reports(upload_timestamp DESC);

-- 4. Biomarker_Record Table
CREATE TABLE IF NOT EXISTS biomarker_records (
    record_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_id UUID NOT NULL REFERENCES lab_reports(report_id) ON DELETE CASCADE,
    marker_name VARCHAR(60) NOT NULL,
    extracted_value NUMERIC(10, 2) NOT NULL,
    unit VARCHAR(20) NOT NULL,
    risk_flag VARCHAR(12) NOT NULL CHECK (risk_flag IN ('normal', 'low', 'high', 'critical'))
);

CREATE INDEX IF NOT EXISTS idx_biomarkers_report ON biomarker_records(report_id);
CREATE INDEX IF NOT EXISTS idx_biomarkers_marker_name ON biomarker_records(marker_name);

-- 5. Medical_Reference Table
CREATE TABLE IF NOT EXISTS medical_references (
    reference_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    marker_name VARCHAR(60) NOT NULL UNIQUE,
    min_value NUMERIC(10, 2) NOT NULL,
    max_value NUMERIC(10, 2) NOT NULL,
    standard_unit VARCHAR(20) NOT NULL,
    assoc_specialty VARCHAR(60) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_medical_references_marker ON medical_references(marker_name);
CREATE INDEX IF NOT EXISTS idx_medical_references_specialty ON medical_references(assoc_specialty);

-- 6. Clinical_Recommendation Table
CREATE TABLE IF NOT EXISTS clinical_recommendations (
    recommendation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    doctor_id UUID NOT NULL REFERENCES doctors(doctor_id) ON DELETE RESTRICT,
    clinical_notes TEXT NOT NULL,
    follow_up_date DATE NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_recommendations_patient ON clinical_recommendations(patient_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_doctor ON clinical_recommendations(doctor_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_created_at ON clinical_recommendations(created_at DESC);
