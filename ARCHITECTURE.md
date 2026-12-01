# HealthSync — System Architecture & Technical Specifications

> **Document Version:** 2.3 (Final Implementation Baseline)  
> **Status:** 🟢 Complete & Verified (All 6 Sprints Implemented, 27/27 Tests Passing)  
> **Classification:** Engineering & Architecture Standard  
> **Group ID:** S26CS013 | **Product Owner:** Dr. Rabia Tehseen  

---

## 1. High-Level Architectural Overview

HealthSync is an AI-powered Personal Health Record (PHR) ecosystem engineered to solve the chronic fragmentation of Pakistan's diagnostic landscape. The platform ingests unstructured, paper-based lab reports, extracts biomarker records via an OCR pipeline, normalizes test results against reference ranges, provides longitudinal trend tracking and AI-driven clinical specialty triage, and facilitates clinician review with actionable follow-up recommendations.

The system adheres to a **3-Tier Layered Architecture** with strict boundary separation between Presentation, Application, and Data tiers.

```mermaid
graph TB
    subgraph Presentation_Tier ["Presentation Layer (Client Devices)"]
        MobileApp["Patient Mobile App (Flutter)<br/>• CameraCapture Component<br/>• ValidationUI (HITL Confirmation)<br/>• GraphVisualization (Longitudinal Trends)<br/>• QR Code Display / Share"]
        WebPortal["Doctor Web Portal (React / Flutter-Web)<br/>• Clinical Dashboard (1-Page Summary)<br/>• Longitudinal Trend Charts<br/>• Recommendation Engine UI<br/>• Patient QR Scanner"]
    end

    subgraph External_Services ["External Infrastructure"]
        FirebaseAuth["Firebase Authentication<br/>(OAuth & Token Authority)"]
        FCM["Firebase Cloud Messaging (FCM)<br/>(Push Notification Dispatch)"]
    end

    subgraph Application_Tier ["Application Layer (FastAPI Core Server & AI Subsystem)"]
        APIGateway["FastAPI Core REST API Gateway<br/>• JWT Auth Middleware & RBAC<br/>• Input Sanitization & Validation"]
        
        subgraph Core_Services ["Business Logic Services"]
            AuthService["Auth_Service<br/>(Firebase ID Token Verification & Session JWT)"]
            ReportController["ReportController<br/>(Upload, Orchestration, Validation, Redundancy Check)"]
            ProfileMgmt["Profile Management Service<br/>(Patient & Doctor Profiles, Scoped QR Tokens)"]
            SyncService["Sync & Notification Service<br/>(FCM Push Dispatch, Read Receipts)"]
        end
        
        subgraph AI_ML_Subsystem ["AI / ML Subsystem (Python Isolated Service)"]
            OCRProcessor["OCRProcessor_Service<br/>• Preprocessing & Legibility Gate<br/>• PaddleOCR Engine<br/>• Tabular Key-Value Parser"]
            TriageEngine["TriageEngine_Service<br/>• Unit Normalizer & Range Evaluator<br/>• Decision-Tree Specialty Classifier (.pkl)<br/>• 30-Day Redundancy Detection Engine<br/>• Delta Summary Generator"]
        end
    end

    subgraph Data_Tier ["Data Layer (Persistence & Offline Storage)"]
        SQLiteCache["Embedded SQLite Manager<br/>(Mobile Device Local Cache — Last 10 Reports)"]
        CloudPostgres["Cloud PostgreSQL (Supabase Managed)<br/>• Tables: Patient, Doctor, Lab_Report,<br/>  Biomarker_Record, Medical_Reference, Recs<br/>• Encrypted at Rest (AES-256)"]
        StorageBucket["Cloud Storage Bucket (Supabase / S3)<br/>(Encrypted Lab Report Scans & PDF Images)"]
    end

    %% Client to External & Gateway
    MobileApp -->|Credentials / OAuth| FirebaseAuth
    WebPortal -->|Credentials / OAuth| FirebaseAuth
    MobileApp -->|HTTPS / REST + Bearer JWT| APIGateway
    WebPortal -->|HTTPS / REST + Bearer JWT| APIGateway
    MobileApp <-->|Local Read / Write Cache| SQLiteCache

    %% Gateway to Internal Services
    APIGateway --> AuthService
    APIGateway --> ReportController
    APIGateway --> ProfileMgmt
    APIGateway --> SyncService

    %% Services Interconnections
    AuthService -.->|Verify ID Tokens| FirebaseAuth
    ReportController --> OCRProcessor
    ReportController --> TriageEngine
    ReportController --> CloudPostgres
    ReportController --> StorageBucket
    SyncService --> FCM
    FCM -->|Push Notifications| MobileApp
    TriageEngine --> CloudPostgres

    %% Persistence Links
    ProfileMgmt --> CloudPostgres
    SyncService --> CloudPostgres
```

---

## 2. Component Decomposition & Operational Flow

| Component Name | Tier | Primary Responsibilities |
|---|---|---|
| **Patient Mobile App** | Presentation | Built with Flutter; cross-platform Android/iOS client. Hosts camera viewfinder, report upload flow, editable Human-in-the-Loop verification screen, trend visualization charts, doctor recommendations list, and offline local cache sync. |
| **CameraCapture Component** | Presentation (Mobile) | Manages hardware camera, applies image compression, and executes on-device legibility pre-flight checks (blurriness, illumination, resolution) before transmission. |
| **ValidationUI Component (HITL)** | Presentation (Mobile) | Renders extracted biomarkers in an editable tabular form. Mandates explicit human verification/correction before saving (`NFR-C-01`). Data is never auto-committed. |
| **GraphVisualization Component** | Presentation (Shared) | Renders responsive time-series charts with clinical threshold overlays (target ranges, upper/lower bounds) using DM Sans/DM Mono aesthetics. |
| **Doctor Web Portal** | Presentation | Built with React / Flutter-Web; serves desktop-optimized clinical workflow: patient QR code scanning, single-page consolidated health summaries (`NFR-P-03` < 5s), multi-marker trend overlays, and recommendation authoring. |
| **FastAPI Core Server** | Application | Stateless, high-throughput asynchronous REST backend exposing OpenAPI/Swagger specifications, enforcing JWT validation and Role-Based Access Control (RBAC), and sanitizing inputs. |
| **Auth_Service** | Application | Interacts with Firebase Auth for identity verification, mints 60-minute scoped HealthSync JWTs, and handles refresh token rotations. |
| **ReportController** | Application | Orchestrates upload pipeline: image persistence to Supabase bucket, invocation of PaddleOCR, triage evaluation, 30-day redundancy check, and transactional DB commits. |
| **OCRProcessor_Service** | AI/ML Subsystem | Deep-learning OCR pipeline utilizing **PaddleOCR (PP-OCRv4)**. Executes image enhancement (grayscale, deskew, contrast stretching) and structured tabular parsing to extract `(marker_name, extracted_value, unit)`. |
| **TriageEngine_Service** | AI/ML Subsystem | Executes unit conversions to standard units, compares values against age/gender-stratified medical reference ranges, calculates risk flags, runs serialized scikit-learn Decision Tree model (`triage_classifier.pkl`) to identify candidate specialties, and appends non-diagnostic disclaimers (`NFR-C-02`). |
| **Sync & Notifications Service** | Application | Interfaces with Firebase Cloud Messaging (FCM) to deliver push notifications when doctors publish new clinical recommendations or update follow-up schedules. |
| **SQLiteManager (Local Cache)** | Data (Client) | Mobile embedded SQLite database persisting the last 10 processed reports and historical biomarker records for zero-latency, offline viewing. |
| **PostgreSQL Repository** | Data (Cloud) | Enterprise relational database hosted on Supabase (PostgreSQL 15+). Enforces relational integrity, foreign key cascades, and B-Tree indexes on search-heavy fields. |

---

## 3. Database Design & Relational Schema (SDS Section 5.2)

The database schema follows 3rd Normal Form (3NF), optimized for transactional consistency, rapid lookup of longitudinal records, and multi-tenant patient-physician isolation.

```mermaid
erDiagram
    Patient ||--o{ Lab_Report : "UPLOADS"
    Patient ||--o{ Clinical_Recommendation : "RECEIVES"
    Doctor ||--o{ Clinical_Recommendation : "WRITES"
    Lab_Report ||--|{ Biomarker_Record : "CONTAINS"
    Biomarker_Record }o--|| Medical_Reference : "EVALUATED_AGAINST"

    Patient {
        uuid patient_id PK
        varchar firebase_uid UK
        varchar full_name
        varchar email_address UK
        date date_of_birth
        varchar gender
        varchar contact_number
        timestamp created_at
    }

    Doctor {
        uuid doctor_id PK
        varchar firebase_uid UK
        varchar full_name
        varchar pmdc_number UK
        varchar specialization
        varchar clinic_name
        timestamp created_at
    }

    Lab_Report {
        uuid report_id PK
        uuid patient_id FK
        text image_url
        timestamp upload_timestamp
        varchar verification_status
    }

    Biomarker_Record {
        uuid record_id PK
        uuid report_id FK
        varchar marker_name
        numeric extracted_value
        varchar unit
        varchar risk_flag
    }

    Medical_Reference {
        uuid reference_id PK
        varchar marker_name
        numeric min_value
        numeric max_value
        varchar standard_unit
        varchar assoc_specialty
    }

    Clinical_Recommendation {
        uuid recommendation_id PK
        uuid patient_id FK
        uuid doctor_id FK
        text clinical_notes
        date follow_up_date
        timestamp created_at
    }
```

### 3.1 Field-Level Table Specifications

#### 3.1.1 `Patient` Table
Stores registered patient demographic records. Passwords are never stored locally.

```sql
CREATE TABLE Patient (
    patient_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firebase_uid VARCHAR(128) NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    email_address VARCHAR(255) NOT NULL UNIQUE,
    date_of_birth DATE NOT NULL,
    gender VARCHAR(10) NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    contact_number VARCHAR(20) NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE INDEX idx_patient_firebase_uid ON Patient(firebase_uid);
CREATE INDEX idx_patient_email ON Patient(email_address);
```

#### 3.1.2 `Doctor` Table
Maintains verified medical practitioners validated by Pakistan Medical & Dental Commission (PMDC) numbers.

```sql
CREATE TABLE Doctor (
    doctor_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firebase_uid VARCHAR(128) NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    pmdc_number VARCHAR(30) NOT NULL UNIQUE,
    specialization VARCHAR(60) NOT NULL,
    clinic_name VARCHAR(120) NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE INDEX idx_doctor_firebase_uid ON Doctor(firebase_uid);
CREATE INDEX idx_doctor_pmdc ON Doctor(pmdc_number);
CREATE INDEX idx_doctor_specialty ON Doctor(specialization);
```

#### 3.1.3 `Lab_Report` Table
Represents an uploaded diagnostic document instance linked to a patient.

```sql
CREATE TABLE Lab_Report (
    report_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES Patient(patient_id) ON DELETE CASCADE,
    image_url TEXT NOT NULL,
    upload_timestamp TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    verification_status VARCHAR(15) DEFAULT 'pending' NOT NULL CHECK (verification_status IN ('pending', 'verified', 'rejected'))
);

CREATE INDEX idx_lab_report_patient ON Lab_Report(patient_id);
CREATE INDEX idx_lab_report_timestamp ON Lab_Report(upload_timestamp DESC);
```

#### 3.1.4 `Biomarker_Record` Table
Normalized clinical observations extracted from lab reports.

```sql
CREATE TABLE Biomarker_Record (
    record_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_id UUID NOT NULL REFERENCES Lab_Report(report_id) ON DELETE CASCADE,
    marker_name VARCHAR(60) NOT NULL,
    extracted_value NUMERIC(10,2) NOT NULL,
    unit VARCHAR(20) NOT NULL,
    risk_flag VARCHAR(12) NOT NULL CHECK (risk_flag IN ('normal', 'low', 'high', 'critical'))
);

CREATE INDEX idx_biomarker_report ON Biomarker_Record(report_id);
CREATE INDEX idx_biomarker_name ON Biomarker_Record(marker_name);
```

#### 3.1.5 `Medical_Reference` Table
Clinical standard reference dictionary containing standardized physiological thresholds and associated clinical specialties.

```sql
CREATE TABLE Medical_Reference (
    reference_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    marker_name VARCHAR(60) NOT NULL UNIQUE,
    min_value NUMERIC(10,2) NOT NULL,
    max_value NUMERIC(10,2) NOT NULL,
    standard_unit VARCHAR(20) NOT NULL,
    assoc_specialty VARCHAR(60) NOT NULL
);

CREATE INDEX idx_med_ref_marker ON Medical_Reference(marker_name);
```

#### 3.1.6 `Clinical_Recommendation` Table
Structured or free-text consultations, instructions, and follow-up directives issued by a doctor to a patient.

```sql
CREATE TABLE Clinical_Recommendation (
    recommendation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES Patient(patient_id) ON DELETE CASCADE,
    doctor_id UUID NOT NULL REFERENCES Doctor(doctor_id) ON DELETE RESTRICT,
    clinical_notes TEXT NOT NULL,
    follow_up_date DATE NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE INDEX idx_rec_patient ON Clinical_Recommendation(patient_id);
CREATE INDEX idx_rec_doctor ON Clinical_Recommendation(doctor_id);
CREATE INDEX idx_rec_created_at ON Clinical_Recommendation(created_at DESC);
```

---

## 4. REST API Specification (SDS Section 6)

All protected endpoints require an `Authorization: Bearer <JWT>` header. The token payload contains `{ "sub": user_id, "role": "patient" | "doctor", "exp": timestamp }`.

```
Base URL: /api/v1
```

### 4.1 Authentication & Profile Endpoints

#### `POST /api/auth/register`
- **Description:** Registers a new patient or physician account after client-side Firebase authentication.
- **Request Body:**
  ```json
  {
    "firebase_token": "string (Firebase ID Token)",
    "role": "patient | doctor",
    "full_name": "string",
    "email": "string",
    "contact_number": "string (optional)",
    "profile": {
      "date_of_birth": "YYYY-MM-DD (patient only)",
      "gender": "Male | Female | Other (patient only)",
      "pmdc_number": "string (doctor only)",
      "specialization": "string (doctor only)",
      "clinic_name": "string (doctor only, optional)"
    }
  }
  ```
- **Response `201 Created`:**
  ```json
  {
    "user_id": "uuid",
    "role": "patient | doctor",
    "jwt": "string (HealthSync 60-min JWT)",
    "refresh_token": "string"
  }
  ```
- **Error Codes:** `400 Bad Request` (Invalid input or role), `409 Conflict` (Email or PMDC already exists).

#### `POST /api/auth/login`
- **Description:** Authenticates user via Firebase token and generates application session tokens.
- **Request Body:**
  ```json
  {
    "firebase_token": "string"
  }
  ```
- **Response `200 OK`:**
  ```json
  {
    "user_id": "uuid",
    "role": "patient | doctor",
    "jwt": "string",
    "refresh_token": "string"
  }
  ```
- **Error Codes:** `401 Unauthorized` (Invalid Firebase token), `404 Not Found` (Account not registered).

#### `POST /api/auth/refresh`
- **Description:** Exchanges a valid refresh token for a newly signed 60-minute JWT.
- **Request Body:** `{ "refresh_token": "string" }`
- **Response `200 OK`:** `{ "jwt": "string" }`
- **Error Codes:** `401 Unauthorized` (Token expired or revoked).

#### `GET /api/patients/{id}/qr`
- **Description:** Generates a secure, time-limited QR payload and scoped access token allowing a doctor to view the patient's records for 15 minutes.
- **Headers:** `Authorization: Bearer <patient_jwt>`
- **Response `200 OK`:**
  ```json
  {
    "patient_id": "uuid",
    "qr_payload": "https://portal.healthsync.app/access?token=eyJhbGciOi...",
    "scoped_access_token": "string",
    "expires_at": "ISO-8601 Timestamp"
  }
  ```
- **Error Codes:** `403 Forbidden` (User does not match `patient_id`).

---

### 4.2 Report Processing, OCR & Verification (HITL)

#### `POST /api/reports/upload`
- **Description:** Receives a captured lab report image, stores the raw image, performs legibility analysis, and executes PaddleOCR extraction. Returns candidate biomarkers to the frontend for human verification.
- **Headers:** `Authorization: Bearer <patient_jwt>`
- **Form Data (multipart/form-data):**
  - `file`: Image binary (JPEG, PNG)
  - `patient_id`: UUID
- **Processing Logic:**
  1. Image Quality Check: Reject if resolution < 800px width or Laplacian variance (blur metric) < threshold.
  2. Upload image to Supabase Storage bucket -> generate public/signed URL.
  3. Create record in `Lab_Report` with `verification_status = 'pending'`.
  4. Invoke `PaddleOCR` to parse text and bounding boxes.
  5. Run regex/heuristics to identify marker names, numerical values, and units.
  6. Return candidate list (uncommitted to `Biomarker_Record`).
- **Response `200 OK`:**
  ```json
  {
    "report_id": "uuid",
    "image_url": "https://storage.healthsync.app/reports/...",
    "extracted_biomarkers": [
      {
        "marker_name": "Hemoglobin",
        "extracted_value": 11.2,
        "unit": "g/dL",
        "reference_range": "12.0 - 15.0",
        "risk_flag": "low",
        "confidence": 0.94
      },
      {
        "marker_name": "HbA1c",
        "extracted_value": 7.8,
        "unit": "%",
        "reference_range": "4.0 - 5.6",
        "risk_flag": "high",
        "confidence": 0.91
      }
    ]
  }
  ```
- **Error Codes:** `422 Unprocessable Entity` (Image blurry or unreadable), `413 Payload Too Large` (> 15MB).

#### `PUT /api/reports/{id}/verify`
- **Description:** Human-in-the-Loop (HITL) commitment endpoint. Saves verified/edited biomarker data into the database and marks report as `'verified'`.
- **Headers:** `Authorization: Bearer <patient_jwt>`
- **Request Body:**
  ```json
  {
    "confirm": true,
    "edited_biomarkers": [
      {
        "marker_name": "Hemoglobin",
        "extracted_value": 11.2,
        "unit": "g/dL",
        "risk_flag": "low"
      },
      {
        "marker_name": "HbA1c",
        "extracted_value": 7.8,
        "unit": "%",
        "risk_flag": "high"
      }
    ]
  }
  ```
- **Response `200 OK`:**
  ```json
  {
    "status": "success",
    "report_id": "uuid",
    "verification_status": "verified",
    "saved_records_count": 2,
    "saved_records": [
      { "record_id": "uuid", "marker_name": "Hemoglobin", "risk_flag": "low" },
      { "record_id": "uuid", "marker_name": "HbA1c", "risk_flag": "high" }
    ]
  }
  ```
- **Error Codes:** `400 Bad Request` (Missing confirmation flag or invalid biomarker payload), `404 Not Found` (Report ID not found).

---

### 4.3 Analytics, Trends, Triage & Redundancy

#### `GET /api/biomarkers/{patientId}/trends`
- **Description:** Retrieves chronological biomarker observations for longitudinal graphing.
- **Query Params:** `marker_name` (string, required), `range` (e.g., `3m`, `6m`, `1y`, `all`, default: `all`).
- **Response `200 OK`:**
  ```json
  {
    "patient_id": "uuid",
    "marker_name": "HbA1c",
    "unit": "%",
    "reference_range": { "min": 4.0, "max": 5.6 },
    "series": [
      { "record_id": "uuid", "value": 7.2, "timestamp": "2026-03-15T09:30:00Z", "flag": "high" },
      { "record_id": "uuid", "value": 7.5, "timestamp": "2026-05-10T11:15:00Z", "flag": "high" },
      { "record_id": "uuid", "value": 7.8, "timestamp": "2026-06-12T08:45:00Z", "flag": "high" }
    ]
  }
  ```

#### `GET /api/summary/{patientId}`
- **Description:** Generates automated plain-language delta summary across recent laboratory history (requires >= 3 reports for trend delta computation).
- **Response `200 OK`:**
  ```json
  {
    "patient_id": "uuid",
    "report_count": 4,
    "delta_summary_text": "Over 3 months, your HbA1c rose from 7.2% to 7.8% and creatinine is above reference range. Hemoglobin remains slightly low at 11.2 g/dL."
  }
  ```

#### `POST /api/triage/{patientId}`
- **Description:** Evaluates current abnormal biomarker flags using a trained Decision Tree Classifier (`.pkl`) and returns suggested clinical specialties, confidence score, and mandatory safety disclaimer (`NFR-C-02`).
- **Request Body:**
  ```json
  {
    "abnormal_flags": [
      { "marker_name": "HbA1c", "risk_flag": "high", "value": 7.8 },
      { "marker_name": "Creatinine", "risk_flag": "high", "value": 1.6 }
    ]
  }
  ```
- **Response `200 OK`:**
  ```json
  {
    "specialty": "Endocrinology",
    "secondary_specialty": "Nephrology",
    "confidence": 0.86,
    "disclaimer": "This is informational only and not a medical diagnosis. Please consult a qualified physician for clinical assessment."
  }
  ```

#### `POST /api/redundancy/check`
- **Description:** Enforces duplicate testing safeguards. Checks if the specified diagnostic category or test was already performed within a 30-day sliding window.
- **Request Body:**
  ```json
  {
    "patient_id": "uuid",
    "test_category": "Complete Blood Count (CBC)"
  }
  ```
- **Response `200 OK`:**
  ```json
  {
    "is_redundant": true,
    "last_test_date": "2026-06-05T10:00:00Z",
    "days_since_last_test": 12,
    "message": "A Complete Blood Count (CBC) was performed 12 days ago. Redundant testing within 30 days may not be clinically necessary unless acute change is suspected."
  }
  ```

---

### 4.4 Clinical Recommendations & Doctor Portal

#### `POST /api/recommendations`
- **Description:** Allows an authenticated doctor to publish clinical notes and follow-up guidance for a linked patient.
- **Headers:** `Authorization: Bearer <doctor_jwt>`
- **Request Body:**
  ```json
  {
    "patient_id": "uuid",
    "doctor_id": "uuid",
    "clinical_notes": "Start metformin 500mg once daily. Recheck HbA1c and creatinine in 6 weeks. Increase daily water intake; reduce refined sugars.",
    "follow_up_date": "2026-07-24"
  }
  ```
- **Response `201 Created`:**
  ```json
  {
    "recommendation_id": "uuid",
    "timestamp": "2026-06-12T14:30:00Z",
    "status": "published",
    "fcm_dispatched": true
  }
  ```

#### `GET /api/recommendations/{patientId}`
- **Description:** Returns chronological list of medical instructions and follow-up dates for the patient.
- **Response `200 OK`:**
  ```json
  {
    "patient_id": "uuid",
    "recommendations": [
      {
        "recommendation_id": "uuid",
        "doctor_name": "Dr. Imran Sheikh",
        "specialization": "Endocrinology",
        "clinical_notes": "Start metformin 500mg once daily...",
        "follow_up_date": "2026-07-24",
        "created_at": "2026-06-12T14:30:00Z"
      }
    ]
  }
  ```

#### `GET /api/doctor/patients/{id}/summary`
- **Description:** Aggregation query rendering the complete 1-page clinical summary (< 5s SLA) for physician review upon scanning patient QR code.
- **Headers:** `Authorization: Bearer <doctor_jwt_or_scoped_token>`
- **Response `200 OK`:**
  ```json
  {
    "patient": {
      "patient_id": "uuid",
      "full_name": "Ayesha Khan",
      "age": 52,
      "gender": "Female",
      "last_visit_date": "2026-05-28"
    },
    "abnormal_flags_count": 2,
    "abnormal_flags": [
      { "marker_name": "HbA1c", "value": 7.8, "unit": "%", "risk_flag": "high" },
      { "marker_name": "Creatinine", "value": 1.6, "unit": "mg/dL", "risk_flag": "high" }
    ],
    "recent_trends": [
      { "marker_name": "HbA1c", "trend": "rising", "current": 7.8, "previous": 7.2 }
    ],
    "ai_triage_signal": {
      "recommended_specialty": "Endocrinology",
      "confidence": 0.86,
      "disclaimer": "Decision-support only — not a diagnosis."
    }
  }
  ```

#### `DELETE /api/account/{id}`
- **Description:** Right-to-be-forgotten / GDPR-compliant account deletion. Anonymizes or deletes all associated lab reports and biomarker records with confirmation.
- **Headers:** `Authorization: Bearer <user_jwt>`
- **Request Body:** `{ "patient_id": "uuid", "confirm": true }`
- **Response `200 OK`:** `{ "status": "deleted", "deletion_eta": "immediate" }`

---

## 5. UI/UX System & Design Tokens (Derived from Prototypes)

The UI system enforces a calm, trustworthy clinical palette designed to minimize user anxiety while highlighting abnormal medical values with high visibility and contrast.

### 5.1 Color Tokens
| Token | Hex Code | Purpose |
|---|---|---|
| `--t50` | `#f0f9fb` | Background wash, subtle info containers |
| `--t100` | `#e4f0f3` | Chip backgrounds, light badge fills |
| `--t200` | `#b8d7df` | Soft borders, card dividing lines |
| `--t500` | `#3a8fa0` | Mid-accent teal, active indicators |
| `--t600` | `#2b7a8c` | **Primary Brand Teal**: Primary CTA buttons, active tabs |
| `--t700` | `#1f6b7a` | Focused states, secondary text contrast |
| `--t900` | `#0d3b44` | Dark sidebar nav, deep clinical headers |
| `--s100` / `--s500` / `--s700` | `#e8f5e9` / `#3d9970` / `#2d7a56` | **Normal / Optimal**: Green badges, normal ranges |
| `--w100` / `--w500` / `--w700` | `#fff3e0` / `#e6a23c` / `#b0782c` | **Borderline / Warning**: Amber badges, caution flags |
| `--e100` / `--e500` / `--e700` | `#ffebee` / `#c44d4d` / `#9a3333` | **Abnormal / Critical**: Red alerts, high/low biomarker flags |
| `--n50` to `--n900` | `#f8fafa` to `#1a2e35` | Slate neutral scale for readable clinical contrast |
| `--wh` | `#ffffff` | Pure white cards and container surface |

### 5.2 Typography Tokens
- **Primary Font Family:** `'DM Sans', sans-serif` (300, 400, 500, 600) — clean legibility for general text and numeric values.
- **Monospace Font Family:** `'DM Mono', monospace` (400, 500) — used for timestamps, OTP input blocks, and PMDC / medical registration identifiers.

### 5.3 User Personas & Accessibility
1. **Patient Persona (Chronic Care, Tech-Cautious):**
   - High contrast, large interactive touch targets (min 44px height).
   - Frictionless report capture (< 10 minutes end-to-end).
   - Clear distinction between raw extracted text and verified data.
   - Non-alarming, plain-language disclaimers on AI suggestions.
   - Offline-first accessibility with persistent indicator.
2. **Physician Persona (Time-Constrained Clinical Specialist):**
   - High information density without visual clutter.
   - 1-page clinical summary rendered in under 5 seconds.
   - Direct biomarker history comparison (last 3–5 readings) with threshold lines.
   - One-click quick template application for prescription and lifestyle advice.

---

## 6. Non-Functional Requirements & Verification Targets

| Metric | Target Specification | Design Realization |
|---|---|---|
| **OCR Response Time** | $\le 10$ seconds (95th percentile) | Asynchronous task queue, image pre-compression to 1080p, PaddleOCR lightweight mobile models. |
| **OCR Character Error Rate (CER)** | $< 15\%$ on standardized reports | Preprocessing contrast enhancement, deskew filter, tabular layout bounding-box clustering. |
| **Triage Classification Accuracy** | $> 90\%$ on test validation split | Trained Decision Tree classifier on validated clinical dataset mapping multi-marker constellations. |
| **Doctor Summary Rendering** | $\le 5$ seconds | Denormalized aggregations, indexed foreign keys on `patient_id` and `upload_timestamp`. |
| **Offline Reliability** | 100% offline access to last 10 reports | Embedded SQLite cache synced via background isolates; read-only fallback when disconnected. |
| **Security & Privacy** | AES-256 at rest, TLS 1.2+ in transit, Zero plain passwords | Firebase Auth token authority, PBKDF2/JWT sessions, strict RBAC middleware. |
| **Regulatory & Ethical Gate** | Strict Human-in-the-Loop (`NFR-C-01`) | No automated commits to `Biomarker_Record` without explicit `confirm=True` from user in `ValidationUI`. |
| **AI Liability Mitigation** | Mandatory Informational Disclaimer (`NFR-C-02`) | Disclaimer banner permanently anchored to all triage screens and delta summaries. |
