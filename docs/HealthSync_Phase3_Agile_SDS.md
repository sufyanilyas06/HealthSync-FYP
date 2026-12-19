# BS(CS/SE/DS/AI) FINAL PROJECT
## Agile Software Design Specification
### HealthSync: Intelligent Medical Report Digitization

![UCP Logo](diagrams_phase3/ucp_logo.png)

**Product Owner**  
Dr. Rabia Tehseen

**Presented by:**  
**Group ID:** S26CS013

| Student Reg# | Student Name |
|---|---|
| `L1S23BSCS0222` | Arham Zakir |
| `L1S23BSCS0223` | Sufyan Ilyas |
| `L1S23BSCS0195` | Umair Ali |

**Faculty of Information Technology & Computer Science**  
**University of Central Punjab**

---

# Agile Software Design Specification
## SDS Phase III
**Version:** 1.0  

**Product Owner:** Dr. Rabia Tehseen  
**Scrum Master:** Arham Zakir  
**Group:** S26CS013  

### Team

| Member Name | Roles |
|---|---|
| **Arham Zakir** (`L1S23BSCS0222`) | Scrum Master; ML Engineer; Team Management; Doctor Web Portal Development (React 18 + Vite) |
| **Sufyan Ilyas** (`L1S23BSCS0223`) | Backend Engineer (FastAPI); OCR Pipeline Development (OpenCV + PaddleOCR); QA & Automated Testing |
| **Umair Ali** (`L1S23BSCS0195`) | Mobile App Lead (Flutter / Android APK); Database Development (SQLAlchemy / PostgreSQL / SQLite Offline Cache) |

---

## Table of Contents

- **Table of Contents** ..................................................................................... i
- **Revision History & Sprint Log** .............................................................. ii
- **Previous Phases Feedback** ................................................................... ii
- **Abstract** ................................................................................................ iii
- **1. Introduction and Background** ............................................................ 1
  - 1.1 Product Vision & Problem Context .................................................... 1
  - 1.2 Stakeholders Identification ................................................................. 1
- **2. Sprint Breakdown and History** .......................................................... 2
  - 2.1 Completed Work: Sprints 1 & 2 ......................................................... 2
  - 2.2 Sprint 1 & 2 Retrospective Key Takeaways ........................................ 2
  - 2.3 Sprint-wise Design Evolution ............................................................. 2
- **3. UML Diagrams (Updated)** ................................................................ 3
- **4. Active Execution: Sprint 3 & 4** ......................................................... 4
  - 4.1 Planned sprint Overview: ................................................................... 4
  - 4.2 User Stories and Product Backlog for Planned Sprints ...................... 4
  - 4.3 Kanban Board / Task Tracking ........................................................... 5
- **5. Unit and Integration Testing** ........................................................... 6
  - 5.1 Overview ........................................................................................... 6
  - 5.2 Version Control ................................................................................. 7
- **6. Revised Project Plan** ........................................................................ 7
- **7. References** ....................................................................................... 7
- **Appendix A: Glossary** .......................................................................... 8
- **Appendix B: Sprint and Phase Retrospective Report** ............................ 9
  - Retrospective Overview & Header ........................................................... 9
  - Sprint Summary: Planned, Achieved, and Carried Forward ...................... 9
  - Follow-up on Previous Action Items ........................................................ 10
  - Discussion: Start, Stop, Continue ............................................................ 10
  - New Action Items .................................................................................... 11
  - Metrics Snapshot ..................................................................................... 11
  - Semester wise SDP Meeting Report ........................................................ 12

---

## Revision History & Sprint Log

| Version | Sprint | Date | Changes | Owner |
|---|---|---|---|---|
| 1.0–1.2 | Phase I / Sprint 0 | March–May 2026 | Initial SRS, problem vision, user research, 17 user stories (`US-01`–`US-17`), risk analysis, and initial backlog. | All Members |
| 2.0 | Phase II (SDS) | April–September 2026 | Three-tier system architecture, 6-table ERD/schema, UML diagrams, API contracts, DFDs, UI templates (`mobile_UI.html`, `web_UI.html`), test plan (`TC-01`–`TC-12`), and sprint roadmap (`docs/healthsync(P2).pdf`). | All Members |
| 3.0-draft | Phase III Draft | 01 December 2026 | Initial Phase III compilation prepared prior to repository-level codebase audit. | All Members |
| **1.0 (Phase III)** | **Sprints 1–4 / Audit Closure** | **02 December 2026** | **Complete Phase III SDS strictly aligned to UCP template and audited repository baseline (`0a2a776`): reconciled 7-table server + 2-table mobile SQLite schema (`002_reconciled_schema.sql`), finalized Flutter + React 18/Vite + FastAPI stack, updated UML/ERD/Architecture/DFD diagrams, live pytest (`27/28`), Flutter (`1/1`) & Vite build logs, defect register (`DEF-01`–`DEF-04`), reconciled 105 SP Jira backlog, and honest Git & OCR disclosures.** | All Members |

---

## Previous Phases Feedback

### Idea Defence Feedback (Screenshot)

> **[Insert Official Idea Defence Feedback Screenshot Here — Do Not Fabricate Feedback Wording]**

### Phase 2 (SDS) Feedback (Screenshot)

> **[Insert Official Phase 2 (SDS) Feedback Screenshot Here — Do Not Fabricate Feedback Wording]**

*Note: In addition to attaching the official evaluation screenshots above prior to printing, all codebase-verifiable technical findings carried forward from Phase II (`PO-01`–`PO-04`, `D03`–`D12`)—including locking the Doctor Web Portal to React 18 + Vite, replacing shut-down Firebase Dynamic Links with 24-hour scoped QR JWTs, reconciling the 7-table schema, correcting story-point totals (`105 SP`), and enforcing HITL gating across all UML/DFD diagrams—have been addressed in this Phase III specification.*

---

## Abstract

HealthSync (*Intelligent Medical Report Digitization*) is an AI-assisted personal health record (PHR) ecosystem designed to solve the fragmentation of paper and image-based diagnostic laboratory reports in Pakistan. Patients frequently misplace reports across disparate diagnostic laboratories and repeat costly tests, while physicians lack rapid longitudinal visibility during brief clinical consultations. HealthSync integrates mobile software engineering (Flutter Android application with 16 screens and local SQLite offline caching), modern web engineering (React 18 + Vite physician portal), RESTful backend architecture (FastAPI with 27 HTTP routes and SQLAlchemy 2.0 dual SQLite/PostgreSQL persistence across 7 server tables), computer vision and OCR (OpenCV Laplacian legibility quality gate, CLAHE/deskew preprocessing, and PaddleOCR tabular extraction), and applied machine learning (a serialized scikit-learn Decision Tree specialty triage model covering 7 clinical specialties).

As of the audited repository baseline (**02 December 2026**, GitHub commit `0a2a776`), all 13 functional modules (`MOD-00`–`MOD-12`) are implemented in code. Live verification produced **27 PASSED and 1 FAILED** across 28 automated backend `pytest` unit, integration, and end-to-end tests (`DEF-01`: `1.4x` vs `1.5x` critical flag rule mismatch on `HbA1c=7.9%`), **1/1 PASSED** Flutter smoke test, a clean React Doctor Portal production build (`93` modules in `4.03s`), a **`41.5 ms`** backend clinical summary latency (`< 5.0s` SLA `NFR-P-03`), and **`96.08% ± 2.77%`** 5-fold stratified cross-validation accuracy on the rule-derived triage Decision Tree. Four active defects (`DEF-01`–`DEF-04`, including a PaddleOCR `3.x` runtime fallback to a heuristic parser due to missing `paddlepaddle`), incomplete RBAC wiring on non-auth routers, unautomated `TC-11` mobile offline tests, and single-commit Git history are transparently documented with a structured remediation plan.

---

## 1. Introduction and Background

### 1.1 Product Vision & Problem Context

**Real-Time Problem Description:**  
In Pakistan's healthcare landscape, patients receive diagnostic laboratory reports (e.g., CBC, HbA1c, Lipid Profile, RFT, LFT) as physical paper printouts or unstructured images from multiple laboratories such as Chughtai Lab, Islamabad Diagnostic Centre, Shaukat Khanum Clinical Labs, Aga Khan University Hospital Lab, and Excel Labs. Because these records are rarely digitized in a structured format, patients lose historical baselines, repeat recent diagnostic tests unnecessarily, and struggle to interpret biomarker changes over time. Physicians, constrained by high outpatient volumes, must manually scan stacked paper reports during short consultations, delaying clinical assessment.

**Product Vision:**  
HealthSync provides a unified, patient-centred PHR ecosystem where patients capture diagnostic scans via smartphone, automatically screen image legibility, extract candidate biomarkers, **verify or edit every extracted value before database persistence (Human-in-the-Loop `NFR-C-01`)**, visualize longitudinal biomarker trends, receive informational AI specialty triage with mandatory non-diagnostic disclaimers (`NFR-C-02`), and securely share time-bound records with physicians via scoped QR access tokens.

**Target Users:**
- **Patients (Primary Mobile Users):** Chronic-disease and routine-care patients using the Flutter mobile application to digitize, verify, track, and share their laboratory history (including offline access to their last 10 reports).
- **Physicians / Doctors (Web Portal Users):** PMDC-registered clinicians using the React web portal to inspect authorized 1-page compact clinical summaries (`< 5.0s` SLA) and publish structured follow-up recommendations.

**Objectives of the System:**
1. Provide secure role-based registration, authentication, JWT session refresh (`60-min` access / `7-day` refresh), SIM 6-digit OTP onboarding, and 4-digit persistent PIN unlock (`US-01`–`US-03`).
2. Enable controlled patient-doctor record sharing via stateless `24-hour` scoped QR JWT links (`US-04`).
3. Enforce an automated OpenCV legibility quality gate (`>= 500x500` px, Laplacian variance `>= 85.0`) and image enhancement pipeline (grayscale, CLAHE, deskew) prior to OCR extraction (`US-05`, `US-06`).
4. Enforce strict Human-in-the-Loop (HITL) verification so zero unconfirmed OCR outputs enter verified clinical storage (`US-07`, `NFR-C-01`).
5. Normalize units across 6 clinical conversion rules and flag abnormal values (`normal`, `low`, `high`, `critical`) against 42 seeded Pakistani medical reference standards (`US-08`).
6. Render longitudinal biomarker trend charts (`3M`, `6M`, `1Y`, `all`) and plain-language delta summaries (`US-09`, `US-10`).
7. Provide AI specialty triage across 7 clinical specialties and 30-day redundant-test alerts with mandatory non-diagnostic disclaimers (`US-11`, `US-12`, `NFR-C-02`).
8. Deliver a `< 5.0s` 1-page clinical summary web dashboard for physicians and structured recommendation notifications (`US-13`–`US-16`, `NFR-P-03`).
9. Ensure privacy via cascading account erasure (`NFR-S-02`) and offline read-only access to the 10 most recent verified reports via mobile SQLite (`US-17`, `NFR-A-01`).

**User Research (Phase I Baseline):**  
During Phase I requirements elicitation, the team conducted structured interviews and observations with **18 patients** and **7 physicians**, alongside a quantitative survey of **38 chronic-disease patients**. Phase I recorded that **89%** of surveyed patients had unnecessarily repeated diagnostic tests, **73%** had lost or misplaced laboratory reports, and **91%** preferred visual biomarker trend graphs over raw numeric tables. *(Carried forward from Phase I SRS; no separate Phase III survey was conducted. Raw anonymized survey exports should be attached to the final defence dossier.)*

**Expected Benefits and Potential Beneficiaries:**
- **Patients:** Reduced duplicate lab expenses, preserved longitudinal records, understandable visual trends, offline access during clinic visits, and organized doctor advice.
- **Physicians:** Instant `< 5.0s` clinical overview (measured **`41.5 ms`** backend) highlighting recent abnormal biomarkers, 6-month sparklines, and structured recommendation dispatch.
- **Healthcare Workflow:** Lower transcription risk through mandatory patient HITL confirmation and cleaner consultation hand-offs.

### 1.2 Stakeholders Identification

| Stakeholder | Role | Expectations |
|---|---|---|
| **Patient** | Primary mobile-app user (Flutter Android APK); captures reports, verifies OCR candidates, reviews trends, shares QR codes, views doctor recommendations. | Easy mobile scanning, trustworthy HITL editing before saving, clear non-diagnostic AI guidance, offline access to recent reports (`NFR-A-01`), and permanent account deletion (`NFR-S-02`). |
| **Physician / Doctor** | Web portal user (React 18 + Vite); reviews authorized patient clinical summaries, abnormal flags, history, and authors recommendations. | Sub-5-second 1-page clinical summary (`NFR-P-03`), accurate longitudinal flags, clear disclaimer boundaries, and rapid recommendation publishing. |
| **Product Owner / Supervisor (Dr. Rabia Tehseen)** | Academic oversight, sprint evaluation, and scope/deferral authority. | Strict adherence to UCP Phase III standards, honest test reporting backed by live logs, reconciled design diagrams, and visible multi-member engineering contributions. |
| **Development Team (Group S26CS013)** | System architecture, mobile/web/backend implementation, ML/OCR integration, and QA verification. | Clear module boundaries, reproducible automated test suites, and disciplined defect closure via GitHub Pull Requests. |
| **External / OS Service Providers** | Firebase Authentication, Firebase Cloud Messaging (FCM), Android native `SmsManager`, and Supabase PostgreSQL (production target). | Clean service abstraction with reliable local/simulation fallbacks for academic development and straightforward production credential injection. |

---

## 2. Sprint Breakdown and History

### 2.1 Completed Work: Sprints 1 & 2

Following Sprint 0 foundation scaffolding (`10` setup SP: architecture, SQLAlchemy ORM, 42 seeded Pakistani biomarkers, and 55 synthetic diagnostic PDFs/PNGs across 5 laboratories), **Sprints 1 and 2** delivered the core authentication, QR linking, image quality gate, OCR ingestion, and HITL verification subsystems.

| Sprint | Objective / Focus Area | Key Features Delivered | Status | Planned Velocity | Delivered Velocity |
|---|---|---|---|---|---|
| **Sprint 1** | Authentication, User Profiles, RBAC & Scoped QR Linking (`US-01`–`US-04`) | Patient & PMDC Doctor Registration/Login (`auth_router.py`), 60-min Access JWT & 7-day Refresh Rotation, SIM 6-Digit OTP (`otp_verifications`) + 4-Digit PBKDF2-SHA256 PIN Lock, RBAC utilities (`rbac.py`), Stateless 24-hour Scoped QR Token (`GET /api/patients/{id}/qr`), Flutter Onboarding/Login/OTP/PIN/QR Screens (`test_auth.py`: **10/10 PASSED**). | Completed *(RBAC wiring on non-auth routers & web `client.js` fix carried to hardening)* | 11 Story Points | 11 Story Points |
| **Sprint 2** | Camera Capture, OpenCV Quality Gate, OCR Extraction & HITL Verification (`US-05`–`US-07`) | Flutter `UploadSourceScreen`, `CameraScanScreen`, `OcrVerifyScreen`, `UploadSuccessScreen`; OpenCV Laplacian blur gate (`>= 85.0`, min `500x500`), CLAHE & affine deskew (`image_preprocessor.py`); tabular OCR row parser (`ocr_service.py`); HITL no-auto-commit upload (`POST /api/reports/upload`) & transactional verify (`PUT /api/reports/{id}/verify`) (`test_ocr_pipeline.py`: **6/7 PASSED, 1 FAILED `DEF-01`**). | Completed in Code *(2 active defects `DEF-01` & `DEF-02` carried to Sprint 3/4 hardening)* | 21 Story Points | 21 Story Points *(pending `DEF-01`/`DEF-02` closure)* |

**Story-Point Accounting Reconciliation (`D10`):** Earlier drafts contained conflicting totals (`86` in P1 prose, `95` summed in P2, `96` in `MODULES_STATE.md` header, `105` in Jira CSV). Officially reconciled across all phases: **85 feature story points** (`US-01`–`US-17` across Sprints 1–5: `11 + 21 + 18 + 24 + 11`) + **20 setup/QA engineering points** (`10` SP Sprint 0 + `10` SP Sprint 6) = **105 total project story points** (matching `docs/jira/healthsync_jira_import.csv`).

### 2.2 Sprint 1 & 2 Retrospective Key Takeaways

- **What went well:** Strict Human-in-the-Loop safety (`NFR-C-01`) was enforced end-to-end (`0` uncommitted biomarker rows written on upload; `confirm=false` rejected with `400 Bad Request`). OpenCV Laplacian blur screening (`TC-04`) reliably blocked low-quality images, and adding native Android SIM OTP + 4-digit PIN lock improved mobile login usability while passing all `10/10` authentication tests.
- **Improvement area:** Two technical defects surfaced during live codebase verification—(1) duplicated risk-flagging logic in `report_router.py:186` (`1.4x max`) diverged from `triage_service.py:120` (`1.5x max`), causing `test_tc06_verify_and_commit_endpoint` to fail (`DEF-01`); and (2) `paddleocr 3.x` rejected the deprecated `show_log=False` argument without `paddlepaddle` installed, forcing fallback to the heuristic parser (`DEF-02`). Additionally, JWT/RBAC guards must be extended to all non-auth routers, and all three members must transition from a single bulk commit (`0a2a776`) to incremental feature branches and Pull Requests.

### 2.3 Sprint-wise Design Evolution

As development progressed from the Phase II SDS baseline into implementation (`commit 0a2a776`), several architectural and schema refinements were introduced based on real platform constraints and mobile/web integration feedback:

- **In Sprint 0**, we established the three-tier architecture, dual SQLite/PostgreSQL SQLAlchemy 2.0 ORM, 42 canonical Pakistani biomarkers, and 55 synthetic diagnostic reports across 5 Pakistani laboratories.
- **In Sprint 1**, we realized **Firebase Dynamic Links** (referenced in early planning) was shut down in August 2025, so we replaced it with a **stateless 24-hour HS256 scoped QR JWT URL** (`https://portal.healthsync.app/patient/{id}?token=...`). We also added a **7th server database table (`otp_verifications`)** and **5 new columns on `patients`** (`pin_hash`, `blood_group`, `chronic_conditions`, `current_medications`, `allergies`) to support native Android SIM OTP + 4-digit PIN authentication and richer medical profiles.
- **In Sprint 2**, we added `lab_name` and `report_type` columns to `lab_reports` and tightened the OpenCV legibility gate (`>= 500x500`, Laplacian variance `>= 85.0`) ahead of CLAHE contrast enhancement and affine deskewing.
- **In Sprint 3**, we added 6 clinical unit conversion rules (`mmol/L`, `g/L`, `umol/L`) and gender-adjusted reference overrides for Hemoglobin and Creatinine inside `triage_service.py`, paired with interactive Flutter `fl_chart` longitudinal graphs.
- **In Sprint 4**, we formally eliminated the Phase II `React / Flutter Web` ambiguity by locking the Doctor Web Portal to **React 18 + Vite 6** (`doctor_portal/`), and serialized a 15-feature, 7-specialty scikit-learn `DecisionTreeClassifier` (`triage_tree.pkl`) with deterministic fallback and mandatory `NFR-C-02` disclaimers.
- **In Sprint 5–6**, we added a client-side embedded **Mobile SQLite Cache (`cached_reports`, `cached_biomarkers`)** strictly pruned to the 10 most recent verified reports with logout wipe (`ApiClient.clearAuth()`), built `HealthSync_Mobile.apk`, and authored `002_reconciled_schema.sql` to synchronize PostgreSQL DDL with `models.py`.

| Sprint | Features Designed | Improvements |
|---|---|---|
| **Sprint 0** | 3-tier layered architecture, 6-table PostgreSQL ERD, 42 medical reference standards, 55 synthetic lab reports. | Added dual SQLite/PostgreSQL SQLAlchemy 2.0 engine (`connection.py`) for zero-friction local dev and Supabase production parity. |
| **Sprint 1** | Firebase Auth, JWT sessions, user profiles, QR linking. | Replaced deprecated Firebase Dynamic Links with 24-hour stateless scoped QR JWT; added `otp_verifications` (7th table), 4-digit PBKDF2-SHA256 PIN (`pin_hash`), Android `SmsManager` channel, and 4 medical profile columns on `patients`. |
| **Sprint 2** | Camera capture, OpenCV preprocessing, PaddleOCR parser, HITL verification UI. | Added OpenCV Laplacian blur gate (`>= 85.0`), CLAHE/deskew, `lab_name` & `report_type` columns on `lab_reports`, and transactional rollback safety on `PUT /api/reports/{id}/verify`. |
| **Sprint 3** | Reference lookup, abnormal flagging, longitudinal trends, plain-language delta summary. | Implemented 6 unit conversions and gender-stratified Hemoglobin/Creatinine ranges; added interactive `fl_chart` normal reference bands and monthly chronological `HealthTimelineScreen`. |
| **Sprint 4** | AI specialty triage, 30-day redundancy detection, Doctor Web Portal. | Locked portal stack to React 18 + Vite 6 (removing Flutter Web); trained & serialized `triage_tree.pkl` (`96.08%` 5-fold CV); enforced UUID-only routes (`NFR-S-04`) removing PII name slugs. |
| **Sprint 5 & 6** | Clinical recommendations, FCM push alerts, privacy erasure, offline cache, E2E QA. | Implemented 2-table mobile SQLite cache (`LIMIT 10`) with 15s `NetworkService` probe, graceful FCM simulation mode, `002_reconciled_schema.sql` migration DDL, and unified `run_all.bat`/`.sh` launchers. |

#### Reconciled PostgreSQL 15+ Schema Migration (`002_reconciled_schema.sql`)

```sql
-- Reconciles 001_initial_schema.sql with backend/database/models.py (as of 2026-12-02)
ALTER TABLE patients
    ADD COLUMN IF NOT EXISTS pin_hash VARCHAR(255) NULL,
    ADD COLUMN IF NOT EXISTS blood_group VARCHAR(10) NULL DEFAULT 'O+',
    ADD COLUMN IF NOT EXISTS chronic_conditions TEXT NULL DEFAULT 'None reported',
    ADD COLUMN IF NOT EXISTS current_medications TEXT NULL DEFAULT 'None reported',
    ADD COLUMN IF NOT EXISTS allergies TEXT NULL DEFAULT 'No known allergies';

CREATE INDEX IF NOT EXISTS idx_patients_contact_number ON patients(contact_number);

ALTER TABLE lab_reports
    ADD COLUMN IF NOT EXISTS lab_name VARCHAR(120) NULL DEFAULT 'Diagnostic Laboratory',
    ADD COLUMN IF NOT EXISTS report_type VARCHAR(80) NULL DEFAULT 'Blood Test';

CREATE TABLE IF NOT EXISTS otp_verifications (
    phone_number VARCHAR(30) PRIMARY KEY,
    otp_code VARCHAR(10) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    verified VARCHAR(10) NOT NULL DEFAULT 'false',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);
```

#### Updated Architecture, ERD & HITL Data Flow Diagrams

![Figure 2.1: Reconciled Three-Tier System Architecture](diagrams_phase3/fig2_1_architecture.png)
*Figure 2.1: Reconciled HealthSync Three-Tier System Architecture (Flutter Mobile + React 18/Vite Portal + FastAPI Core + Dual SQLite/PostgreSQL)*

![Figure 2.2: Reconciled Entity-Relationship Diagram](diagrams_phase3/fig2_2_erd.png)
*Figure 2.2: Reconciled Entity-Relationship Diagram — 7 Active Server Tables (`models.py`) + 2 Mobile SQLite Offline Cache Tables*

![Figure 2.3: Level 0 Context DFD](diagrams_phase3/fig2_4_dfd_l0.png)
*Figure 2.3: Level 0 Context Data Flow Diagram*

![Figure 2.4: Level 1 HITL-Compliant DFD](diagrams_phase3/fig2_5_dfd_l1.png)
*Figure 2.4: Level 1 HITL-Compliant Data Flow Diagram (Process 3.0 gates all writes to D3 Verified Biomarkers)*

---

## 3. UML Diagrams (Updated)

### Use Case Diagram

The updated Use Case Diagram establishes a single **HealthSync Platform Boundary**, models **true external actors only** (`Patient`, `Physician`, `Firebase Auth & FCM`, and `Android SIM SmsManager`—removing internal OCR, ML, and database subsystems that were incorrectly depicted as actors in Phase II), clearly separates `<<include>>` and `<<extend>>` relationships, and excludes the deferred caregiver multi-profile scope.

![Figure 3.1: HealthSync Updated Use Case Diagram](diagrams_phase3/fig3_1_use_case.png)
*Figure 3.1: HealthSync Updated Use Case Diagram*

### Class Diagram

The updated Class Diagram represents the actual **code-level skeleton** extracted directly from `backend/database/models.py` (7 persistent SQLAlchemy ORM entities), FastAPI application services (`AuthSecurityService`, `ImagePreprocessor & OCRService`, `TriageService & DecisionTree`, `TrendService`, `NotificationService`), and the Flutter offline persistence manager (`SQLiteManager`), displaying typed attributes, methods, associations, and multiplicities.

![Figure 3.2: HealthSync Updated Code-Level Class Diagram](diagrams_phase3/fig3_2_class_diagram.png)
*Figure 3.2: HealthSync Updated Code-Level Class Diagram*

| Phase II Conceptual Class | Implemented Code Artifact (`models.py` / Services) | Alignment Notes |
|---|---|---|
| `Diagnostic Report` | `LabReport` (`lab_reports`) | Added `lab_name` and `report_type`. |
| `Biomarker Result` | `BiomarkerRecord` (`biomarker_records`) | Persisted strictly post-HITL confirmation (`confirm=true`). |
| `Medical Reference Standard` | `MedicalReference` (`medical_references`) | 42 seeded Pakistani diagnostic biomarkers. |
| `Risk Alert`, `Health Trend`, `Patient.age` | Derived Pydantic DTOs & `_calculate_age()` | Computed dynamically at query time; not persisted tables. |
| *(Added in Phase III)* | `OtpVerification` (`otp_verifications`) | 7th persistent server table for 5-min TTL SIM OTP codes. |

### Supporting Behavioral Diagrams (HITL Sequence & Activity Flows)

![Figure 3.3: Updated Sequence Diagram — Upload, Quality Gate, OCR & HITL Commit](diagrams_phase3/fig3_3_sequence_hitl.png)
*Figure 3.3: Updated Sequence Diagram — Report Upload, OpenCV Quality Gate, OCR, HITL Verification & SQLite Caching*

![Figure 3.4: Updated Activity Diagram — HITL Verification & Risk Recalculation](diagrams_phase3/fig3_4_activity.png)
*Figure 3.4: Updated Activity Diagram — HITL Edit Loop, Server-Side Risk Recalculation & Transactional Commit*

---

## 4. Active Execution: Sprint 3 & 4

### 4.1 Planned sprint Overview:

- **Sprint 3 Goal:** Deliver medical reference unit normalization, gender-adjusted abnormal risk flagging, interactive longitudinal biomarker trend visualization (`fl_chart`), plain-language delta summaries (`US-08`–`US-10`), and close backend threshold/RBAC integration gaps (`DEF-01`, `DEF-02`, `REM-03`).
- **Sprint 4 Goal:** Deliver the serialized Decision Tree AI specialty triage classifier (`triage_tree.pkl`), 30-day duplicate/redundant test detection, React 18 + Vite Doctor Web Portal (`< 5.0s` 1-page clinical summary), recommendation workflow, and execute end-to-end validation & hardening (`DEF-03`, `DEF-04`, `TC-11`, multi-member PRs).
- **Duration:** Baseline planned windows were **July 2026** (Sprint 3, 2 weeks) and **July–August 2026** (Sprint 4, 2 weeks). Functional implementation across Sprints 3–6 was completed in code by **01 December 2026** (`commit 0a2a776`); active **December 2026** closure focuses on closing the 4 audited defects (`DEF-01`–`DEF-04`), RBAC wiring, live PaddleOCR CER benchmarking, and final UAT.
- **Estimated Story Points:** **18 Story Points** (Sprint 3) + **24 Story Points** (Sprint 4) = **42 Story Points** *(plus 11 SP Sprint 5 and 10 SP Sprint 6 QA/deployment reconciled in Chapter 6)*.

| Sprint | Focus Area/objective | Feature Description | Duration | Estimated Story Points |
|---|---|---|---|---:|
| **Sprint 03** | Medical Reference Normalization, Risk Flagging & Longitudinal Trends (`EP-03`) | Normalize 6 biomarker units (`mmol/L`, `g/L`, `umol/L`), compute gender-adjusted risk flags against 42 Pakistani references, render interactive `fl_chart` longitudinal trends (`3M`/`6M`/`1Y`/`all`), chronological health timeline, and plain-language delta summaries (`>= 3` reports); unify `report_router.py` flagging (`DEF-01`) and wire RBAC guards. | Baseline: Jul 2026 (2 weeks) / Hardening: Dec 2026 | 18 |
| **Sprint 04** | AI Specialty Triage, 30-Day Redundancy & Doctor Web Portal (`EP-04`) | Serve serialized Decision Tree classifier (`triage_tree.pkl`, 7 specialties + `NFR-C-02` disclaimer), detect duplicate tests within 30 days, deliver React 18 + Vite Doctor Portal (`DoctorLogin`, `DoctorDashboard`, `< 5.0s` `ClinicalSummary`, `AddRecommendation`), fix `client.js` JWT key (`DEF-03`) and add `/patient/:id` QR redemption route. | Baseline: Jul–Aug 2026 (2 weeks) / Hardening: Dec 2026 | 24 |

### 4.2 User Stories and Product Backlog for Planned Sprints

*(Reconciled from `docs/jira/healthsync_jira_import.csv` plus audited Phase III hardening tasks `REM-01`–`REM-08`.)*

| Backlog ID | Epic | Feature Description | User Story ID | User Story | Priority | Estimated Story Points | Status |
|---|---|---|---|---|---|---:|---|
| **HS-23** | `EP-03` Reference Standards & Trends | Unit normalization (`mmol/L`, `g/L`, `umol/L`) and gender-adjusted risk flagging (`normal`, `low`, `high`, `critical`) | **US-08** | As a patient, I want my extracted biomarker values normalized and flagged against standard Pakistani reference ranges so that abnormal results are clearly highlighted. | High | 5 | Implemented (`triage_service.py` verified; unify with `report_router.py` in `REM-01`) |
| **HS-24** | `EP-03` Reference Standards & Trends | Longitudinal biomarker time-series API (`3M`/`6M`/`1Y`/`all`) and plain-language delta health summary | **US-09**, **US-10** | As a patient, I want to view plain-language summaries and longitudinal time-series trends of my lab values so that I can understand whether my health is improving or deteriorating. | High | 5 | Done & Verified (Sprint 3) |
| **HS-25** | `EP-03` Reference Standards & Trends | Flutter Patient Dashboard, `fl_chart` trend charts with green normal reference band, and chronological timeline | **US-09**, **US-10** | As a patient, I want interactive trend charts and a chronological health timeline on my mobile app so that I can track my biomarkers visually without reading raw tables. | High | 8 | Done — Built in APK (Sprint 3) |
| **HS-30** | `EP-04` AI Triage & Doctor Portal | Decision-Tree specialty triage classifier (`triage_tree.pkl`) across 7 specialties with mandatory `NFR-C-02` disclaimer | **US-11** | As a patient, I want an AI-assisted specialist recommendation accompanied by a clear non-diagnostic disclaimer so that I know which clinical specialty to consult. | High | 8 | Backend Verified (`96.08%` CV); mobile UI hook in `REM-06` |
| **HS-31** | `EP-04` AI Triage & Doctor Portal | 30-day sliding window duplicate/redundant laboratory test detection engine | **US-12** | As a patient, I want an alert when I upload or request a lab test already taken within the last 30 days so that I avoid unnecessary duplicate testing costs. | Medium | 3 | Backend Verified (`TC-08`); UI trigger in `REM-06` |
| **HS-32** | `EP-04` AI Triage & Doctor Portal | React 18 + Vite Doctor Portal: PMDC login and clinical triage dashboard | **US-13** | As a physician, I want to log into a dedicated web portal using my PMDC credentials and see my linked patients so that I can prepare rapidly for consultations. | High | 5 | Built; fix `client.js` `jwt` key (`DEF-03`) & `/patient/:id` QR route (`REM-04`) |
| **HS-33** | `EP-04` AI Triage & Doctor Portal | React 18 + Vite Doctor Portal: 1-page compact clinical summary (`< 5.0s` SLA), abnormal cards, 6M sparklines & print/export | **US-13**, **US-14** | As a physician, I want a 1-page summary showing recent abnormal flags, multi-marker history, and 6-month trends within 5 seconds so that I can evaluate the patient efficiently. | High | 8 | Done & Verified (`41.5 ms` backend SLA) |
| **HS-38 / HS-39** | `EP-05` Recommendations & Sync | Physician clinical recommendation authoring (`POST/GET /api/recommendations`), FCM push alert & cascading account erasure (`NFR-S-02`) | **US-15**, **US-16** | As a physician, I want to publish clinical notes and follow-up dates that notify the patient on their phone, and as a patient I want permanent account deletion on request. | High | 6 | Implemented (`4/4` tests pass; FCM simulated; fix disk unlink `DEF-04` in `REM-05`) |
| **HS-40** | `EP-05` Recommendations & Sync | Mobile embedded SQLite offline cache storing the last 10 verified reports with offline indicator (`NFR-A-01`) | **US-17** | As a patient, I want to access my last 10 verified lab reports without internet connectivity so that I can show my history to a doctor even with poor mobile signal. | High | 5 | Coded in `SQLiteManager`; automated `TC-11` unit test in `REM-07` |
| **REM-01–08** | `EP-06` QA & Hardening | Close `DEF-01` (`report_router.py` `1.4x`), `DEF-02` (`paddlepaddle` + real CER benchmark), wire RBAC guards, fix `DEF-03`/`DEF-04`, automate `TC-11`, merge via multi-member PRs | **QA / NFR** | As a development team, we want all audited defects closed, live PaddleOCR CER benchmarked, RBAC enforced on all routes, and multi-member PRs merged so that the system reaches 100% release readiness. | Critical | 10 *(Sprint 6 QA)* | Active Hardening (Dec 2026) |

### 4.3 Kanban Board / Task Tracking

**Tool & Method Used:** Tasks are structured in a Jira-compatible backlog export (`docs/jira/healthsync_jira_import.csv` and `docs/jira/JIRA_SETUP_GUIDE.md`) tracking **7 Epics (`EP-00`–`EP-06`)** and **50 Issues (`HS-01`–`HS-50`)**, combined with the four standard Kanban states (**To Do**, **In Progress**, **Testing**, **Done**) updated strictly against live automated test results (`2026-12-02`). *(Attach a dated screenshot of the live Jira/Trello board prior to final print.)*

| To Do | In Progress | Testing | Done |
|---|---|---|---|
| • `REM-02`: Install `paddlepaddle`, fix `ocr_service.py:58` (`show_log`) & benchmark live CER on 55 PNGs (`DEF-02`)<br>• `REM-03`: Wire `Depends(get_current_user)` / `require_role` onto non-auth routers<br>• `REM-04`: Fix `doctor_portal/src/api/client.js` (`role: "doctor"`, `jwt`) & add `/patient/:id` QR route (`DEF-03`)<br>• `REM-05`: Fix `account_router.py:50` disk file unlink (`DEF-04`) & commit `002_reconciled_schema.sql`<br>• `REM-06`: Wire Flutter/React UI triggers for `/api/redundancy/check` & mobile `/api/triage`<br>• `REM-07`: Add automated `sqflite_common_ffi` Dart unit test for `TC-11`<br>• `REM-08`: Merge fixes via individual feature branches & reviewed GitHub PRs by all 3 members | • `REM-01`: Unify critical threshold in `report_router.py:186` with `triage_service.evaluate_risk_flag()` (`DEF-01`)<br>• `HS-47`: Final Phase III SDS verification, live app screenshots & supervisor UAT sign-off | • `HS-45`: Automated 28-test backend pytest & E2E suite (**27/28 passing**, 1 failure `DEF-01`)<br>• `TC-11`: Mobile SQLite offline 10-report cache verification (smoke test passes; automated offline test pending) | • `EP-00` (`MOD-00`): 7-table SQLAlchemy ORM, 42 Pakistani references, 55 synthetic PDFs/PNGs<br>• `EP-01` (`MOD-01`): Auth/JWT/SIM OTP/PIN/24h Scoped QR (`10/10` auth tests pass)<br>• `EP-02` (`MOD-02`, `MOD-03`): OpenCV blur gate (`TC-04`), CLAHE/deskew, HITL no-auto-commit & `OcrVerifyScreen`<br>• `EP-03` (`MOD-04`, `MOD-05`): Unit normalizer, trends API, Flutter `fl_chart` trends & timeline (`6/6` triage/trend tests pass)<br>• `EP-04` (`MOD-06`, `MOD-07`, `MOD-08`): `triage_tree.pkl` (`96.08%` CV), redundancy API, React Doctor Portal production build (`4.03s`)<br>• `EP-05` (`MOD-09`, `MOD-10`, `MOD-11`): Recommendations, FCM simulation (`4/4` tests pass), `SQLiteManager`<br>• `HS-46`: `HealthSync_Mobile.apk` (`57.0 MB`) & `run_all.bat`/`.sh` scripts |

---

## 5. Unit and Integration Testing

### 5.1 Overview

All unit, integration, and end-to-end test results reported below were **executed live on 02 December 2026** against repository commit `0a2a776` (`Windows win32`, Python `3.12.10`, `pytest 9.1.1`, local SQLite `backend/healthsync.db`, Flutter SDK, and Node/Vite `6.4.3`).

- **Unit Level:** Backend modules were tested using `pytest 9.1.1` with FastAPI `TestClient` across four dedicated unit/module test files (`test_auth.py`: 10 tests, all passing; `test_ocr_pipeline.py`: 7 tests, 6 passing and 1 failing; `test_triage_engine.py`: 6 tests, all passing; `test_doctor_workflow.py`: 4 tests, all passing). The Flutter mobile app passed its `flutter_test` smoke check (`1/1` in `4s`), and the React Doctor Web Portal passed its Vite `6.4.3` production build (`93` modules in `4.03s`).
- **Integration Sequence:** Modules were integrated sequentially across sprints: (1) Auth + JWT/RBAC + SQLAlchemy DB (`test_auth.py`, Sprint 1); (2) OpenCV Quality Gate + Report Upload + OCR + HITL Verify (`test_ocr_pipeline.py`, Sprint 2); (3) Medical Reference Lookup + Unit Normalization + Decision Tree Triage + 30-Day Redundancy + Trends (`test_triage_engine.py`, Sprints 3–4); (4) Doctor 1-Page Clinical Summary + Recommendations + FCM + Account Cascade Purge (`test_doctor_workflow.py`, Sprint 5); and (5) Full 7-Step Patient-to-Doctor Clinical Lifecycle (`test_e2e_flow.py`, Sprint 6).
- **Integration Result:** **27 of 28 automated backend tests passed (`96.4%`, `146.91s`)**, including the full 7-step end-to-end lifecycle (`test_e2e_flow.py`) and the `< 5.0s` clinical summary SLA (`41.5 ms` backend / `135 ms` wall-clock). **1 test failed (`TC-06` — `test_tc06_verify_and_commit_endpoint`)** due to `DEF-01`: `report_router.py:186` flags `val > max_v * 1.4` (`HbA1c 7.9 > 7.84 -> 'critical'`), conflicting with `triage_service.py:120` (`max_v * 1.50 = 8.4 -> 'high'`). Additionally, live inspection disclosed `DEF-02` (PaddleOCR `3.x` raises `Unknown argument: show_log` with missing `paddlepaddle`, routing `TC-05` to the heuristic fallback parser), `DEF-03` (`client.js` reads `access_token` instead of `jwt`), `DEF-04` (`account_router.py` disk unlink path), and unautomated `TC-11` mobile offline tests.

#### Unit Testing Summary

| Module / Unit | Framework | Test Cases Run | Pass / Fail | Notes |
|---|---|---:|:---:|---|
| **Auth, JWT, RBAC & SIM OTP/PIN** (`test_auth.py`) | `pytest 9.1.1` + FastAPI `TestClient` | 10 | **10 Pass / 0 Fail** | Covers `/health`, `TC-01` reg, `TC-02` duplicate (`409`), doctor PMDC reg/dup, email login, refresh token, `US-04` 24h QR token, `TC-03` `401` guard, and full SIM OTP → Profile → 4-digit PIN login. |
| **OpenCV Quality Gate, OCR & HITL** (`test_ocr_pipeline.py`) | `pytest 9.1.1` + OpenCV + `TestClient` | 7 | **6 Pass / 1 Fail** | `TC-04` blur gate, CLAHE/deskew, `TC-05` extraction *(via heuristic fallback — `DEF-02`)*, HITL no-auto-commit, and `confirm=false` rejection passed. **FAIL (`DEF-01`):** `test_tc06_verify_and_commit_endpoint` (`'critical' != 'high'`). |
| **Unit Norm, Risk Flags, Triage & Redundancy** (`test_triage_engine.py`) | `pytest 9.1.1` + `scikit-learn` + `TestClient` | 6 | **6 Pass / 0 Fail** | Unit conversion (`mmol/L`, `g/L`), gender-adjusted Hb flags, `TC-07` Nephrology & Endocrinology triage + disclaimer (`96.08% ± 2.77%` 5-fold CV on 255 synthetic rule vectors), `TC-08` 30-day redundancy, trends & delta summary. |
| **Doctor Summary, Recs, FCM & Erasure** (`test_doctor_workflow.py`) | `pytest 9.1.1` + `TestClient` | 4 | **4 Pass / 0 Fail** | `TC-09` summary SLA **`41.5 ms`** backend (`< 5000 ms`), recommendations create/list, `TC-10` FCM simulation mode, `DELETE /api/account/{id}` SQL cascade *(disk path bug `DEF-04` logged)*. |
| **Full 7-Step E2E Clinical Lifecycle** (`test_e2e_flow.py`) | `pytest 9.1.1` + `TestClient` | 1 | **1 Pass / 0 Fail** | Sequential patient reg → upload → HITL verify → trends → 24h QR → doctor summary → recommendation & history. |
| **Flutter Mobile App** (`mobile_app/test/widget_test.dart`) | `flutter_test` | 1 | **1 Pass / 0 Fail** | App initialization smoke test passed (`4s`). Automated `TC-11` SQLite offline cache test pending (`REM-07`). |
| **React Doctor Web Portal** (`doctor_portal`) | `Vite 6.4.3` (`npm run build`) | 1 build check | **Pass** | Production bundle built cleanly (`93` modules, `258.04 kB` JS in `4.03s`). No automated Jest/Vitest component tests yet. |

#### Integration Testing Summary

| Modules Integrated | Sprint | Test Scenario | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| **Auth + DB + JWT + RBAC** (`TC-01`–`TC-03`, `US-04`) | Sprint 1 | Register patient/doctor, reject duplicate email/PMDC (`409`), refresh JWT, reject invalid token on `/api/auth/me` (`401`), mint 24h scoped QR token. | `201` created, `409` duplicate, `401` unauthorized, `200` QR URL with `portal.healthsync.app`. | All 10 cases in `test_auth.py` returned expected HTTP status codes and valid JWT/QR payloads. | **PASS** |
| **OpenCV Gate + Upload + OCR** (`TC-04`, `TC-05`) | Sprint 2 | Reject Gaussian-blurred scan (`45x45`); accept sharp synthetic PNG; return candidates with `0` rows in `biomarker_records` (`NFR-C-01`). | Blurry rejected (`blur < 85.0`); sharp returns `pending_verification` with `0` committed DB rows. | Quality gate rejected blurry scan; upload persisted `pending` report with `0` committed rows *(caveat: OCR used heuristic fallback — `DEF-02`)*. | **PASS (with OCR caveat)** |
| **Upload + HITL Verify + Reference Recalc** (`TC-06`) | Sprint 2 | Upload scan, edit `HbA1c` to `7.9%`, submit `PUT /api/reports/{id}/verify` (`confirm=true`). | `200 OK`, status=`verified`, 2 records saved, `HbA1c=7.9` flagged `'high'`. | `200 OK`, `HbA1c=7.9` saved, **but flagged `'critical'`** (`7.9 > 5.6 * 1.4 = 7.84`), failing test assertion. | **FAIL (`DEF-01`)** |
| **ML Triage + Trends + 30-Day Redundancy** (`TC-07`, `TC-08`) | Sprints 3–4 | Post high Creatinine/BUN to `/api/triage/{id}`; test CBC redundancy within 10 days; query 3-report HbA1c trend (`6M`) & delta summary. | `Nephrology` (`conf >= 0.80`) + disclaimer; `is_redundant=True` (`10` days); 3 points + delta summary. | Exact expected specialty, disclaimer, redundancy flag (`10` days), 3-point series, and delta summary confirmed. | **PASS** |
| **Doctor Summary + Recs + FCM + Account Purge** (`TC-09`, `TC-10`, `NFR-S-02`) | Sprint 5 | Load 1-page summary (`< 5s`); publish recommendation with mock FCM token; delete patient account and verify cascade. | `< 5000 ms`; `201` + `notification_dispatched=True`; `DELETE` cascades SQL rows (`404` post-delete). | Completed in **`41.5 ms`** backend (`135 ms` wall-clock); simulated FCM dispatched; SQL cascade verified *(disk unlink bug `DEF-04` logged)*. | **PASS (with `DEF-04` note)** |
| **Complete 7-Step Clinical Lifecycle** (`test_e2e_flow.py`) | Sprint 6 | Execute full patient-to-doctor workflow sequentially across all backend routers and ORM tables. | All 7 steps succeed with consistent persistence across patient and physician views. | `test_complete_e2e_patient_doctor_lifecycle` **PASSED** (`1/1`). | **PASS** |
| **Mobile SQLite Offline Cache** (`TC-11`) | Sprints 5–6 | Launch Flutter app without internet connectivity and load last 10 verified reports from local SQLite. | Cached reports render cleanly with `isOfflineMode` indicator and zero crash. | Not yet automated in `widget_test.dart`; tracked for automated `sqflite_common_ffi` testing in `REM-07`. | **NOT AUTOMATED** |

#### Logged Defects Register (`2026-12-02` Live Audit)

| Defect ID | Failed Test / Code Location | Root Cause | Recommended Fix | Status |
|---|---|---|---|---|
| **DEF-01** | `test_tc06_verify_and_commit_endpoint` (`report_router.py:186`) | Inline `val > max_v * 1.4` flags `HbA1c=7.9` as `'critical'`, conflicting with `triage_service.py:120` (`1.50x`). | Delegate flagging in `report_router.py:178–191` to `triage_service.evaluate_risk_flag(...)`. | Open (`REM-01`) |
| **DEF-02** | `ocr_service.py:58` (Runtime Warning / Fallback) | `PaddleOCR(..., show_log=False)` fails on `paddleocr 3.x` and `paddlepaddle` is absent in `.venv`. | Install `paddlepaddle`, update constructor (`use_textline_orientation=True`), benchmark live CER on 55 PNGs. | Open (`REM-02`) |
| **DEF-03** | `doctor_portal/src/api/client.js:131–136` | Login omits `role: "doctor"` and reads `response.data.access_token` instead of `response.data.jwt`. | Send `role: "doctor"` and read `response.data?.jwt \|\| response.data?.access_token`. | Open (`REM-04`) |
| **DEF-04** | `account_router.py:50` | Checks `os.path.exists('/api/reports/images/<file>')` instead of `UPLOAD_DIR/<file>`. | Resolve `os.path.join(UPLOAD_DIR, os.path.basename(rep.image_url))` before `os.remove(...)`. | Open (`REM-05`) |

#### Observed Backend Pytest Log (`2026-12-02`, Commit `0a2a776`)

```text
platform win32 -- Python 3.12.10, pytest-9.1.1 -- HealthSync_Project\.venv\Scripts\python.exe
collected 28 items
test_auth.py (10/10 PASSED) | test_doctor_workflow.py (4/4 PASSED) | test_e2e_flow.py (1/1 PASSED)
test_triage_engine.py (6/6 PASSED) | test_ocr_pipeline.py (6/7 PASSED, 1 FAILED: test_tc06_verify_and_commit_endpoint)
SUMMARY: 1 failed, 27 passed, 3 warnings in 146.91s
```

### 5.2 Version Control

HealthSync uses **Git and GitHub** (`https://github.com/sufyanilyas06/HealthSync-FYP.git`) for source control. To maintain strict honesty with repository logs: as of **02 December 2026**, the repository contains **1 initial baseline commit** (`0a2a776`, `2026-12-01 23:53:32 +0500`, 243 files, `+31,664` lines) pushed on `main` by `sufyanilyas06`, with zero historical feature branches or commits from Arham Zakir and Umair Ali. For all active Sprint 3/4 hardening and closure work (`REM-01`–`REM-08`), the team is enforcing the standard story-linked GitHub Pull Request workflow below:

**Standard Workflow:** `US-08 / REM-01 Risk Flag Sync -> feature/REM-01-unify-risk-flags -> Commit -> PR-01 -> Review/Test (28/28 pytest) -> Merge to main -> Done`

| Sprint 03 / Phase III Active Hardening | | |
|---|---|---|
| **User Story ID:** `US-08` (`DEF-01` / `REM-01`) | **Backlog ID:** `HS-23` / `REM-01` | **Priority:** Critical |
| **Assignee:** Sufyan Ilyas (`L1S23BSCS0223`) | **Repository:** `sufyanilyas06/HealthSync-FYP` | **Current Baseline Commit:** `0a2a776` (`main`) |

| Activity | What Students Should Do | HealthSync Current Fact & Target Execution Example |
|---|---|---|
| **Repository** | Create one shared project repository | Verified live: `https://github.com/sufyanilyas06/HealthSync-FYP.git` (shared GitHub repository). |
| **Branch** | Create a branch for each user story/feature | **Current gap:** Only `main` exists historically. **Active branches for closure:** `feature/REM-01-unify-risk-flags`, `feature/REM-04-portal-jwt-qr`, `feature/REM-05-purge-sqlite-tc11`. |
| **Commit** | Commit small, meaningful changes | **Current baseline:** 1 bulk initial commit (`0a2a776`). **Next commits:** `fix(report): REM-01 delegate risk flagging to triage_service`, `fix(portal): REM-04 read jwt token and add QR route`. |
| **Pull Request** | Submit completed feature for review | **Current gap:** 0 historical PRs. **Target:** Open peer-reviewed PRs (`PR-01`–`PR-08`) linking `REM-01`–`REM-08` and committing `docs/HealthSync_Phase3_Agile_SDS.docx` + `docs/jira/`. |
| **Review & Test** | Team member reviews and tests the feature | Cross-member review + live `pytest` (`28/28` target), `flutter test`, and `npm run build` checks prior to merge. |
| **Merge** | Merge approved code into `main` | Merge reviewed `PR-01`..`PR-08` -> `main` (without backdating or fabricating historical commits). |
| **Contribution** | Maintain visible work from each member | **Current gap:** `git shortlog` shows 1 contributor (`sufyanilyas06`). **Closure requirement (`REM-08`):** Genuine reviewed commits/PRs from Sufyan Ilyas, Arham Zakir, and Umair Ali before final defence. |

---

## 6. Revised Project Plan

Compared with the Phase I/II baseline schedule (Sprints 0–6 originally planned across May–November 2026), all **13 functional modules (`MOD-00`–`MOD-12`)** covering **105 reconciled story points** (`85` feature SP + `20` setup/QA SP) have been implemented in code (`commit 0a2a776`), with final QA stabilization, defect remediation (`DEF-01`–`DEF-04`), RBAC enforcement, live PaddleOCR CER benchmarking, multi-author PR governance, and UAT scheduled in an active **December 2026** closure sprint.

![Figure 6.1: Revised HealthSync Project Gantt Chart](diagrams_phase3/fig6_1_gantt.png)
*Figure 6.1: Revised Project Gantt Chart — Baseline Execution (May–Nov 2026) vs Active Hardening & Closure (Dec 2026). (Maintain an editable Microsoft Office / Excel Gantt workbook alongside this figure once exact final UAT dates are approved by Dr. Rabia Tehseen.)*

### Updated Project Plan & Execution Sequence

| Sprint / Work Package | Epic | Original Window | Story Points | Current Status (02 Dec 2026) | Remaining Closure Action |
|---|---|---|---:|---|---|
| **Sprint 0** | `EP-00` Architecture & DB Setup | May 2026 | 10 *(Setup)* | **Completed** | Commit `002_reconciled_schema.sql` (`REM-05`). |
| **Sprint 1** | `EP-01` Auth, PIN & 24h QR | June 2026 | 11 *(Feature)* | **Completed (`10/10` tests)** | Wire RBAC guards on non-auth routers (`REM-03`). |
| **Sprint 2** | `EP-02` CV Gate, OCR & HITL | June–July 2026 | 21 *(Feature)* | **Implemented — 2 Defects Open** | Fix `DEF-01` (`report_router.py`) & `DEF-02` (`paddlepaddle` + live CER). |
| **Sprint 3** | `EP-03` Reference & Trends | July 2026 | 18 *(Feature)* | **Completed & Verified (`6/6` tests)** | Maintain parity after `DEF-01` unification. |
| **Sprint 4** | `EP-04` AI Triage & Doctor Portal | July–August 2026 | 24 *(Feature)* | **Implemented — Hardening Open** | Fix `DEF-03` (`client.js`), add `/patient/:id` QR route, wire UI redundancy/triage hooks (`REM-04`, `REM-06`). |
| **Sprint 5** | `EP-05` Recs, FCM & SQLite Cache | August–September 2026 | 11 *(Feature)* | **Implemented (`4/4` tests)** | Fix `DEF-04` disk unlink (`REM-05`) & automate `TC-11` Dart test (`REM-07`). |
| **Sprint 6 / Active Closure** | `EP-06` QA, Hardening & UAT | Sep–Nov 2026 *(Extended Dec 2026)* | 10 *(QA)* | **In Progress (`27/28` pytest, APK & Portal Built)** | Achieve `28/28` pytest, multi-author PRs, live screenshots & supervisor UAT (`REM-08`). |
| **Total** | **7 Epics (`HS-01`–`HS-50`)** | **May–December 2026** | **105 SP** | **13/13 Modules Coded; Hardening Active** | **Target Release Candidate upon `REM-01`–`REM-08` sign-off** |

**Formal Scope Deferrals Requiring Product Owner Sign-Off (`F26`):** (1) Caregiver multi-profile switching (`D01`) is absent from code and deferred beyond MVP; (2) full age-stratified clinical reference tables are deferred (gender adjustment implemented for Hemoglobin and Creatinine); (3) production Firebase cloud credentials and recommendation read receipts are deferred beyond local simulation mode; (4) Supabase cloud hosting follows local LAN hardening.

---

## 7. References

1. HealthSync Group S26CS013. (2026). *FYP Proposal: HealthSync — Intelligent Medical Report Digitization*. Faculty of Information Technology & Computer Science, University of Central Punjab.
2. HealthSync Group S26CS013. (2026). *Software Requirements Specification (SRS), Phase I (v1.0–1.2)*. University of Central Punjab.
3. HealthSync Group S26CS013. (2026). *Software Design Specification (SDS), Phase II* (`docs/healthsync(P2).pdf`). University of Central Punjab.
4. HealthSync Group S26CS013. (2026). *Unified Phase 3 Evidence Package, Audit Closure & Revised Diagrams* (`docs/HealthSync_Phase3_Evidence_Package.md`), audited against repository commit `0a2a776`.
5. University of Central Punjab, Faculty of Information Technology & Computer Science. (2026). *BS(CS/SE/DS/AI) Final Project: Agile Software Design Specification — SDS Phase III Template*.
6. Ajami, S., & Bagheri-Tadi, T. (2013). Barriers for Adopting Electronic Health Records (EHRs) by Physicians. *Acta Informatica Medica*, 21(2), 129–134. Available at: https://pubmed.ncbi.nlm.nih.gov/24058254/
7. Sheikh, J. A., et al. (2025). *(Verify exact article title from PubMed record 41080996 prior to final submission)*. *Asian Bioethics Review*, 17(4), 697–716. Available at: https://pubmed.ncbi.nlm.nih.gov/41080996/
8. Ittefaq, M., & Iqbal, A. (2018). Digitization of the health sector in Pakistan: Challenges and opportunities to online health communication: A case study of MARHAM social and mobile media. *Digital Health*, 4, 2055207618789281. Available at: https://pubmed.ncbi.nlm.nih.gov/30057774/
9. FastAPI. (2026). *FastAPI — Modern, Fast Web Framework for Building APIs with Python*. Available at: https://fastapi.tiangolo.com/
10. Google Flutter Team. (2026). *Flutter UI Toolkit Documentation*. Available at: https://docs.flutter.dev/
11. Meta Open Source & Vite Contributors. (2026). *React 18* (https://react.dev/) and *Vite 6 Build Tool* (https://vite.dev/).
12. PaddlePaddle Contributors. (2026). *PaddleOCR: Awesome Multilingual OCR Toolkits*. Available at: https://github.com/PaddlePaddle/PaddleOCR
13. Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., et al. (2011). Scikit-learn: Machine Learning in Python. *Journal of Machine Learning Research*, 12, 2825–2830. Available at: https://jmlr.org/papers/v12/pedregosa11a.html

---

## Appendix A: Glossary

| Term / Acronym | Definition |
|---|---|
| **AI** | Artificial Intelligence; in HealthSync, provides informational specialty triage and plain-language health summaries subject to `NFR-C-02`. |
| **API** | Application Programming Interface; 27 FastAPI HTTP endpoints connecting the Flutter mobile app and React doctor web portal. |
| **Biomarker** | A measurable biological laboratory indicator (e.g., HbA1c, Hemoglobin, Serum Creatinine) extracted from a diagnostic report. |
| **CER** | Character Error Rate; quantitative metric for evaluating OCR text extraction accuracy (target `< 15%`). |
| **CLAHE** | Contrast Limited Adaptive Histogram Equalization; OpenCV contrast enhancement applied before OCR inference. |
| **DFD** | Data Flow Diagram; graphical representation of data movement across external entities, processes, and data stores. |
| **ERD** | Entity-Relationship Diagram; relational model showing persistent tables, primary/foreign keys, constraints, and cardinalities. |
| **FCM** | Firebase Cloud Messaging; push notification transport for physician recommendation alerts. |
| **HITL** | Human-in-the-Loop; mandatory patient review and confirmation of extracted OCR values prior to clinical database commit (`NFR-C-01`). |
| **JWT** | JSON Web Token; signed HS256 token used for 60-minute access sessions, 7-day refresh tokens, and 24-hour scoped QR links. |
| **OCR** | Optical Character Recognition; converts scanned diagnostic report images into structured candidate biomarker rows. |
| **PHR** | Personal Health Record; patient-controlled longitudinal health record system. |
| **PMDC** | Pakistan Medical & Dental Council; unique physician registration identifier validated during doctor onboarding. |
| **RBAC** | Role-Based Access Control; enforces patient versus physician route authorization boundaries. |
| **SP** | Story Point; relative agile effort estimate (`105 SP` reconciled across Sprints 0–6). |
| **SQLite** | Embedded relational database used for local backend dev (`healthsync.db`) and mobile 10-report offline caching (`sqflite`). |
| **UAT** | User Acceptance Testing; stakeholder validation of end-to-end clinical workflows prior to final sign-off. |
| **UUID** | Universally Unique Identifier; primary key type across HealthSync tables preventing PII exposure in URLs (`NFR-S-04`). |

---

## Appendix B: Sprint and Phase Retrospective Report

**Advisor Name:** Dr. Rabia Tehseen &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; **Signature:** \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_

### Retrospective Overview

This retrospective report records verified sprint achievements, carried-forward defects, honest process observations, and concrete action items based on the **02 December 2026** codebase audit (`commit 0a2a776`). Administrative fields (specific meeting date, rotating facilitator, attendance marks, and signatures) are left explicitly blank for authentic completion from official team meeting logs.

### Retrospective Header

| Field | Details |
|---|---|
| **Team Name / Project Name** | Group S26CS013 — HealthSync |
| **Phase** | Phase 3 (Agile SDS) |
| **Sprint / Cycle Number** | Sprint 1–2 Completed Review & Phase III Hardening Baseline |
| **Date** | *[dd/mm/yyyy — enter actual retrospective meeting date]* |
| **Facilitator** | *[Enter rotating facilitator name (e.g., Sufyan Ilyas / Umair Ali)]* |
| **Attendees** | Arham Zakir; Sufyan Ilyas; Umair Ali *(verify actual attendance)* |
| **Supervisor Present** | *[Yes / No — confirm from actual record]* |

### Sprint Summary: Planned, Achieved, and Carried Forward

| Type | Item / Artefact ID | Description | Status | If Not Achieved, Why |
|---|---|---|---|---|
| **Epic** | `EP-00` | System Architecture, SQLAlchemy ORM, 42 Pakistani references & 55 synthetic reports | Achieved | *(Sync `002_reconciled_schema.sql` tracked in `REM-05`)* |
| **Epic** | `EP-01` | Authentication (JWT, SIM OTP + 4-digit PIN), RBAC & 24h Scoped QR (`US-01`–`US-04`) | Partially Achieved | `10/10` auth tests pass, but RBAC guards are not yet wired onto non-auth routers and web `client.js` reads `access_token` (`DEF-03`). |
| **Epic** | `EP-02` | Camera Capture, OpenCV Blur Gate, PaddleOCR Pipeline & HITL Verify (`US-05`–`US-07`) | Partially Achieved | `6/7` tests pass; `TC-06` fails on `1.4x` vs `1.5x` critical flag rule (`DEF-01`) and PaddleOCR falls back to heuristic engine (`DEF-02`). |
| **User Story** | `US-08`–`US-15` | Unit normalization, trends (`fl_chart`), delta summary, Decision Tree triage (`96.08%` CV), React Doctor Portal (`41.5 ms` SLA), recommendations | Partially Achieved | Backend & portal built and verified; UI hooks for `/api/redundancy/check` & mobile `/api/triage` and `/patient/:id` QR route pending. |
| **User Story** | `US-16`, `US-17` | FCM push notifications & mobile SQLite 10-report offline cache | Partially Achieved | FCM runs in simulation mode without prod credentials; `SQLiteManager` coded, but automated `TC-11` Dart test not yet written. |
| **Architecture / Design** | `002_reconciled_schema.sql` | Reconciled 7-table server + 2-table mobile SQLite schema & finalized React 18/Vite stack | Achieved | |
| **UML Diagram** | Figures `3.1`–`3.4` | Updated Use Case, Code-Level Class, HITL Sequence, Activity, ERD & DFD diagrams | Achieved | |
| **Other** | GitHub PR Trail (`F10`) | Multi-member feature branches and peer-reviewed Pull Requests | Not Achieved | Development was pushed as a single bulk commit (`0a2a776`) by 1 account; multi-member PR workflow scheduled in `REM-08`. |

### Carried Forward to Next Sprint

| Item / Artefact ID | Description | New Target Sprint | Notes |
|---|---|---|---|
| **REM-01** (`DEF-01`) | Delegate `report_router.py:186` risk flagging to `triage_service.evaluate_risk_flag()` | Dec 2026 Hardening | Fixes `test_tc06_verify_and_commit_endpoint` to achieve `28/28` pytest pass. |
| **REM-02** (`DEF-02`) | Install `paddlepaddle`, fix `ocr_service.py:58` constructor & benchmark real CER on 55 PNGs | Dec 2026 Hardening | Replaces heuristic OCR fallback with genuine neural inference benchmark. |
| **REM-03 / REM-04 / REM-05** | Wire RBAC on non-auth routers, fix `client.js` `jwt` key (`DEF-03`), add `/patient/:id` QR route, fix `account_router.py` file unlink (`DEF-04`), commit `002_reconciled_schema.sql` | Dec 2026 Hardening | Closes all security, portal login, and schema-drift findings. |
| **REM-06 / REM-07 / REM-08** | Wire UI redundancy/triage triggers, add automated `TC-11` Dart unit test, merge all fixes via multi-member GitHub PRs & capture dated live screenshots | Dec 2026 Hardening | Establishes authentic multi-author Git evidence and final UAT readiness. |

### Follow-up on Previous Action Items

| # | Action Item (from last retrospective) | Owner | Status | Notes |
|---|---|---|---|---|
| 1 | *[Copy exact action item(s) from Phase II / Sprint 2 retrospective minutes]* | *[Owner]* | *[Done / In Progress / Dropped]* | *Complete from official team records; do not fabricate.* |

### Discussion: Start, Stop, Continue

| Category | Notes |
|---|---|
| **Start doing** | • Start delivering every fix on a dedicated `feature/<id>-<slug>` branch merged via peer-reviewed Pull Requests across all three members.<br>• Start running the full `pytest` and `flutter test` suites before every merge and recording dated runtime benchmarks (live PaddleOCR CER, automated `TC-11`). |
| **Stop doing** | • Stop duplicating business rules across routers and services (such as the `1.4x` vs `1.5x` critical flag rule that caused `DEF-01`).<br>• Stop pushing bulk single-author commits or reporting unverified `100%` pass metrics without checking live automated execution logs. |
| **Continue doing** | • Continue enforcing strict Human-in-the-Loop confirmation (`NFR-C-01`) and mandatory clinical disclaimers (`NFR-C-02`) across API and UI layers.<br>• Continue maintaining automated end-to-end clinical lifecycle tests (`test_e2e_flow.py`) and clear OpenAPI contracts. |

### New Action Items

| # | Action | Owner | Due Date | Linked To | Status |
|---|---|---|---|---|---|
| 1 | Fix `DEF-01` (`report_router.py` -> `triage_service`), install `paddlepaddle` (`DEF-02`), and wire RBAC guards across remaining routers | Sufyan Ilyas | *[Agree with supervisor]* | `REM-01`–`REM-03` | Open |
| 2 | Fix React `client.js` doctor login (`DEF-03`), add `/patient/:id` QR redemption route, and wire UI redundancy/triage hooks | Arham Zakir | *[Agree with supervisor]* | `REM-04`, `REM-06` | Open |
| 3 | Fix `account_router.py` disk unlink (`DEF-04`), commit `002_reconciled_schema.sql`, and add automated `TC-11` SQLite Dart unit test | Umair Ali | *[Agree with supervisor]* | `REM-05`, `REM-07` | Open |
| 4 | Merge all fixes via multi-member PRs, insert Idea Defence & Phase II feedback screenshots, capture live app screenshots & obtain UAT sign-off | All Members | *[Agree with supervisor]* | `REM-08` | Open |

### Metrics Snapshot

| Planned Points | Completed Points | Carried Over | Blockers Logged | Notes |
|---|---|---|---|---|
| **32 SP** *(Sprints 1–2)* / **105 SP** *(Total S0–S6)* | **32 SP** *(S1–S2 coded)* / **13/13 modules implemented** | **8 hardening tasks** (`REM-01`–`REM-08`) | **4 active code defects** (`DEF-01`–`DEF-04`) + RBAC & Git PR gaps | Live `2026-12-02` run: `27/28` pytest pass (`96.4%`), `1/1` Flutter pass, Vite build clean, `41.5 ms` doctor summary SLA. |

---

### Semester wise SDP Meeting Report

*(Rendered in the official UCP Faculty of Information Technology & Computer Science 13-row SDP Meeting Report form in `HealthSync_Phase3_Agile_SDS.docx` with the official UCP PCIT crest logo, Group ID `S26CS013`, all 3 student registration numbers, Advisor `Dr. Rabia Tehseen`, and blank meeting rows ready for real meeting dates and signatures.)*
