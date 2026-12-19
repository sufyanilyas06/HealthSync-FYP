# HealthSync FYP — Unified Phase 3 Evidence Package, Audit Closure & Revised Diagrams

**Package Date:** 2 December 2026  
**Project / Group:** HealthSync — Group `S26CS013`  
**Product Owner:** Dr. Rabia Tehseen  
**Team Members (from repo metadata):** Sufyan Ilyas, Arham Zakir, Umair Ali  
**Audited Repository Baseline:** Commit `0a2a776` (`2026-12-01 23:53:32 +0500`, branch `main`, remote `https://github.com/sufyanilyas06/HealthSync-FYP.git`)  
**Purpose:** Single consolidated, evidence-grounded technical package closing all codebase-verifiable items from the **HealthSync FYP Documentation Audit** (Stages `R1`–`R4`, findings `D01`–`D12`, `PO-01`–`PO-04`, and missing-information items `F05`, `F10`–`F22`, `F25`–`F27`), while explicitly separating **verified repository facts**, **code defects/gaps discovered**, and **items still requiring team or supervisor input**.

---

## Executive Summary

### Verified Repository Inventory (as of 2 December 2026)

| Component | Verified Location | Build / Runtime Verification Status |
|---|---|---|
| **Backend API & AI/ML** | `HealthSync_Project/backend/` (FastAPI, Python `3.12.10`, SQLAlchemy 2.0, 5 routers, 5 services, 7 ORM models, 22 HTTP routes) | Pytest `9.1.1` executed live: **27 PASSED, 1 FAILED** (28 total tests, `146.91s`). |
| **Database (Local Dev)** | `HealthSync_Project/backend/healthsync.db` (SQLite) + `001_initial_schema.sql` (PostgreSQL DDL) | 7 active tables (`patients`: 26, `doctors`: 10, `medical_references`: 42, `lab_reports`: 13, `biomarker_records`: 34, `clinical_recommendations`: 2, `otp_verifications`: 2). |
| **Synthetic Dataset** | `HealthSync_Project/backend/data_generator/output_reports/` | **110 files verified** (55 PDFs + 55 PNGs across 5 Pakistani lab templates). |
| **Doctor Web Portal** | `HealthSync_Project/doctor_portal/` (React `18.3.1`, Vite `6.4.3`, React Router `6.28.0`, Axios `1.7.9`) | `npm run build` succeeded cleanly in `4.03s` (`93` modules, `258.04 kB` JS bundle). |
| **Patient Mobile App** | `HealthSync_Project/mobile_app/` (Flutter, Dart SDK `>=3.2.0 <4.0.0`, 16 screens, 3 widgets, local SQLite cache) | `flutter test` passed **1/1** (`App initialization smoke test`, `4s`). Built APK verified: `HealthSync_Mobile.apk` (`56,996,508` bytes, modified `2026-11-18 16:04:26`). |
| **Project Backlog Export** | `HealthSync_Project/docs/jira/healthsync_jira_import.csv` (untracked in git) | 7 Epics (`EP-00`–`EP-06`), 50 Issues (`HS-01`–`HS-50`), summing to **105 story points**. |

### Critical Honest Disclosures (Preventing Unsupported Claims in Phase 3)

1. **PaddleOCR Runtime Is Currently Falling Back to a Heuristic Engine (`F14`, `F22`):** In the active Python `3.12.10` virtual environment, `paddleocr` is installed (`3.x`) while `paddle` (`paddlepaddle`) is **not installed** (`False`). Calling `PaddleOCR(use_angle_cls=True, lang='en', show_log=False)` fails with `Unknown argument: show_log`, so `get_ocr_engine()` returns `False` and routes every call to `parse_image_with_heuristic_engine()` (which returns hardcoded values for synthetic demo filenames). The `CER = 0.00%` figure in `MODULES_STATE.md` and Jira CSV is **not** a live PaddleOCR neural-inference benchmark and must not be reported as one until PaddlePaddle is installed and evaluated on real/rendered images.
2. **1 Live Backend Test Currently Fails (`F20`, `D06`):** `test_tc06_verify_and_commit_endpoint` failed with `AssertionError: assert 'critical' == 'high'` because `report_router.py:186` flags `val > max_v * 1.4` as `critical` (`HbA1c = 7.9 > 5.6 * 1.4 = 7.84`), whereas `triage_service.py:120` uses `max_v * 1.50` (`8.4`) and the test expects `'high'`.
3. **RBAC Enforcement Is Incomplete Across Routers (`D04`, `F12`):** `app/auth/rbac.py` is implemented and enforced on `GET /api/auth/me` and `GET /api/patients/{id}/qr`, but `report_router.py`, `triage_router.py`, `doctor_router.py`, `account_router.py`, `PUT /api/auth/profile/{patient_id}`, and `POST /api/auth/set-pin` do **not** currently declare `Depends(get_current_user)` or `Depends(require_role(...))`.
4. **DDL-vs-ORM Drift (`PO-02`, `D06`, `F13`):** `001_initial_schema.sql` only defines the original 6 tables, whereas `backend/database/models.py` and `connection.py` define **7 tables** (adding `otp_verifications`) plus **7 additional columns** (`patients.pin_hash`, `blood_group`, `chronic_conditions`, `current_medications`, `allergies`; `lab_reports.lab_name`, `report_type`).
5. **Doctor Portal Login & QR Route Mismatch (`D04`, `D08`, `F12`):** `doctor_portal/src/api/client.js` posts `{email, password}` without `role: "doctor"` and reads `response.data.access_token`, whereas the backend returns `jwt` (causing login to fall back to a simulated mock token). Additionally, `App.jsx` has no `/patient/:id` route to redeem the QR URL (`https://portal.healthsync.app/patient/{id}?token=...`).
6. **Single-Commit Git History (`F10`, §5.2):** The repository currently contains **1 single commit** (`0a2a776`) by a single author (`sufyanilyas06`) on `main`, with no feature branches, pull requests, or commits from Arham Zakir or Umair Ali.
7. **Story-Point Accounting Mismatch (`D10`):** P1's 17 stories sum to **85** (not 86); `MODULES_STATE.md` header claims **96 pts** while its table sums to **105 pts** (`10+11+21+18+24+11+10`); `healthsync_jira_import.csv` sums to **105 pts**.

---

## Part 1 — Feature-by-Feature Implementation Status & Requirements Traceability (`F05`, `D.3`, `D11`)

### 1.1 User Stories Traceability Matrix (US-01 to US-17)

| Story ID | Feature Summary | Backend Code / Route | DB Tables | Client UI (`mobile_app` / `doctor_portal`) | Automated Test Coverage | Verified Status |
|---|---|---|---|---|---|---|
| **US-01** | Patient registration & login | `auth_router.py`: `POST /api/auth/register`, `/api/auth/login`, `/api/auth/send-otp`, `/api/auth/verify-otp`, `/api/auth/complete-profile`, `/api/auth/pin-login` | `patients`, `otp_verifications` | Mobile: `OnboardingScreen`, `LoginScreen`, `OtpScreen`, `CompleteProfileScreen`, `PinSetupScreen`, `PinLockScreen` | `test_auth.py` (TC-01, TC-02, direct login, SIM OTP + PIN) — **PASSED** | **Implemented & Verified** (SIM OTP + PIN + email/Firebase dev fallback; Firebase production cert not present) |
| **US-02** | Physician registration (PMDC) & login | `auth_router.py`: `POST /api/auth/register` (`role="doctor"`), `POST /api/auth/login` | `doctors` | Web: `DoctorLogin.jsx`, `client.js` | `test_auth.py` (`test_doctor_registration_success`, `test_doctor_duplicate_pmdc_rejected`) — **PASSED** | **Partially Implemented** (Backend verified; Web `client.js` reads `access_token` instead of `jwt` and falls back to mock session) |
| **US-03** | Session management, JWT expiry & refresh | `security.py` (60-min access JWT, 7-day refresh JWT), `auth_router.py`: `POST /api/auth/refresh`, `rbac.py` | — (stateless JWT) | Mobile: `ApiClient` Dio 401 interceptor refreshes via `/api/auth/refresh` | `test_auth.py` (`test_token_refresh`, `test_tc03_unauthorized_access_protection`) — **PASSED** | **Implemented & Verified** (Token refresh implemented in client & backend; RBAC guard not yet applied to all non-auth routers) |
| **US-04** | Scoped QR code patient-doctor linking | `auth_router.py`: `GET /api/patients/{id}/qr`, `security.py`: `create_scoped_qr_token` (24h HS256 JWT) | `patients` | Mobile: `QrShareScreen` (`qr_flutter`). Web: **No QR scanner or `/patient/:id?token=` route yet** | `test_auth.py` (`test_tc04_qr_token_generation_and_security`), `test_e2e_flow.py` — **PASSED** | **Partially Implemented** (Mobile QR generation & backend 24h scoped JWT work; Firebase Dynamic Links removed; web portal redemption/scanner pending) |
| **US-05** | Lab report image capture & legibility gate | `image_preprocessor.py`: `check_image_legibility` (Laplacian variance `>= 85.0`, min `500x500`), CLAHE, deskew | — | Mobile: `UploadSourceScreen`, `CameraScanScreen` (`camera`, `image_picker`) | `test_ocr_pipeline.py` (`test_clarity_gate_passes_sharp_report`, `test_tc04_clarity_gate_rejects_blurry_report`, `test_image_preprocessing_filters`) — **PASSED** | **Implemented & Verified** (OpenCV quality gate verified live) |
| **US-06** | OCR extraction of biomarkers | `report_router.py`: `POST /api/reports/upload`; `ocr_service.py`: `extract_biomarkers_from_image`, `parse_tabular_ocr_boxes` | `lab_reports` (`pending`) | Mobile: `CameraScanScreen` → `ApiClient.uploadReportImage` → `OcrVerifyScreen` | `test_ocr_pipeline.py` (`test_tc05_candidate_biomarker_extraction_and_cer`, `test_upload_endpoint_hitl_no_auto_commit`) — **PASSED (via fallback)** | **Partially Implemented / Fallback Active** (Pipeline & tabular parser coded, but live `PaddleOCR` fails with `Unknown argument: show_log` and missing `paddle`, falling back to `parse_image_with_heuristic_engine`) |
| **US-07** | Human-in-the-Loop (HITL) verification & edit (`NFR-C-01`) | `report_router.py`: `PUT /api/reports/{id}/verify` (requires `confirm=true`, transactional insert + risk recalc) | `lab_reports` (`verified`), `biomarker_records` | Mobile: `OcrVerifyScreen` (editable fields + low-conf highlight), `UploadSuccessScreen` | `test_ocr_pipeline.py`: `test_verify_without_confirm_rejected` (**PASSED**), `test_tc06_verify_and_commit_endpoint` (**FAILED** on `1.4x` critical threshold) | **Implemented — 1 Active Defect** (HITL guard enforced; `1.4x` vs `1.5x` critical flag rule causes `TC-06` failure on HbA1c `7.9%`) |
| **US-08** | Unit normalization & risk flagging (`PB-09`) | `triage_service.py`: `normalize_biomarker_unit`, `evaluate_risk_flag` (gender-adjusted Hb/Creatinine); `seed_references.py` (42 markers) | `medical_references`, `biomarker_records` | Mobile: badges in `OcrVerifyScreen`, `PatientDashboardScreen` | `test_triage_engine.py` (`test_unit_normalization`, `test_gender_adjusted_risk_flag_evaluation`) — **PASSED** | **Partially Implemented** (Unit normalizer & gender adjustments work in `triage_service.py`, but `verify_and_commit_report` does not call `normalize_biomarker_unit` or gender/age adjustments; age adjustment not implemented) |
| **US-09** | Longitudinal biomarker trend graphs | `triage_router.py`: `GET /api/biomarkers/{patientId}/trends`; `trend_service.py`: `get_biomarker_time_series` (`3M`/`6M`/`1Y`/`all`) | `lab_reports`, `biomarker_records`, `medical_references` | Mobile: `HealthTrendsScreen` (`fl_chart`), `HealthTimelineScreen`, `PatientDashboardScreen` sparklines | `test_triage_engine.py` (`test_longitudinal_trend_time_series_and_summary`), `test_e2e_flow.py` — **PASSED** | **Implemented & Verified** (Mobile Trends screen fetches aggregated `/dashboard` series; `/trends` API tested via pytest) |
| **US-10** | Plain-language delta health summary | `triage_router.py`: `GET /api/summary/{patientId}`; `trend_service.py`: `generate_patient_delta_summary` (`>= 3` reports) | `lab_reports`, `biomarker_records` | Mobile: AI Summary card in `PatientDashboardScreen`. Web: `ClinicalSummary.jsx` | `test_triage_engine.py`, `test_doctor_workflow.py`, `test_e2e_flow.py` — **PASSED** | **Implemented & Verified** |
| **US-11** | AI specialist triage with disclaimer (`NFR-C-02`) | `triage_router.py`: `POST /api/triage/{patientId}`; `triage_model.py` (`triage_tree.pkl` + fallback) | `lab_reports`, `biomarker_records` | Web: `ClinicalSummary.jsx` disclaimer banner. Mobile: disclaimer shown; `/api/triage` not directly called from mobile Dart code | `test_triage_engine.py` (`test_tc07_triage_decision_tree_nephrology_suggestion`, `test_triage_endocrinology_suggestion`) — **PASSED** | **Implemented (Backend Verified)** (Decision Tree trained on 255 synthetic rule vectors; mobile UI does not yet call `POST /api/triage/{id}` directly) |
| **US-12** | 30-day duplicate/redundant test warning | `triage_router.py`: `POST /api/redundancy/check`; `triage_service.py`: `check_redundant_testing` | `lab_reports`, `biomarker_records` | Mobile/Web: **No client UI call to `/api/redundancy/check` found in Dart or React** | `test_triage_engine.py` (`test_tc08_30_day_redundancy_alert`) — **PASSED** | **Partially Implemented** (Backend API implemented & tested; UI trigger on upload/request not yet wired) |
| **US-13** | Doctor 1-page clinical dashboard (`NFR-P-03`) | `doctor_router.py`: `GET /api/doctor/patients`, `GET /api/doctor/patients/{id}/summary` | `patients`, `lab_reports`, `biomarker_records` | Web: `DoctorDashboard.jsx`, `ClinicalSummary.jsx` | `test_doctor_workflow.py` (`test_clinical_summary_generation_and_sla`: `41.5ms` backend / `135ms` wall-clock < `5000ms`), `test_e2e_flow.py` — **PASSED** | **Implemented & Verified** (Note: `ClinicalSummary` falls back to mock Fatima Khan data if API unreachable; `last_visit_date` not stored—uses `upload_date` / `linked_since`) |
| **US-14** | Physician multi-marker review & history | `doctor_router.py`: `GET /api/doctor/patients/{id}/summary` (top 5 reports, up to 8 abnormal flags) | `lab_reports`, `biomarker_records` | Web: `ClinicalSummary.jsx` (abnormal cards, sparklines, reports table, print/export) | `test_doctor_workflow.py`, `test_e2e_flow.py` — **PASSED** | **Implemented & Verified** |
| **US-15** | Doctor clinical recommendations | `doctor_router.py`: `POST /api/recommendations`, `GET /api/recommendations/{patientId}` | `clinical_recommendations`, `doctors`, `patients` | Web: `AddRecommendation.jsx`. Mobile: `DoctorRecommendationsScreen` | `test_doctor_workflow.py`, `test_e2e_flow.py` — **PASSED** | **Implemented & Verified** (Note: `urgency_level` accepted in POST schema but not persisted as a DB column; no edit/delete recommendation endpoint) |
| **US-16** | Push notifications & recommendation sync | `notification_service.py`: `send_recommendation_alert` (Firebase Admin FCM + simulation fallback) | — (no `fcm_token` column or read-receipt table) | Mobile: `firebase_messaging` in `pubspec.yaml`, **not initialized in `lib/`**. Backend dispatches in simulation mode | `test_doctor_workflow.py` (`test_doctor_recommendation_creation_and_push_notification`, `test_fcm_notification_service_fallback`) — **PASSED (simulation mode)** | **Partially Implemented / Simulated** (Real FCM requires `firebase_credentials.json`, mobile FCM token registration endpoint, and `patients.fcm_token` storage; read receipts not implemented) |
| **US-17** | Offline access to last 10 reports (`NFR-A-01`) | — (client-side SQLite) | Mobile SQLite: `cached_reports`, `cached_biomarkers` | Mobile: `SQLiteManager` (strict 10-report pruning), `NetworkService` (3-state probe), wired into `OcrVerifyScreen`, `PatientDashboardScreen`, `HealthTrendsScreen`, `HealthTimelineScreen`, `PatientProfileScreen` | `mobile_app/test/widget_test.dart` (app smoke test only; **no automated `TC-11` SQLite offline unit test**) | **Implemented (Code Verified; Automated TC-11 Pending)** |

### 1.2 Cross-Cutting & Non-Functional Requirements Status

| Requirement | Target / Scope | Verified Codebase Reality |
|---|---|---|
| **`NFR-C-01` (HITL)** | No auto-commit of OCR values | **Verified:** `POST /api/reports/upload` writes `0` rows to `biomarker_records`; `PUT /api/reports/{id}/verify` rejects `confirm=false` (`400`). |
| **`NFR-C-02` (Disclaimer)** | Mandatory non-diagnostic notice | **Verified:** Embedded in `TriageResponse`, `ClinicalSummaryResponse`, `ReportUploadResponse`, and UI views. |
| **`NFR-P-03` (Doctor SLA)** | `< 5.0 seconds` | **Verified:** Measured live at **`41.5 ms`** backend / **`135 ms`** wall-clock on local SQLite (`test_doctor_workflow.py`). |
| **`NFR-S-02` (Account Erasure)** | Permanent deletion & cascade | **Partially Verified:** `DELETE /api/account/{id}` cascades SQL deletion of patient, reports, biomarkers, recommendations (tested). **Defect found:** `os.path.exists(rep.image_url)` fails to delete files when `image_url` is `/api/reports/images/<file>` instead of disk path; endpoint also lacks JWT auth guard. |
| **`NFR-S-04` (No PII in URLs)** | Avoid patient names in URLs | **Verified in Code:** React portal uses UUID routes (`/summary/:id`, `/recommendations/:id`), and API uses UUID path parameters (resolving the P2 mockup name-slug issue in `D08`). |
| **Bilingual UI (English/Urdu)** | Patient-facing Urdu support | **Partially Implemented:** `OnboardingScreen` has working English/Urdu toggle (`_isUrdu`); `PatientProfileScreen` lists an `اردو (Urdu)` option, but remaining screens do not yet use a global Flutter `l10n` locale provider. |
| **Caregiver Multi-Profile (`D01`)** | Deferred in P2 | **Confirmed Absent in Code:** No caregiver role, delegation table, or profile-switching logic exists in backend or mobile app. Requires formal PO/supervisor deferral sign-off (`F26`). |

### 1.3 Story-Point Arithmetic Reconciliation (`D10`)

| Source | Sprint 0 | Sprint 1 | Sprint 2 | Sprint 3 | Sprint 4 | Sprint 5 | Sprint 6 | Reported Total | Actual Sum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **P1 Story Table** | — | 11 | 21 | 18 | 24 | 11 | 10 (testing alloc.) | 86 (feature) / 96? | **85** (S1–S5) / **95** (S1–S6) |
| **`MODULES_STATE.md`** | 10 | 11 | 21 | 18 | 24 | 11 | 10 | **96 pts** (header L7 — incorrect) | **105 pts** (S0–S6) |
| **`healthsync_jira_import.csv`** | 10 (`3+3+4`) | 11 (`5+3+3`) | 21 (`5+8+8`) | 18 (`5+5+8`) | 24 (`8+3+5+8`) | 11 (`3+3+5`) | 10 (`5+3+2`) | **105 pts** (`HS-50`) | **105 pts** (S0–S6) |

**Recommended Accounting Convention for Phase 3:** Adopt **85 feature story points** (US-01 to US-17 across Sprints 1–5) + **20 non-feature engineering points** (10 pts Sprint 0 scaffolding + 10 pts Sprint 6 QA/deployment) = **105 total project points**, explicitly distinguishing *feature story points* (`85`) from *setup/QA points* (`20`) and correcting the `86` (P1) and `96` (`MODULES_STATE.md`) typos.

---

## Part 2 — Reconciled Technical Contracts (`F11`–`F19`, `D03`–`D08`, Stage R2)

### 2.1 Finalized Technology Stack & Verified Dependencies (`F11`, `D03`)

| Layer | Finalized Technology | Verified Versions / Packages (from manifests & runtime) | Resolves Audit Finding |
|---|---|---|---|
| **Patient Mobile App** | **Flutter (Android/iOS)** | Dart SDK `>=3.2.0 <4.0.0`, `provider ^6.1.2`, `dio ^5.4.3+1`, `sqflite ^2.3.3+1`, `flutter_secure_storage ^9.2.2`, `camera ^0.10.5+9`, `image_picker ^1.1.2`, `fl_chart ^0.68.0`, `qr_flutter ^4.1.0`, `google_fonts ^6.2.1`, `firebase_core ^3.1.0`, `firebase_auth ^5.1.0`, `firebase_messaging ^15.0.1` + native Android Kotlin `SmsManager` channel (`com.healthsync.mobile/sms`). | `F11`, `D03` |
| **Doctor Web Portal** | **React + Vite** (Flutter Web **eliminated**) | `react ^18.3.1`, `react-dom ^18.3.1`, `react-router-dom ^6.28.0`, `axios ^1.7.9`, `vite 6.4.3` (proxy `/api` → `http://127.0.0.1:8000`). | Closes `React / Flutter Web` ambiguity (`D03`, `F11`) |
| **Core Backend API** | **FastAPI (Python)** | Python `3.12.10`, `fastapi >=0.111.0`, `uvicorn >=0.30.0`, `pydantic >=2.7.0`, `pydantic-settings >=2.3.0`, `python-jose >=3.3.0`, `passlib[bcrypt] >=1.7.4`, `firebase-admin >=6.5.0`. | `F11`, `D04` |
| **Database & ORM** | **SQLAlchemy 2.0** (Dual SQLite / PostgreSQL) | `SQLAlchemy >=2.0.30`, `alembic >=1.13.1`, `psycopg2-binary >=2.9.9`. Default dev runtime: local SQLite (`backend/healthsync.db`); production target: Supabase PostgreSQL 15+ (`DATABASE_URL`). | `F11`, `F13` |
| **OCR & Computer Vision** | **OpenCV + PaddleOCR** | `opencv-python-headless >=4.9.0.80` (active), `pillow >=10.3.0`, `numpy >=1.26.0`, `paddleocr >=2.7.3` (installed `3.x`, **blocked by missing `paddlepaddle` & `show_log` arg**). | `F14`, `F22` |
| **ML Specialty Triage** | **scikit-learn** | `scikit-learn >=1.4.2`, `joblib >=1.4.2`, serialized model `backend/app/ml/triage_tree.pkl` (`4,238` bytes). | `F16` |
| **Deployment Target** | **Local Dev / LAN** (`run_all.bat`, `run_all.sh`) | Backend `0.0.0.0:8000`, React Portal `localhost:5173`, Mobile APK `defaultBaseUrl = http://192.168.100.51:8000` (configurable at runtime via `updateBaseUrl`). No live cloud deployment URL is evidenced yet. | `D03`, `F11` |

### 2.2 Authentication, QR Replacement & RBAC Contract (`F12`, `D03`–`D04`)

1. **Replacement for Shutdown Firebase Dynamic Links (`D03`):**
   - **Decision in Code:** Firebase Dynamic Links (shut down `25 August 2025`) is **not used anywhere** in the codebase.
   - **Implemented Mechanism:** `GET /api/patients/{id}/qr` mints a **stateless, signed HS256 JWT** (`role="scoped_doctor_view"`, `scope="patient:read"`, `type="scoped_qr"`, expiry = **`24 hours`** via `settings.QR_TOKEN_EXPIRE_HOURS`, superseding the `15 minutes` prose in `ARCHITECTURE.md`) and encodes a standard HTTPS URL (`https://portal.healthsync.app/patient/{patient_id}?token={scoped_token}`) directly into the QR code rendered by `qr_flutter`.
   - **Revocation / Expiry Policy:** Stateless expiry after 24 hours; **no database grant table or early-revocation blacklist** exists yet.
2. **Implemented Authentication Flows (`D04`):**
   - **Flow A — Mobile SIM OTP + 4-Digit Persistent PIN (Primary Mobile Flow):** `POST /api/auth/send-otp` (6-digit code, 5-min expiry in `otp_verifications`, returned to Android app for native SIM `SmsManager` dispatch) → `POST /api/auth/verify-otp` → new users call `POST /api/auth/complete-profile` (hashes 4-digit PIN with PBKDF2-HMAC-SHA256, 100k iterations, keyed by `JWT_SECRET_KEY`) → returning users unlock via `POST /api/auth/pin-login`.
   - **Flow B — Firebase ID Token Exchange:** `POST /api/auth/register` or `/api/auth/login` with `firebase_token` validated by `firebase_admin.auth.verify_id_token` when `firebase_credentials.json` is present (otherwise dev fallback accepts `mock_*` or any token when `DEBUG=True`).
   - **Flow C — Direct Email / PMDC Lookup (Dev/Test Flow):** `POST /api/auth/login` with `email` (note: password field is accepted by schema but **not verified** in `auth_router.py` L249–274; for doctors it checks `pmdc_number == email_str` or falls back to `db.query(Doctor).first()`).
3. **Session Expiry & Refresh Contract (`D02`):**
   - Access JWT lifespan: **60 minutes** (`ACCESS_TOKEN_EXPIRE_MINUTES = 60`).
   - Refresh JWT lifespan: **7 days** (`REFRESH_TOKEN_EXPIRE_DAYS = 7`).
   - Mobile `ApiClient` intercepts `401 Unauthorized` → silently calls `POST /api/auth/refresh` → retries original request; if refresh fails or user logs out, prompts PIN/login.
4. **Security Hardening Gaps Discovered in Code (Must Fix Before Production/Viva):**
   - Wire `Depends(get_current_user)` / `Depends(require_role(...))` onto `report_router.py`, `triage_router.py`, `doctor_router.py`, `account_router.py`, `PUT /api/auth/profile/{patient_id}`, and `POST /api/auth/set-pin`.
   - Fix `doctor_portal/src/api/client.js` to send `role: "doctor"` and read `response.data.jwt` (not `access_token`).
   - Verify `OtpVerification.verified == "true"` inside `complete_patient_profile` and remove dev fallback `db.query(Doctor).first()` in `login_user`.
   - Avoid returning `otp_code` in HTTP response body in production (use server-side SMS gateway instead of client `SmsManager` for production security).

### 2.3 Authoritative REST API Specification (`D08`, All 22 Implemented Endpoints)

All routes are served directly under `/api/...` (no `/v1` prefix in `main.py`, correcting `ARCHITECTURE.md` L283) plus `/health` and `/`.

| # | Method | Exact Implemented Path | Router File | Auth Guard (Current Code) | Request / Query Contract | Success Status & Key Response Fields |
|---:|:---|:---|:---|:---|:---|:---|
| 1 | `GET` | `/health` | `main.py` | Public | None | `200` `{status, app_name, version, environment, database, security}` |
| 2 | `POST` | `/api/auth/register` | `auth_router.py` | Public | `UserRegisterRequest` (`role`, `full_name`, `email`, patient DOB/gender or doctor PMDC/spec) | `201` `TokenResponse` (`user_id`, `role`, `jwt`, `refresh_token`, `expires_in`) |
| 3 | `POST` | `/api/auth/login` | `auth_router.py` | Public | `UserLoginRequest` (`firebase_token` or `email`/`phone_number`, `role`) | `200` `TokenResponse` |
| 4 | `POST` | `/api/auth/refresh` | `auth_router.py` | Refresh JWT in body | `RefreshTokenRequest` (`refresh_token`) | `200` `{jwt, token_type, expires_in}` |
| 5 | `GET` | `/api/auth/me` | `auth_router.py` | **Enforced** (`get_current_user`) | Bearer JWT | `200` `UserProfileResponse` |
| 6 | `GET` | `/api/patients/{id}/qr` | `auth_router.py` | **Enforced** (`get_current_user` + self-check) | Path `id: UUID` | `200` `QRTokenResponse` (`patient_id`, `qr_payload`, `scoped_access_token`, `expires_at`) |
| 7 | `POST` | `/api/auth/send-otp` | `auth_router.py` | Public | `SendOtpRequest` (`phone_number`) | `200` `SendOtpResponse` (`status`, `phone_number`, `otp_code`, `expires_in`, `is_existing_user`, `has_pin`) |
| 8 | `POST` | `/api/auth/verify-otp` | `auth_router.py` | Public | `VerifyOtpRequest` (`phone_number`, `otp_code`) | `200` `VerifyOtpResponse` (`is_new_user`, `has_pin`, optional `jwt`/`profile`) |
| 9 | `POST` | `/api/auth/complete-profile` | `auth_router.py` | Public *(gap: check OTP)* | `CompleteProfileRequest` (`phone_number`, `full_name`, `date_of_birth`, `gender`, medical fields, `pin`) | `201` `TokenResponse` + `profile` |
| 10 | `POST` | `/api/auth/set-pin` | `auth_router.py` | **Missing guard** *(gap)* | `SetPinRequest` (`user_id`/`phone_number`, `pin`) | `200` `{status, user_id, jwt, refresh_token, profile}` |
| 11 | `POST` | `/api/auth/pin-login` | `auth_router.py` | PIN credential | `PinLoginRequest` (`user_id`/`phone_number`, `pin`) | `200` `TokenResponse` + `profile` |
| 12 | `PUT` | `/api/auth/profile/{patient_id}` | `auth_router.py` | **Missing guard** *(gap)* | `UpdateProfileRequest` | `200` `{status: "updated", profile}` |
| 13 | `POST` | `/api/reports/upload` | `report_router.py` | **Missing guard** *(gap)* | Multipart `patient_id: UUID`, `file: UploadFile` | `200` `ReportUploadResponse` (`report_id`, `extracted_biomarkers`, `blur_score`, `status="pending_verification"`); `400` `QualityGateFailed`; `422` undecodable |
| 14 | `PUT` | `/api/reports/{id}/verify` | `report_router.py` | **Missing guard** *(gap)* | `ReportVerifyRequest` (`confirm: true`, `edited_biomarkers`/`biomarkers`, `lab_name`, `report_type`) | `200` `ReportVerifyResponse` (`verification_status="verified"`, `saved_records_count`, `saved_records`); `400` if `confirm=false` |
| 15 | `GET` | `/api/reports/{id}` | `report_router.py` | **Missing guard** *(gap)* | Path `id: UUID` | `200` `LabReportDetailResponse` |
| 16 | `GET` | `/api/reports/images/{filename}` | `report_router.py` | Public (`include_in_schema=False`) | Path `filename` | `200` `FileResponse` / `404` |
| 17 | `GET` | `/api/patients/{patient_id}/dashboard` | `report_router.py` | **Missing guard** *(gap)* | Path `patient_id: UUID` | `200` Aggregated patient profile, dynamic `health_score`, `abnormal_alerts`, `latest_report`, `ai_summary`, `sparklines`, `recommendations` |
| 18 | `GET` | `/api/patients/{patient_id}/reports` | `report_router.py` | **Missing guard** *(gap)* | Path `patient_id: UUID` | `200` `{patient_id, reports, recommendations}` |
| 19 | `GET` | `/api/biomarkers/{patientId}/trends` | `triage_router.py` | **Missing guard** *(gap)* | Query `marker_name` (req), `range` (`3M`/`6M`/`1Y`/`all`) | `200` `BiomarkerTrendResponse` (`reference_range`, `delta_text`, `series`) |
| 20 | `GET` | `/api/summary/{patientId}` | `triage_router.py` | **Missing guard** *(gap)* | Path `patientId: UUID` | `200` `DeltaSummaryResponse` (`report_count`, `delta_summary_text`, `updated_at`) |
| 21 | `POST` | `/api/triage/{patientId}` | `triage_router.py` | **Missing guard** *(gap)* | Optional `TriageRequest` (`abnormal_flags`) | `200` `TriageResponse` (`specialty`, `secondary_specialty`, `confidence`, `flagged_biomarkers`, `disclaimer`) |
| 22 | `POST` | `/api/redundancy/check` | `triage_router.py` | **Missing guard** *(gap)* | `RedundancyCheckRequest` (`patient_id`, `test_category`) | `200` `RedundancyCheckResponse` (`is_redundant`, `last_test_date`, `days_since_last_test`, `message`) |
| 23 | `GET` | `/api/doctor/patients` | `doctor_router.py` | **Missing guard** *(gap)* | None (limit 25 patients) | `200` `{total_patients, total_reports, pending_reviews, patients[]}` |
| 24 | `GET` | `/api/doctor/patients/{id}/summary` | `doctor_router.py` | **Missing guard** *(gap)* | Path `id: UUID` | `200` `ClinicalSummaryResponse` (`patient`, `recent_abnormal_flags`, `recent_reports`, `clinical_conditions`, `ai_summary`, `disclaimer`, `execution_time_ms`) |
| 25 | `POST` | `/api/recommendations` | `doctor_router.py` | **Missing guard** *(gap)* | `RecommendationCreateRequest` (`patient_id`, `doctor_id`, `clinical_notes`, `follow_up_date`, `urgency_level`, `patient_fcm_token`) | `201` `RecommendationResponse` (`notification_dispatched`) |
| 26 | `GET` | `/api/recommendations/{patientId}` | `doctor_router.py` | **Missing guard** *(gap)* | Path `patientId: UUID` | `200` `List[RecommendationResponse]` |
| 27 | `DELETE` | `/api/account/{id}` | `account_router.py` | **Missing guard** *(gap)* | Path `id: UUID` (note: no request body required, unlike `ARCHITECTURE.md` L589) | `200` `{success, account_type, account_id, message, purged_reports_count, purged_files_count}` |

*(Total: 27 HTTP routes registered in FastAPI: 1 root redirect + `/health` + 25 `/api/*` routes.)*

### 2.4 Reconciled Database Schema, Data Dictionary & PostgreSQL DDL (`F13`, `D06`, `PO-02`)

#### Data Dictionary (Aligned with `backend/database/models.py` & `healthsync.db`)

| Table | Purpose | Primary Key | Foreign Keys & Cascade Rules | Constraints & Indexes | Delta vs P2 / `001_initial_schema.sql` |
|---|---|---|---|---|---|
| **`patients`** | Patient demographic, medical profile & PIN hash | `patient_id (UUID)` | None | `UNIQUE(firebase_uid)`, `UNIQUE(email_address)`, `CHECK(gender IN ('Male','Female','Other'))`; indexes on `firebase_uid`, `email_address`, `contact_number` | **+5 columns added in ORM/SQLite:** `pin_hash`, `blood_group`, `chronic_conditions`, `current_medications`, `allergies` |
| **`doctors`** | PMDC-verified physician profiles | `doctor_id (UUID)` | None | `UNIQUE(firebase_uid)`, `UNIQUE(pmdc_number)`; indexes on `firebase_uid`, `pmdc_number`, `specialization` | Matches `001_initial_schema.sql` |
| **`lab_reports`** | Uploaded diagnostic report scans & HITL state | `report_id (UUID)` | `patient_id → patients(patient_id) ON DELETE CASCADE` | `CHECK(verification_status IN ('pending','verified','rejected'))`; indexes on `patient_id`, `upload_timestamp DESC` | **+2 columns added in ORM/SQLite:** `lab_name`, `report_type` |
| **`biomarker_records`** | Patient-verified numeric lab observations | `record_id (UUID)` | `report_id → lab_reports(report_id) ON DELETE CASCADE` | `CHECK(risk_flag IN ('normal','low','high','critical'))`; indexes on `report_id`, `marker_name` | **No FK to `medical_references`** (evaluated logically via case-insensitive `marker_name` lookup in Python) |
| **`medical_references`** | Canonical Pakistani biomarker thresholds (42 seeded rows) | `reference_id (UUID)` | None | `UNIQUE(marker_name)`; indexes on `marker_name`, `assoc_specialty` | No age/gender columns in DB; gender ranges handled in `triage_service.py` |
| **`clinical_recommendations`** | Doctor advice & follow-up directives | `recommendation_id (UUID)` | `patient_id → patients(patient_id) ON DELETE CASCADE`; `doctor_id → doctors(doctor_id) ON DELETE RESTRICT` | Indexes on `patient_id`, `doctor_id`, `created_at DESC` | No `urgency_level` or `read_at` columns yet |
| **`otp_verifications`** | Short-lived 6-digit SIM OTP codes (5-min TTL) | `phone_number (VARCHAR(30))` | None | `verified VARCHAR(10) DEFAULT 'false'` | **New 7th table in `models.py`**, missing from P2 & `001_initial_schema.sql` |
| **`cached_reports`** *(Mobile SQLite)* | Offline cache of last 10 verified reports | `report_id (TEXT)` | Logical ref to `patient_id` | Index `idx_cached_reports_time` (`upload_timestamp DESC`); pruned to `LIMIT 10` | Client-only embedded SQLite (`healthsync_offline_cache.db`) |
| **`cached_biomarkers`** *(Mobile SQLite)* | Offline biomarker rows for cached reports | `record_id (TEXT)` | `report_id → cached_reports(report_id) ON DELETE CASCADE` | Index `idx_cached_biomarkers_report` | Client-only embedded SQLite |

#### Reconciled PostgreSQL 15+ Migration DDL (`002_reconciled_schema.sql` — Ready to Sync `001_initial_schema.sql` with `models.py`)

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

#### Explicit Disposition of `D06` Database Gaps

| `D06` Audit Gap | Current Code Implementation | Recommended Design Decision for Phase 3 |
|---|---|---|
| **Biomarker → Reference FK** | Matched logically by `marker_name` (case-insensitive) in Python; no FK column in `biomarker_records` so custom/unlisted lab markers can still be saved. | Document as an **intentional loose coupling** (or add nullable `reference_id UUID REFERENCES medical_references(reference_id) ON DELETE SET NULL`). |
| **Age/Gender Adjustment** | Gender override hardcoded in `triage_service.py` for **Hemoglobin** (M: `13.5–17.5`, F: `12.0–15.5`) and **Creatinine** (M: `0.7–1.3`, F: `0.6–1.1`). `patient_age` parameter is unused. | Disclose honestly in Phase 3 that gender stratification is applied in application logic for Hemoglobin/Creatinine and full age-stratified reference tables are scoped for future work. |
| **Critical Threshold Policy** | **Inconsistent in code:** `triage_service.py` uses `< 0.70 * min` or `> 1.50 * max`; `report_router.py` uses `> 1.40 * max` (causing `TC-06` test failure!). | Unify `report_router.py` to call `triage_service.evaluate_risk_flag()` so unit normalization, gender adjustment, and `0.70x / 1.50x` critical thresholds are identical everywhere. |
| **Specimen Date vs Upload Timestamp** | Only `lab_reports.upload_timestamp` is persisted (`ReportVerifyRequest.report_date` is accepted in schema but ignored in `report_router.py`). | Either persist `specimen_date DATE NULL` on `lab_reports` or document `upload_timestamp` as the current chronological proxy. |
| **Biomarker Versioning / Provenance** | Re-verifying deletes prior `biomarker_records` for that `report_id` and inserts fresh rows; raw OCR vs edited values are not separately archived. | Document as single-version verified state (overwrite-on-verify) in Phase 3; archive audit trail deferred. |
| **Consent Grants & Read Receipts** | QR access uses stateless 24h JWT (no DB grant table); recommendation read receipts are not implemented. | Document stateless 24h JWT grant model explicitly and mark read receipts as future enhancement / Sprint 4+ scope. |

### 2.5 OCR Pipeline, Reference Standards & ML Triage Disclosure (`F14`–`F16`)

1. **OCR Preprocessing & Synthetic Evaluation Corpus (`F14`):**
   - **Supported Formats:** Multipart PNG/JPG/JPEG images (no explicit 15 MB byte-size enforcement in `report_router.py` yet).
   - **Quality Gate (`image_preprocessor.py`):** Rejects images `< 500×500` px or with OpenCV Laplacian variance `< 85.0` (`400 Bad Request`, `QualityGateFailed`).
   - **Enhancement Pipeline:** Grayscale → `3×3` Gaussian blur → CLAHE (`clipLimit=2.0`, `tileGridSize=(8,8)`) → Otsu binary + `minAreaRect` affine deskew (applied when `0.5° < |angle| < 30°`).
   - **Synthetic Corpus (`data_generator/synthetic_reports.py`):** **55 PDFs + 55 PNGs** generated across 5 Pakistani lab layouts (Chughtai Lab, Islamabad Diagnostic Centre, Shaukat Khanum Clinical Labs, Aga Khan University Hospital Lab, Excel Labs) covering CBC, Glycemic/Diabetes, Renal (RFT), Hepatic (LFT), and Lipid panels (60% normal, 30% abnormal, 10% critical distribution).
   - **Blocking Runtime Defect:** `get_ocr_engine()` failed on `2026-12-02` with `Unknown argument: show_log` (PaddleOCR `3.x` API change) and `paddle` (`paddlepaddle`) is not installed in `.venv`. All OCR tests currently exercise `parse_image_with_heuristic_engine()`. **Action:** Install `paddlepaddle` (or pin `paddleocr==2.7.3` on compatible Python / update constructor to `PaddleOCR(use_textline_orientation=True, lang='en')`), then run a real CER benchmark across the 55 PNGs before reporting OCR accuracy.
2. **Medical Reference Dictionary & Unit Normalization (`F15`):**
   - **42 canonical biomarkers** seeded in `medical_references` via `backend/database/seed_references.py` across 7 diagnostic groups (CBC: 12, Glycemic: 4, Renal: 5, Liver: 7, Lipid: 5, Thyroid: 3, Electrolytes/Vitamins/Inflammatory: 6), modeled on Chughtai/IDC/AKUH/SKMCH standard ranges (requires clinical review sign-off before medical deployment).
   - **Unit Conversions (`triage_service.py`):** Glucose/FBS/RBS/Sugar `mmol/L → mg/dL` (`× 18.0182`), Hemoglobin `g/L → g/dL` (`× 0.1`), Creatinine `umol/L → mg/dL` (`÷ 88.4`), Bilirubin `umol/L → mg/dL` (`÷ 17.1`), Cholesterol `mmol/L → mg/dL` (`× 38.67`), Triglycerides `mmol/L → mg/dL` (`× 88.57`).
3. **ML Specialty Triage Classifier (`F16`):**
   - **Model Artifact:** `backend/app/ml/triage_tree.pkl` (`4,238` bytes), `sklearn.tree.DecisionTreeClassifier(max_depth=7, min_samples_split=3, random_state=42)`.
   - **Observed Tree Structure:** Depth `7`, `8` leaves, `15` binary input features (`glucose_high`, `hba1c_high`, `creatinine_high`, `bun_high`, `cholesterol_high`, `triglycerides_high`, `ldl_high`, `alt_high`, `ast_high`, `bilirubin_high`, `hemoglobin_low`, `tlc_high`, `tsh_high`, `tsh_low`, `uric_acid_high`).
   - **7 Output Specialties:** `Cardiology`, `Endocrinology`, `General Medicine`, `Hematology`, `Hepatology`, `Nephrology`, `Rheumatology` *(corrects `MODULES_STATE.md`, which mistakenly listed `Pulmonology`)*.
   - **Training Data & Honest Evaluation:** `build_training_dataset()` generates **255 deterministic synthetic rule vectors** (30+15+10 Endocrinology, 35 Nephrology, 30 Cardiology, 30 Hepatology, 30 Hematology, 25 Rheumatology, 30 General Medicine, 20 mixed diabetic nephropathy → Endocrinology). No train/test split exists in `triage_model.py`. Independent **5-fold Stratified Cross-Validation** executed on `2026-12-02` yielded **mean accuracy = `96.08%` (`std = 2.77%`)**, fold accuracies `[100.0%, 92.16%, 98.04%, 94.12%, 96.08%]`.
   - **Meaning of Displayed Confidence & Limitation:** `confidence` is `model.predict_proba(X_in)[0][primary_idx]` (leaf class proportion on the synthetic training set, NOT calibrated clinical probability). Because the classifier is trained on synthetic rules rather than real patient clinical outcomes, Phase 3 must report it as a **rule-derived prototype decision-support classifier** with mandatory `NFR-C-02` disclaimer.

### 2.6 Verification Lifecycle, Offline Cache & Recommendations (`F17`–`F19`)

- **Upload → Verification Lifecycle (`F17`):** `POST /api/reports/upload` saves image to `backend/uploads/reports/<patient_id>_<8hex>.<ext>`, inserts `LabReport(verification_status='pending')`, runs OCR, returns candidates without writing `BiomarkerRecord`. User edits/confirms in Flutter `OcrVerifyScreen` → `PUT /api/reports/{id}/verify` (`confirm=true`) deletes any prior rows for that `report_id`, recalculates `risk_flag`, inserts `BiomarkerRecord` rows, updates `verification_status='verified'`, and rolls back transaction on error. On success, mobile caches report locally via `SQLiteManager.cacheReports(...)`. Rejection (`verification_status='rejected'`) has a DB check constraint but **no dedicated rejection API endpoint** yet.
- **Offline Scope & Logout Cleanup (`F18`):** `SQLiteManager` stores strictly the **10 most recent reports** and their biomarkers in `healthsync_offline_cache.db` (read-only offline access for Dashboard, Trends, and Timeline; offline OCR/uploads and offline recommendation caching are NOT supported). `NetworkService` probes backend socket + DNS (`google.com` / `1.1.1.1`) every 15s (`online`, `serverUnreachable`, `offline`). Explicit logout (`ApiClient.clearAuth()`) wipes all `FlutterSecureStorage` keys AND calls `SQLiteManager.instance.clearAllCache()`.
- **Recommendations & FCM (`F19`):** `POST /api/recommendations` persists `ClinicalRecommendation` and invokes `send_recommendation_alert(...)`. Real FCM dispatch activates only if `firebase_credentials.json` exists AND `patient_fcm_token` is supplied; otherwise it logs and returns simulated dispatch (`dispatched: true`, `message_id: "simulated_msg_..."`). Recommendation editing, device-token registration endpoint, and read receipts are **not implemented**.

---

## Part 3 — Chapter 5 Testing, Build & Version Control Evidence (`F10`, `F20`–`F22`, P3 Tables T08–T10)

### 3.1 Execution Environment & Run Metadata

- **Execution Date:** `2 December 2026` (`~00:59–01:04 PKT`)
- **Host / OS:** Windows (`win32`), Python `3.12.10`, `pytest 9.1.1`, `Flutter SDK` (`flutter test`), `Node/Vite 6.4.3`
- **Database Under Test:** Local SQLite (`HealthSync_Project/backend/healthsync.db`)
- **Commit Under Test:** `0a2a776` (`main`)

### 3.2 P3 Table T08 — Unit Testing Summary (Observed Live Results)

| Module / Unit | Framework | Test Cases Run | Pass / Fail | Notes (Observed `2026-12-02`) |
|---|---|---:|:---:|---|
| **Auth, JWT, RBAC & SIM OTP/PIN** (`test_auth.py`) | `pytest 9.1.1` + FastAPI `TestClient` | 10 | **10 Pass / 0 Fail** | Covers `/health`, TC-01, TC-02, Doctor PMDC reg/dup, email login, refresh token, US-04 QR token, TC-03 401 guard, and full SIM OTP → Profile → 4-Digit PIN login → empty dashboard flow. |
| **Image Preprocessing & OCR/HITL** (`test_ocr_pipeline.py`) | `pytest 9.1.1` + OpenCV + `TestClient` | 7 | **6 Pass / 1 Fail** | Sharp/blurry quality gate (TC-04), CLAHE/deskew, TC-05 extraction (**ran on heuristic fallback** because `PaddleOCR` raised `Unknown argument: show_log`), HITL no-auto-commit, `confirm=false` rejection all passed. **FAILURE:** `test_tc06_verify_and_commit_endpoint` failed (`AssertionError: assert 'critical' == 'high'` for `HbA1c=7.9` due to `1.4x` multiplier at `report_router.py:186`). |
| **Unit Normalization, Risk Flags, Triage & Redundancy** (`test_triage_engine.py`) | `pytest 9.1.1` + `scikit-learn` + `TestClient` | 6 | **6 Pass / 0 Fail** | Covers unit conversion (`mmol/L`, `g/L`), gender-adjusted Hb flags, TC-07 Nephrology & Endocrinology triage with disclaimer, TC-08 30-day redundancy check, US-09/US-10 trends & delta summary. |
| **Doctor Summary, Recommendations, FCM & Erasure** (`test_doctor_workflow.py`) | `pytest 9.1.1` + `TestClient` | 4 | **4 Pass / 0 Fail** | Clinical summary SLA passed (`41.5ms` backend / `135ms` wall-clock < `5000ms`), recommendation create/list, FCM fallback/simulation mode, `DELETE /api/account/{id}` SQL cascade. |
| **Flutter Mobile App Smoke Test** (`mobile_app/test/widget_test.dart`) | `flutter_test` | 1 | **1 Pass / 0 Fail** | `App initialization smoke test` passed in `4s`. **Gap:** No automated Dart unit tests yet for `SQLiteManager` (TC-11) or `ApiClient` interceptors. |
| **React Doctor Portal Production Build** (`doctor_portal`) | `Vite 6.4.3` (`npm run build`) | 1 build check | **Pass** | `93` modules transformed in `4.03s` (`dist/assets/index-BJrX0zON.js`: `258.04 kB`). **Gap:** No automated Jest/Vitest component tests yet. |

### 3.3 P3 Table T09 — Integration & E2E Testing Summary (Observed Live Results)

| Modules Integrated | Sprint | Test Scenario | Expected Result | Actual Result (Observed `2026-12-02`) | Status |
|---|---|---|---|---|---|
| **Auth + DB + JWT + RBAC** (`TC-01`–`TC-03`) | Sprint 1 | Register patient/doctor, reject duplicate email/PMDC (`409`), refresh JWT, reject invalid token on `/api/auth/me` (`401`), mint 24h scoped QR token (`US-04`). | `201` created, `409` duplicate, `401` unauthorized, `200` QR payload with `portal.healthsync.app`. | All 10 tests in `test_auth.py` matched expected HTTP codes and JWT/QR payloads. | **PASS** |
| **OpenCV Quality Gate + Report Upload + OCR** (`TC-04`, `TC-05`) | Sprint 2 | Reject Gaussian-blurred image (`45×45` kernel); accept sharp synthetic PNG; return candidates with `0` rows in `biomarker_records` (`NFR-C-01`). | Blurry image rejected (`blur_score < 85.0`); upload returns `pending_verification` with `0` DB biomarker rows. | Quality gate rejected blurry image; upload persisted `pending` report with `0` committed biomarkers. *(Caveat: OCR candidates came from heuristic fallback, not live PaddleOCR.)* | **PASS (with OCR caveat)** |
| **Report Upload + HITL Verification + Reference Recalculation** (`TC-06`) | Sprint 2 | Upload scan, edit `HbA1c` to `7.9%`, submit `PUT /api/reports/{id}/verify` with `confirm=true`. | `200 OK`, status=`verified`, 2 records persisted, `HbA1c` saved as `7.9` with `risk_flag="high"`. | `200 OK`, status=`verified`, `HbA1c=7.9` saved, **but `risk_flag` recalculated as `'critical'`** (`7.9 > 5.6 * 1.4 = 7.84`), failing `assert hba1c_rec.risk_flag == "high"`. | **FAIL (Defect logged)** |
| **Triage ML Model + Trends + 30-Day Redundancy** (`TC-07`, `TC-08`) | Sprints 3–4 | Post high Creatinine/BUN to `/api/triage/{id}`; check CBC redundancy within 10 days; query 3-report HbA1c trend (`6M`) & delta summary. | `Nephrology` (`conf >= 0.80`) + disclaimer; `is_redundant=True` (`days=10`); 3 trend points + `"hba1c rose from 7.2% to 7.8%"`. | Exact expected specialty, disclaimer, redundancy flag (`10` days), 3-point series, and delta summary verified. | **PASS** |
| **Doctor Summary + Recommendations + FCM + Account Purge** (`TC-09`, `TC-10`, `NFR-S-02`) | Sprint 5 | Fetch 1-page clinical summary (`<5s`); publish recommendation with mock FCM token; delete patient account and verify cascade. | `<5000ms` latency; `201` created + `notification_dispatched=True`; `DELETE` wipes patient/reports/recs and subsequent summary returns `404`. | Summary completed in **`41.5ms`** backend (`135ms` wall-clock); recommendation persisted & simulated FCM dispatched; SQL cascade confirmed (`404` post-delete). | **PASS** |
| **Full 7-Step Clinical Lifecycle** (`test_e2e_flow.py`) | Sprint 6 | Patient reg/login → Upload scan → Verify `0` pre-commit rows → HITL verify 4 biomarkers → Trends & Summary → 24h QR token → Doctor reg + Clinical Summary (`<5s`) → Recommendation + FCM + Patient history. | All 7 sequential steps pass end-to-end with data consistency across patient & doctor boundaries. | `test_complete_e2e_patient_doctor_lifecycle` **PASSED** (`1/1`). | **PASS** |
| **Mobile Offline Cache** (`TC-11`) | Sprint 5–6 | Launch mobile app offline and verify last 10 reports load from SQLite without crash. | Cached reports render with offline indicator. | **Not yet automated** in `widget_test.dart` (only MaterialApp smoke test executed). Manual/automated `TC-11` execution required. | **NOT AUTOMATED** |

#### Defect & Fix Log (Required by P3 §5.1)

| Defect ID | Failed Test / Location | Root Cause | Exact Recommended Fix | Retest Status |
|---|---|---|---|---|
| **DEF-01** | `test_tc06_verify_and_commit_endpoint` (`report_router.py:186`) | `verify_and_commit_report` uses `val > max_v * 1.4` (`5.6 * 1.4 = 7.84`), flagging `HbA1c = 7.9%` as `'critical'`, conflicting with `triage_service.py:120` (`max_v * 1.50` = `8.4`). | Replace inline flagging in `report_router.py:178–191` with a call to `triage_service.evaluate_risk_flag(...)` (unifying unit normalization, gender adjustment, and `0.70x / 1.50x` critical bounds). | Pending fix & retest |
| **DEF-02** | `ocr_service.py:58` (Runtime Warning / Fallback) | `PaddleOCR(use_angle_cls=True, lang='en', show_log=False)` fails on `paddleocr 3.x` (`Unknown argument: show_log`) and `paddlepaddle` is missing in `.venv`. | Install `paddlepaddle`, update constructor to `PaddleOCR(use_textline_orientation=True, lang='en')`, and run real CER evaluation on the 55 synthetic PNGs. | Pending fix & benchmark |
| **DEF-03** | `doctor_portal/src/api/client.js:131–136` | Login sends `{email, password}` without `role: "doctor"` and reads `response.data.access_token` instead of `response.data.jwt`. | Pass `role: "doctor"` and read `response.data?.jwt \|\| response.data?.access_token`. | Pending fix & retest |
| **DEF-04** | `account_router.py:50` | `os.path.exists(rep.image_url)` checks URL path `/api/reports/images/<file>` rather than filesystem path `UPLOAD_DIR/<file>`, leaving uploaded scans on disk after account deletion. | Resolve `os.path.join(UPLOAD_DIR, os.path.basename(rep.image_url))` before calling `os.remove(...)`. | Pending fix & retest |

### 3.4 Complete 28-Test Backend Pytest Run Log (`2026-12-02`)

```text
platform win32 -- Python 3.12.10, pytest-9.1.1 -- HealthSync_Project\.venv\Scripts\python.exe
collected 28 items

test_auth.py::test_health_check                                                   PASSED
test_auth.py::test_tc01_patient_registration_success                              PASSED
test_auth.py::test_tc02_patient_registration_duplicate_rejected                   PASSED
test_auth.py::test_doctor_registration_success                                    PASSED
test_auth.py::test_doctor_duplicate_pmdc_rejected                                 PASSED
test_auth.py::test_login_direct_email                                             PASSED
test_auth.py::test_token_refresh                                                  PASSED
test_auth.py::test_tc04_qr_token_generation_and_security                          PASSED
test_auth.py::test_tc03_unauthorized_access_protection                            PASSED
test_auth.py::test_sim_otp_pin_persistent_login_and_dashboard                     PASSED
test_doctor_workflow.py::test_clinical_summary_generation_and_sla                 PASSED
test_doctor_workflow.py::test_doctor_recommendation_creation_and_push_notification PASSED
test_doctor_workflow.py::test_fcm_notification_service_fallback                   PASSED
test_doctor_workflow.py::test_account_privacy_erasure_cascading_cleanup           PASSED
test_e2e_flow.py::test_complete_e2e_patient_doctor_lifecycle                      PASSED
test_ocr_pipeline.py::test_clarity_gate_passes_sharp_report                       PASSED
test_ocr_pipeline.py::test_tc04_clarity_gate_rejects_blurry_report                PASSED
test_ocr_pipeline.py::test_image_preprocessing_filters                            PASSED
test_ocr_pipeline.py::test_tc05_candidate_biomarker_extraction_and_cer            PASSED
test_ocr_pipeline.py::test_upload_endpoint_hitl_no_auto_commit                    PASSED
test_ocr_pipeline.py::test_tc06_verify_and_commit_endpoint                        FAILED (assert 'critical' == 'high')
test_ocr_pipeline.py::test_verify_without_confirm_rejected                        PASSED
test_triage_engine.py::test_unit_normalization                                    PASSED
test_triage_engine.py::test_gender_adjusted_risk_flag_evaluation                  PASSED
test_triage_engine.py::test_tc07_triage_decision_tree_nephrology_suggestion       PASSED
test_triage_engine.py::test_triage_endocrinology_suggestion                       PASSED
test_triage_engine.py::test_tc08_30_day_redundancy_alert                          PASSED
test_triage_engine.py::test_longitudinal_trend_time_series_and_summary            PASSED

SUMMARY: 1 failed, 27 passed, 3 warnings in 146.91s
```

### 3.5 Version Control Evidence (`F10`, P3 Table T10)

| Field | Observed Repository Fact (`2026-12-02`) | Compliance Assessment for P3 §5.2 |
|---|---|---|
| **Remote URL** | `https://github.com/sufyanilyas06/HealthSync-FYP.git` | Available |
| **Branches** | Only `main` (`remotes/origin/main`) | **Gap:** No `dev` or `feature/*` branches evidenced |
| **Total Commits** | **1 commit** (`0a2a776`, `2026-12-01 23:53:32 +0500`, 243 files, +31,664 lines) | **Gap:** Bulk initial upload rather than incremental sprint commits |
| **Contributors (`git shortlog`)** | `1` — `sufyanilyas06 <sufyanilyas66@gmail.com>` | **Gap:** Zero commits attributed to **Arham Zakir** or **Umair Ali** |
| **Untracked Files** | `docs/jira/` (`healthsync_jira_import.csv`) | Needs commit via PR |
| **PRs / Reviews** | None evidenced locally | **Required Action:** Before Phase 3 submission, each member must commit their fixes (`DEF-01`–`DEF-04`, RBAC wiring, `002_reconciled_schema.sql`, `TC-11` Dart test, portal QR route, docs) on dedicated `feature/<story-id>-*` branches and merge via reviewed GitHub Pull Requests so §5.2 has genuine multi-member contribution proof. |

---

## Part 4 — Revised Editable Diagram Suite (`PO-02`–`PO-04`, `F25`, Section G)

All diagrams below are **editable Mermaid sources** grounded directly in the verified codebase and ready to be rendered cleanly (without aspect-ratio distortion or caption overlap, closing `A02`–`A03`) for insertion into Phase 3.

### 4.1 Revised Entity-Relationship Diagram (`PO-02`, `D06` — Target Placement: P3 §2.3)

Reflects the **actual 7 server tables** in `backend/database/models.py` plus the **2 mobile offline cache tables** in `sqlite_manager.dart`, with explicit PK/UK/FK labels and cardinalities. *(Note: `biomarker_records` evaluates against `medical_references` via logical case-insensitive `marker_name` matching rather than a physical FK constraint.)*

```mermaid
erDiagram
    patients ||--o{ lab_reports : "uploads (CASCADE)"
    patients ||--o{ clinical_recommendations : "receives (CASCADE)"
    doctors ||--o{ clinical_recommendations : "authors (RESTRICT)"
    lab_reports ||--o{ biomarker_records : "contains verified (CASCADE)"
    biomarker_records }o..o| medical_references : "evaluated by marker_name (logical)"
    patients ||..o| otp_verifications : "verifies phone_number (logical)"

    patients {
        uuid patient_id PK
        varchar_128 firebase_uid UK
        varchar_100 full_name
        varchar_255 email_address UK
        date date_of_birth
        varchar_10 gender "CHECK Male|Female|Other"
        varchar_20 contact_number "IDX"
        varchar_255 pin_hash "PBKDF2-SHA256"
        varchar_10 blood_group
        text chronic_conditions
        text current_medications
        text allergies
        timestamptz created_at
    }

    doctors {
        uuid doctor_id PK
        varchar_128 firebase_uid UK
        varchar_100 full_name
        varchar_30 pmdc_number UK
        varchar_60 specialization "IDX"
        varchar_120 clinic_name
        timestamptz created_at
    }

    lab_reports {
        uuid report_id PK
        uuid patient_id FK
        text image_url
        timestamptz upload_timestamp "IDX DESC"
        varchar_15 verification_status "CHECK pending|verified|rejected"
        varchar_120 lab_name
        varchar_80 report_type
    }

    biomarker_records {
        uuid record_id PK
        uuid report_id FK
        varchar_60 marker_name "IDX"
        numeric_10_2 extracted_value
        varchar_20 unit
        varchar_12 risk_flag "CHECK normal|low|high|critical"
    }

    medical_references {
        uuid reference_id PK
        varchar_60 marker_name UK
        numeric_10_2 min_value
        numeric_10_2 max_value
        varchar_20 standard_unit
        varchar_60 assoc_specialty "IDX"
    }

    clinical_recommendations {
        uuid recommendation_id PK
        uuid patient_id FK
        uuid doctor_id FK
        text clinical_notes
        date follow_up_date
        timestamptz created_at "IDX DESC"
    }

    otp_verifications {
        varchar_30 phone_number PK
        varchar_10 otp_code
        timestamptz expires_at
        varchar_10 verified
        timestamptz created_at
    }
```

#### Mobile Client Embedded SQLite Cache (`healthsync_offline_cache.db`, Max 10 Reports)

```mermaid
erDiagram
    cached_reports ||--o{ cached_biomarkers : "caches (CASCADE)"

    cached_reports {
        text report_id PK
        text patient_id
        text upload_timestamp "IDX DESC, LIMIT 10"
        text verification_status
        integer total_biomarkers
        integer abnormal_count
        text summary
        integer cached_at
    }

    cached_biomarkers {
        text record_id PK
        text report_id FK
        text marker_name
        real extracted_value
        text unit
        text risk_flag
    }
```

---

### 4.2 Revised Code-Level Class Diagram (`PO-03`, `D07` — Target Placement: P3 Chapter 3)

Built directly from implemented ORM models (`models.py`), FastAPI service modules (`services/`, `ml/`, `auth/`), and Flutter client managers (`sqlite_manager.dart`, `api_client.dart`), showing typed attributes, actual methods, and multiplicities.

```mermaid
classDiagram
    class Patient {
        +UUID patient_id
        +str firebase_uid
        +str full_name
        +str email_address
        +date date_of_birth
        +str gender
        +str? contact_number
        +str? pin_hash
        +str? blood_group
        +str? chronic_conditions
        +str? current_medications
        +str? allergies
        +datetime created_at
        +to_dict() dict
    }

    class Doctor {
        +UUID doctor_id
        +str firebase_uid
        +str full_name
        +str pmdc_number
        +str specialization
        +str? clinic_name
        +datetime created_at
        +to_dict() dict
    }

    class LabReport {
        +UUID report_id
        +UUID patient_id
        +str image_url
        +datetime upload_timestamp
        +str verification_status
        +str? lab_name
        +str? report_type
        +to_dict() dict
    }

    class BiomarkerRecord {
        +UUID record_id
        +UUID report_id
        +str marker_name
        +Decimal extracted_value
        +str unit
        +str risk_flag
        +to_dict() dict
    }

    class MedicalReference {
        +UUID reference_id
        +str marker_name
        +Decimal min_value
        +Decimal max_value
        +str standard_unit
        +str assoc_specialty
        +to_dict() dict
    }

    class ClinicalRecommendation {
        +UUID recommendation_id
        +UUID patient_id
        +UUID doctor_id
        +str clinical_notes
        +date? follow_up_date
        +datetime created_at
        +to_dict() dict
    }

    class OtpVerification {
        +str phone_number
        +str otp_code
        +datetime expires_at
        +str verified
        +datetime created_at
    }

    class AuthSecurityService {
        <<service: app.auth.security & rbac>>
        +hash_pin(pin: str) str
        +verify_pin(plain_pin: str, hashed_pin: str?) bool
        +create_access_token(data: dict) str
        +create_refresh_token(data: dict) str
        +create_scoped_qr_token(patient_id: str, expires_hours: int?) str
        +decode_token(token: str) dict
        +verify_firebase_id_token(id_token: str) dict
        +get_current_user(payload: dict, db: Session) dict
        +require_role(allowed_roles: List~str~) Callable
    }

    class ImagePreprocessorService {
        <<service: app.services.image_preprocessor>>
        +load_image_from_bytes(image_bytes: bytes) ndarray
        +check_image_legibility(image: ndarray, blur_threshold: float) Tuple
        +deskew_image(image: ndarray) Tuple
        +preprocess_for_ocr(image: ndarray) ndarray
    }

    class OCRService {
        <<service: app.services.ocr_service>>
        +get_ocr_engine() PaddleOCR|bool
        +match_biomarker_name(text: str) str?
        +parse_tabular_ocr_boxes(ocr_results: List) List~BiomarkerExtractedItem~
        +extract_biomarkers_from_image(image_input) Tuple
        +parse_image_with_heuristic_engine(image_input) List~BiomarkerExtractedItem~
    }

    class TriageService {
        <<service: app.services.triage_service & ml.triage_model>>
        +normalize_biomarker_unit(marker_name: str, value: float, unit: str) Tuple
        +evaluate_risk_flag(marker_name: str, value: float, unit: str, gender: str?, db: Session?) Tuple
        +perform_specialty_triage(patient_id: UUID, flags: List?, db: Session) TriageResponse
        +check_redundant_testing(patient_id: UUID, test_category: str, db: Session, window_days: int) RedundancyCheckResponse
        +predict_specialty(abnormal_markers: List) Tuple
    }

    class TrendService {
        <<service: app.services.trend_service>>
        +get_biomarker_time_series(patient_id: UUID, marker_name: str, range_filter: str, db: Session) BiomarkerTrendResponse
        +generate_patient_delta_summary(patient_id: UUID, db: Session) DeltaSummaryResponse
    }

    class NotificationService {
        <<service: app.services.notification_service>>
        +send_recommendation_alert(patient_fcm_token: str?, doctor_name: str, notes_preview: str, follow_up_date: str?) dict
    }

    class SQLiteManager {
        <<mobile client: sqflite>>
        +ValueNotifier~bool~ isOfflineMode
        +cacheReports(reports: List~Map~) Future~void~
        +getCachedReports() Future~List~
        +setOfflineState(offline: bool) void
        +clearCache() Future~void~
    }

    Patient "1" *-- "0..*" LabReport : owns
    LabReport "1" *-- "0..*" BiomarkerRecord : contains
    Patient "1" -- "0..*" ClinicalRecommendation : receives
    Doctor "1" -- "0..*" ClinicalRecommendation : writes
    BiomarkerRecord "0..*" ..> "0..1" MedicalReference : evaluated against
    AuthSecurityService ..> Patient : authenticates
    AuthSecurityService ..> Doctor : authenticates
    AuthSecurityService ..> OtpVerification : verifies
    OCRService ..> ImagePreprocessorService : preprocesses via
    OCRService ..> LabReport : extracts candidates for
    TriageService ..> BiomarkerRecord : evaluates
    TriageService ..> MedicalReference : queries bounds
    TrendService ..> BiomarkerRecord : aggregates series
    NotificationService ..> ClinicalRecommendation : alerts on publish
    SQLiteManager ..> LabReport : caches last 10
```

#### P2 Conceptual Class → Implemented Code Mapping (`D07`)

| P2 Conceptual Class | Implemented Artifact | Notes |
|---|---|---|
| `Diagnostic Report` | `LabReport` (`lab_reports`) | Added `lab_name`, `report_type` |
| `Biomarker Result` | `BiomarkerRecord` (`biomarker_records`) | Persisted only post-HITL confirmation |
| `Medical Reference Standard` | `MedicalReference` (`medical_references`) | 42 seeded Pakistani lab markers |
| `Patient.age` | Derived via `_calculate_age(Patient.date_of_birth)` | Computed dynamically in `doctor_router.py` |
| `Risk Alert`, `Health Trend` | Derived DTOs (`AbnormalFlagItem`, `BiomarkerTrendResponse`, `DeltaSummaryResponse`) | Computed on demand by `trend_service.py` / `doctor_router.py` (not persisted tables) |

---

### 4.3 Revised Use Case Diagram (`PO-04` — Target Placement: P3 Chapter 3)

Enforces one clean system boundary (`HealthSync Platform`), excludes internal modules (OCR/ML/DB are internal services, not actors), shows true external actors only, and removes the deferred caregiver multi-profile scope (`D01`).

```mermaid
flowchart LR
    Patient(["Patient<br/>(Mobile App)"])
    Doctor(["Physician<br/>(Doctor Web Portal)"])
    Firebase(["External: Firebase<br/>Auth & FCM"])
    AndroidSMS(["External: Android SIM<br/>SmsManager"])

    subgraph HealthSync ["HealthSync Platform Boundary"]
        UC1["UC-01 Register & Login<br/>(Email / SIM OTP + PIN)"]
        UC2["UC-02 Manage Profile &<br/>Permanent Account Deletion"]
        UC3["UC-03 Generate 24h Scoped<br/>QR Access Token"]
        UC4["UC-04 Capture / Upload<br/>Lab Report Scan"]
        UC5["UC-05 Validate Image<br/>Legibility Quality Gate"]
        UC6["UC-06 Extract Candidate<br/>Biomarkers (OCR)"]
        UC7["UC-07 Verify & Edit Values<br/>(Mandatory HITL Commit)"]
        UC8["UC-08 View Longitudinal Trends<br/>& Delta Health Summary"]
        UC9["UC-09 View AI Specialty Triage<br/>& Redundancy Check"]
        UC10["UC-10 View Offline Cached<br/>Reports (Last 10)"]
        UC11["UC-11 Doctor Login<br/>(PMDC / Email)"]
        UC12["UC-12 View 1-Page Compact<br/>Clinical Summary (<5s)"]
        UC13["UC-13 Publish Clinical<br/>Recommendation & Follow-up"]
        UC14["UC-14 View Doctor Advice<br/>& Receive Push Alert"]

        UC4 -.->|"&lt;&lt;include&gt;&gt;"| UC5
        UC4 -.->|"&lt;&lt;include&gt;&gt;"| UC6
        UC4 -.->|"&lt;&lt;include&gt;&gt;"| UC7
        UC13 -.->|"&lt;&lt;extend&gt;&gt; if FCM token"| UC14
    end

    Patient --> UC1
    Patient --> UC2
    Patient --> UC3
    Patient --> UC4
    Patient --> UC7
    Patient --> UC8
    Patient --> UC9
    Patient --> UC10
    Patient --> UC14

    Doctor --> UC11
    Doctor --> UC12
    Doctor --> UC13

    UC1 -.-> Firebase
    UC1 -.-> AndroidSMS
    UC11 -.-> Firebase
    UC14 -.-> Firebase
```

---

### 4.4 Revised 3-Tier System Architecture Diagram (`PO-04`, `D03`–`D04` — Target Placement: P3 §2.3)

Corrects P2's architecture diagram by: (a) locking the Doctor Portal to **React 18 + Vite**, (b) showing client-side **SQLite** owned exclusively by the Flutter Mobile App (not connected to FastAPI), (c) accurately depicting local disk image storage vs target Supabase Storage, and (d) showing Android native `SmsManager` alongside Firebase Auth/FCM.

```mermaid
flowchart TB
    subgraph Clients ["Presentation Tier (Clients)"]
        subgraph Mobile ["Patient Mobile App (Flutter / Android APK)"]
            M_UI["16 Screens: Auth/OTP/PIN, Camera, HITL Verify,<br/>Dashboard, Trends (fl_chart), Timeline, QR, Advice, Profile"]
            M_Net["ApiClient (Dio + JWT/401 Refresh)<br/>& NetworkService (15s Probe)"]
            M_SQL[("Local SQLite Cache<br/>(sqflite: Last 10 Reports)")]
            M_Sec[("FlutterSecureStorage<br/>(JWT, Refresh, PIN)")]
            M_UI --> M_Net
            M_UI <--> M_SQL
            M_Net <--> M_Sec
        end

        subgraph Portal ["Doctor Web Portal (React 18 + Vite 6)"]
            W_UI["4 Pages: DoctorLogin, DoctorDashboard,<br/>ClinicalSummary, AddRecommendation"]
            W_Api["Axios Client (/api Vite Proxy)<br/>& localStorage Session"]
            W_UI --> W_Api
        end
    end

    subgraph External ["External / OS Services"]
        FB_Auth["Firebase Auth<br/>(Optional ID Token Verify)"]
        FB_FCM["Firebase Cloud Messaging<br/>(Push / Local Simulation Mode)"]
        SIM["Android Native SmsManager<br/>(SIM OTP Dispatch)"]
    end

    subgraph Backend ["Application Tier (FastAPI Core Server — Port 8000)"]
        GW["FastAPI App + CORS + OpenAPI (/docs)<br/>JWT & RBAC Utilities (app.auth)"]
        R_Auth["auth_router<br/>(Register, Login, OTP, PIN, QR)"]
        R_Rep["report_router<br/>(Upload, HITL Verify, Dashboard)"]
        R_Tri["triage_router<br/>(Trends, Summary, Triage, Redundancy)"]
        R_Doc["doctor_router & account_router<br/>(Summary, Recs, Privacy Purge)"]

        subgraph Services ["Domain & AI/ML Services"]
            S_OCR["image_preprocessor (OpenCV)<br/>+ ocr_service (PaddleOCR / Fallback)"]
            S_Tri["triage_service + trend_service<br/>+ DecisionTree (triage_tree.pkl)"]
            S_Notif["notification_service (FCM)"]
        end

        GW --> R_Auth & R_Rep & R_Tri & R_Doc
        R_Rep --> S_OCR
        R_Rep --> S_Tri
        R_Tri --> S_Tri
        R_Doc --> S_Tri
        R_Doc --> S_Notif
    end

    subgraph Data ["Data Tier"]
        DB[("SQLAlchemy ORM (7 Tables)<br/>Dev: SQLite (healthsync.db)<br/>Prod Target: Supabase PostgreSQL 15+")]
        FS[("Report Image Storage<br/>Dev: backend/uploads/reports/<br/>Prod Target: Supabase Bucket")]
    end

    M_Net -->|"HTTPS/HTTP REST + Bearer JWT"| GW
    W_Api -->|"HTTPS/HTTP REST + Bearer JWT"| GW
    M_UI -.->|"MethodChannel"| SIM
    R_Auth -.->|"Verify ID Token (if cert present)"| FB_Auth
    S_Notif -.->|"Dispatch Push (or Simulate)"| FB_FCM
    FB_FCM -.->|"Push Alert"| M_UI

    R_Auth & R_Rep & R_Tri & R_Doc --> DB
    S_Tri --> DB
    R_Rep --> FS
    R_Doc --> FS
```

---

### 4.5 Revised Context (Level 0) & Level 1 DFD (`PO-04`, `D05` — Target Placement: P3 §2.3)

Resolves `D05` by ensuring **no unverified OCR output enters `D3 Biomarker Records`** without passing through explicit patient confirmation/editing (`P3`).

#### Level 0 Context DFD

```mermaid
flowchart LR
    Patient["Patient"]
    Physician["Physician"]
    Firebase["Firebase Auth / FCM"]

    System(("0.0<br/>HealthSync<br/>PHR System"))

    Patient -->|"Credentials/OTP, Report Scans,<br/>Confirmed/Edited Biomarkers"| System
    System -->|"Candidate OCR Rows, Trends,<br/>AI Triage + Disclaimer, Doctor Advice"| Patient

    Physician -->|"PMDC Credentials,<br/>Clinical Recommendations"| System
    System -->|"1-Page Clinical Summary,<br/>Patient Triage Queue"| Physician

    System <-->|"Token Verify / Push Dispatch"| Firebase
```

#### Level 1 DFD (HITL-Compliant Data Flows)

```mermaid
flowchart TB
    Patient["Patient"]
    Physician["Physician"]
    FCM["Firebase Auth / FCM"]

    P1(("1.0<br/>Auth, PIN &<br/>Scoped QR"))
    P2(("2.0<br/>Quality Gate &<br/>OCR Extraction"))
    P3(("3.0<br/>HITL Confirm,<br/>Edit & Flagging"))
    P4(("4.0<br/>Trends, Triage &<br/>Redundancy"))
    P5(("5.0<br/>Doctor Summary &<br/>Recommendations"))

    D1[("D1: Users & OTP<br/>(patients, doctors, otp)")]
    D2[("D2: Lab Reports & Scans<br/>(lab_reports + files)")]
    D3[("D3: Verified Biomarkers<br/>(biomarker_records)")]
    D4[("D4: Reference Standards<br/>(medical_references)")]
    D5[("D5: Recommendations<br/>(clinical_recommendations)")]

    Patient -->|"Phone/Email, OTP, PIN"| P1
    P1 <--> D1
    P1 <--> FCM
    P1 -->|"JWT + 24h QR Token"| Patient

    Patient -->|"Lab Report Image"| P2
    P2 -->|"Blurry Retake Error"| Patient
    P2 -->|"Save Scan + pending report"| D2
    P2 -->|"Uncommitted Candidate Rows"| Patient

    Patient -->|"confirm=true + Edited Values"| P3
    D4 -->|"Min/Max Bounds"| P3
    P3 -->|"Update status=verified"| D2
    P3 -->|"Commit Verified Records"| D3

    D2 & D3 & D4 --> P4
    P4 -->|"Trends, Delta Summary,<br/>Triage + Disclaimer, Redundancy"| Patient

    Physician -->|"PMDC Login"| P1
    D1 & D2 & D3 --> P5
    P4 -->|"Delta Summary"| P5
    P5 -->|"1-Page Summary (<5s)"| Physician
    Physician -->|"Clinical Notes & Follow-up"| P5
    P5 -->|"Persist Advice"| D5
    P5 -->|"Push Alert Payload"| FCM
    D5 -->|"Advice Timeline"| Patient
```

---

### 4.6 Revised Sequence Diagram — Report Upload, OCR, HITL Edit & Commit (`PO-04`, `D05`, `D08`)

Aligned with exact implemented routes (`POST /api/reports/upload`, `PUT /api/reports/{id}/verify`) and failure branches.

```mermaid
sequenceDiagram
    autonumber
    actor P as Patient (Flutter App)
    participant API as FastAPI (report_router)
    participant CV as OpenCV (image_preprocessor)
    participant OCR as OCR Service (ocr_service)
    participant DB as SQLAlchemy DB
    participant SQLite as Mobile SQLiteManager

    P->>API: POST /api/reports/upload (multipart: patient_id, file)
    API->>DB: Verify Patient exists
    alt Patient not found
        API-->>P: 404 Not Found
    end

    API->>CV: load_image_from_bytes() & check_image_legibility(threshold=85.0)
    alt Resolution < 500x500 OR Laplacian variance < 85.0
        CV-->>API: (False, blur_score, retake_msg)
        API-->>P: 400 Bad Request {error: "QualityGateFailed"}
    else Sharp image
        API->>API: Save scan to backend/uploads/reports/
        API->>DB: INSERT LabReport(verification_status='pending')
        API->>OCR: extract_biomarkers_from_image(img_cv)
        Note over OCR: Preprocess (Gray/CLAHE/Deskew) -> PaddleOCR<br/>(falls back to heuristic parser if engine unavailable)
        OCR-->>API: candidate_biomarkers[] (0 rows saved in BiomarkerRecord)
        API-->>P: 200 OK {report_id, status: "pending_verification", extracted_biomarkers[]}
    end

    Note over P: Patient reviews & edits candidate values in OcrVerifyScreen

    P->>API: PUT /api/reports/{report_id}/verify {confirm, edited_biomarkers[]}
    alt confirm == false
        API-->>P: 400 Bad Request (HITL NFR-C-01 enforced)
    else confirm == true
        API->>DB: BEGIN TRANSACTION
        API->>DB: DELETE prior BiomarkerRecord for report_id
        API->>DB: SELECT MedicalReference ranges & recalculate risk_flag
        API->>DB: INSERT verified BiomarkerRecord rows
        API->>DB: UPDATE LabReport SET verification_status='verified'
        alt DB error
            API->>DB: ROLLBACK
            API-->>P: 500 Internal Server Error
        else Success
            API->>DB: COMMIT
            API-->>P: 200 OK {verification_status: "verified", saved_records[]}
            P->>SQLite: cacheReports([verifiedReport]) (prunes to last 10)
        end
    end
```

---

### 4.7 Revised Activity Diagram — HITL Verification, Correction & Recalculation (`PO-04`, `D05`)

Resolves `D05` by explicitly modeling the edit → server-side recalculation → transactional commit loop instead of routing manual edits straight to storage.

```mermaid
flowchart TD
    Start(["Start: Patient Selects / Captures Lab Scan"]) --> Upload["POST /api/reports/upload"]
    Upload --> Decode{"Valid PNG/JPEG<br/>Decoded?"}
    Decode -->|No| Err422["Return 422 Unprocessable Entity<br/>Prompt Re-select"] --> EndFail(["End"])
    Decode -->|Yes| Blur{"Resolution >= 500x500<br/>AND Blur >= 85.0?"}
    Blur -->|No| Err400["Return 400 QualityGateFailed<br/>Prompt Retake in Good Light"] --> Start
    Blur -->|Yes| Pending["Save Image & Insert LabReport<br/>(status = 'pending')"]
    Pending --> Extract["Preprocess (CLAHE + Deskew)<br/>& Extract Candidate Biomarkers"]
    Extract --> Review["Display Editable Table in OcrVerifyScreen<br/>(Highlight Low-Confidence Rows)"]
    Review --> EditChoice{"Patient Edits<br/>Any Values?"}
    EditChoice -->|Yes| Modify["Update Value / Unit / Marker Name<br/>in ValidationUI"] --> ConfirmCheck
    EditChoice -->|No| ConfirmCheck{"Patient Taps<br/>Confirm & Save?"}
    ConfirmCheck -->|No / Cancel| Discard["Remain 'pending'<br/>0 Biomarkers Committed (NFR-C-01)"] --> EndCancel(["End"])
    ConfirmCheck -->|Yes| VerifyAPI["PUT /api/reports/{id}/verify<br/>(confirm = true, edited_biomarkers)"]
    VerifyAPI --> Recalc["Server Loads MedicalReference<br/>& Recalculates risk_flag for Every Row"]
    Recalc --> Commit["Transactional DB Commit:<br/>Insert BiomarkerRecords +<br/>Set LabReport = 'verified'"]
    Commit --> Cache["Cache Report in Mobile SQLite<br/>(Prune to Last 10 Reports)"]
    Cache --> Success(["Show UploadSuccessScreen &<br/>Refresh Dashboard / Trends"])
```

---

### 4.8 Implemented UI Navigation Inventory & Reconciled Project Plan Input (`PO-04`, `D09`–`D10`)

#### Verified Implemented Screens (Separated from Static HTML Mockups)

- **Flutter Mobile App (`mobile_app/lib/presentation/screens/` — 16 screens built into `HealthSync_Mobile.apk`):**
  1. `auth/onboarding_screen.dart` (English/Urdu toggle)
  2. `auth/login_screen.dart` (Phone number input → `/api/auth/send-otp`)
  3. `auth/otp_screen.dart` (6-digit SIM OTP → `/api/auth/verify-otp`)
  4. `auth/complete_profile_screen.dart` (New user profile form)
  5. `auth/pin_setup_screen.dart` (4-digit PIN setup → `/api/auth/complete-profile` / `/set-pin`)
  6. `auth/pin_lock_screen.dart` (Returning user PIN unlock → `/api/auth/pin-login`)
  7. `dashboard/patient_dashboard_screen.dart` (Live health score, alerts, sparklines, AI summary, offline fallback)
  8. `report/upload_source_screen.dart` (Camera vs Gallery selector)
  9. `report/camera_scan_screen.dart` (Camera viewfinder + multipart upload)
  10. `report/ocr_verify_screen.dart` (Editable HITL table + confirm + SQLite cache)
  11. `report/upload_success_screen.dart` (Post-commit confirmation)
  12. `trends/health_trends_screen.dart` (`fl_chart` interactive biomarker graphs)
  13. `timeline/health_timeline_screen.dart` (Chronological reports & recommendations timeline)
  14. `advice/doctor_recommendations_screen.dart` (Physician advice list)
  15. `sharing/qr_share_screen.dart` (24h scoped QR display with countdown)
  16. `profile/patient_profile_screen.dart` (Profile edit, cache clear, logout)
- **React Doctor Web Portal (`doctor_portal/src/pages/` — 4 pages built into `dist/`):**
  1. `DoctorLogin.jsx` (`/login`)
  2. `DoctorDashboard.jsx` (`/`, `/dashboard`)
  3. `ClinicalSummary.jsx` (`/summary`, `/summary/:id`)
  4. `AddRecommendation.jsx` (`/recommendations`, `/recommendations/:id`)

#### Reconciled Sprint Baseline for Microsoft Office Gantt Creation (`P3 §6`, `D09`–`D10`)

*(Team must confirm exact start/end dates in `F01`/`F06`/`F07` before exporting the editable Microsoft Office Gantt chart required by P3 §6.)*

| Sprint | Epic | Scope & Stories | Feature Pts | Setup/QA Pts | Codebase Status (as of `2026-12-02`) |
|---|---|---|---:|---:|---|
| **Sprint 0** | `EP-00` | Architecture, DB Schema, 42 References, 55 Synthetic Reports | 0 | 10 | Implemented (needs `002_reconciled_schema.sql` sync) |
| **Sprint 1** | `EP-01` | Auth (Firebase/JWT, SIM OTP + PIN), RBAC, QR Linking (`US-01`–`US-04`) | 11 | 0 | Implemented (needs RBAC wiring on non-auth routes & web login/QR fix) |
| **Sprint 2** | `EP-02` | Camera/OpenCV Gate, PaddleOCR, HITL Verify (`US-05`–`US-07`) | 21 | 0 | Implemented (needs PaddlePaddle runtime fix & `DEF-01` critical-threshold fix) |
| **Sprint 3** | `EP-03` | Unit Norm, Risk Flags, Trends, Delta Summary (`US-08`–`US-10`) | 18 | 0 | Implemented & verified |
| **Sprint 4** | `EP-04` | AI Triage `.pkl`, 30-Day Redundancy, React Doctor Portal (`US-11`–`US-14`) | 24 | 0 | Implemented (needs UI hook for `/api/redundancy/check` & `/api/triage`) |
| **Sprint 5** | `EP-05` | Doctor Recommendations, FCM Alerts, Privacy Purge, SQLite Cache (`US-15`–`US-17`) | 11 | 0 | Implemented (FCM in simulation mode; needs `DEF-04` file-purge path fix) |
| **Sprint 6** | `EP-06` | Automated Pytest/E2E, Run Scripts, APK Build, Final Hardening (`TC-01`–`TC-12`) | 0 | 10 | In Progress (`27/28` pytest pass; `1/1` flutter smoke pass; `TC-11` & multi-author git PRs pending) |
| **Total** | **7 Epics** | **17 User Stories + Setup & QA** | **85** | **20** | **105 Total Points (Reconciled)** |

#### Before / After Diagram Change Register (`PO-04` Closure Evidence)

| Diagram | P2 Defect (`A02`–`A03`, `D04`–`D08`, `PO-02`–`PO-04`) | Change Applied in Section 4 Above |
|---|---|---|
| **ERD** | Aspect-ratio distorted (70%), overlapped Figure 8 caption, missing `otp_verifications` & 7 ORM columns, ambiguous `Biomarker_Record → Medical_Reference` link. | Rebuilt in editable Mermaid with all 7 server tables + 2 mobile SQLite tables, exact PK/UK/FK, CHECK constraints, and explicit logical-match notation. |
| **Class Diagram** | Conceptual domain nouns only (no types, no methods, no multiplicities); mismatched names (`Diagnostic Report`, `Biomarker Result`). | Rebuilt from real code (`models.py`, services, `SQLiteManager`) with typed fields, methods, multiplicities, and explicit P2-to-Code mapping table. |
| **Use Case Diagram** | Internal OCR/ML/DB components shown as actors; caregiver scope conflicted with P2 deferral. | Single platform boundary; true external actors only (Patient, Physician, Firebase, Android SmsManager); caregiver scope excluded pending `F26`. |
| **Architecture** | `React / Flutter Web` undecided; SQLite visually linked to core server; omitted SIM OTP channel. | Locked to React 18 + Vite; SQLite bound exclusively to Flutter Mobile App; added `SmsManager`, local vs Supabase storage distinction, and actual FastAPI routers. |
| **DFD (L0 & L1)** | Level 1 DFD bypassed patient HITL confirmation straight to storage. | Added explicit Process `3.0 HITL Confirm, Edit & Flagging` gating all writes to `D3 Biomarker Records`. |
| **Sequence & Activity** | Route mismatch (`/uploadReport` vs `/reports/upload` vs `/api/reports/upload`); edits skipped recalculation. | Standardized on `/api/reports/upload` and `PUT /api/reports/{id}/verify`; added failure branches (`400`/`422`/`500`) and server-side risk-flag recalculation. |

---

## Part 5 — Audit Closure Tracker (`F01`–`F27`), Bibliography Corrections (`D12`) & Pre-Drafting Action Plan

### 5.1 Complete Missing Information Register (`F01`–`F27`) — Closure Status

| ID | Required Information / Evidence | Status After Repo Audit | Owner / Remaining Action |
|---|---|---|---|
| **F01** | Phase 3 reporting cut-off date & mapping of project Sprints 0–6 to P3 template Sprints 1–4. | **OPEN (Team Decision)** | Team/Supervisor to confirm mapping (e.g., Sprints 1–2 completed vs Sprints 3–4 planned, or reporting actual Sprints 1–6). |
| **F02** | Submission rubric, deadline, format, signature process, approval for P3 template anomalies (`FYP Phase II` footer, A4/Letter mix, SRS wording). | **OPEN (Supervisor/Admin)** | Confirm with FYP Coordinator / Dr. Rabia Tehseen. |
| **F03** | Final Phase 3 version number, team role assignments (Scrum Master vs Developers), authoritative P2 version. | **PARTIAL** | Repo lists Sufyan Ilyas, Arham Zakir, Umair Ali; confirm official Scrum Master & final version #. |
| **F04** | Original Phase 2 SDS feedback **screenshot**, assessment date, closure instructions. | **OPEN (Team Asset)** | Capture original portal/sheet screenshot of Dr. Rabia Tehseen's Phase 2 feedback. |
| **F05** | Feature-by-feature status (US-01–US-17 & NFRs) with evidence. | **CLOSED (Codebase)** | Completed in **Part 1** above; attach PO acceptance sign-off. |
| **F06** | Actual Sprint 1–2 dates, original commitments, delivered velocity, carry-forward records. | **OPEN (Team Records)** | Reconcile historical P1/P2/Jira dates against real execution calendar. |
| **F07** | Approved Sprint 3–4 goals, dates, backlog allocation, assignees, current Kanban board snapshot. | **PARTIAL** | Backlog & assignees extracted from `healthsync_jira_import.csv`; capture dated Jira/Trello board screenshot. |
| **F08** | Sprint & Phase Retrospective records (Appendix B Tables T11–T17), rotating facilitator, previous actions. | **OPEN (Team Records)** | Team to record genuine Sprint 1–2 / Phase 2 retrospective items, owners, and supervisor attendance. |
| **F09** | Authenticated SDP meeting report (Table T18), dates, attendance, advisor signatures, clarification of June 2026 notes. | **OPEN (Supervisor Sign-off)** | Compile real meeting dates/agendas and obtain advisor signature. |
| **F10** | Git repository, branches, commits, PR reviews, multi-member contributions. | **PARTIAL (Gap Flagged)** | Repo audited in **§3.5**; team must create feature branches & PRs from all 3 members before submission. |
| **F11** | Final frontend stack, SDK versions, deployment target, Firebase/Supabase roles. | **CLOSED (Codebase)** | Completed in **§2.1** (React 18 + Vite confirmed; Flutter + FastAPI + SQLite/Supabase). |
| **F12** | QR replacement for Dynamic Links, auth/token contract, consent & RBAC rules. | **CLOSED (Codebase)** | Completed in **§2.2** (24h stateless JWT URL replaces Dynamic Links; RBAC gaps logged for hardening). |
| **F13** | Actual SQL DDL, migrations, seed files, constraints/indexes, data dictionary, D06 disposition. | **CLOSED (Codebase)** | Completed in **§2.4** (7 server tables + 2 mobile SQLite tables + `002_reconciled_schema.sql` DDL). |
| **F14** | Supported lab formats, image limits, OCR preprocessing/parsing & evaluation images. | **PARTIAL (Defect Logged)** | Documented in **§2.5** (55 PNGs/5 labs); requires PaddlePaddle install & live OCR CER run (`DEF-02`). |
| **F15** | Reference ranges, age/gender applicability, units, critical thresholds, review authority. | **CLOSED (Codebase)** | Documented in **§2.5** (42 markers, 6 unit conversions, Hb/Creatinine gender rules, `DEF-01` threshold fix). |
| **F16** | ML dataset, features, labels, split/CV, model artifact, confidence meaning. | **CLOSED (Codebase)** | Documented in **§2.5** (`triage_tree.pkl`, 255 synthetic rows, 15 features, 7 classes, `96.08% ± 2.77%` 5-fold CV). |
| **F17** | Upload/staging/verification lifecycle, correction & recalculation rules, rollback handling. | **CLOSED (Codebase)** | Documented in **§2.6**, **§4.6**, **§4.7**. |
| **F18** | Offline read/write scope, cache contents, sync policy, logout cleanup & deletion behavior. | **CLOSED (Codebase)** | Documented in **§2.6** (`SQLiteManager` 10-report cap, `NetworkService`, `clearAuth()`, `DEF-04` disk cleanup fix). |
| **F19** | Recommendation authoring, FCM dispatch, token registration, read-receipt status. | **CLOSED (Codebase)** | Documented in **§2.6** (FCM simulation vs prod; no token-reg endpoint or read receipts yet). |
| **F20** | Unit-test framework, IDs/counts, run date, pass/fail outputs. | **CLOSED (Live Run)** | Completed in **§3.2** & **§3.4** (`27/28` pytest pass, `1` logged defect; `1/1` flutter test; Vite build pass). |
| **F21** | Integration order, scenarios, expected/actual results, linked defects & fixes. | **CLOSED (Live Run)** | Completed in **§3.3** (P3 Table T09 + `DEF-01`–`DEF-04` register). |
| **F22** | OCR/ML benchmarks, latency measurements, security/UAT results & limitations. | **PARTIAL** | `NFR-P-03` (`41.5ms`) & ML 5-fold CV (`96.08%`) measured; real PaddleOCR CER & UAT sessions still needed. |
| **F23** | Phase 1 user research instruments, anonymized responses (18 patients / 38 survey / 7 doctors). | **OPEN (Team Records)** | Attach raw/anonymized Google Forms export, interview notes, and calculation sheet—or revise P1 §1.1 claims. |
| **F24** | Verified references & claim-to-reference mapping for remaining bibliography. | **PARTIAL** | Corrected `[5]`, `[10]`, `[12]` below; team to verify remaining citations. |
| **F25** | Editable diagram sources & editable Microsoft Office Gantt source. | **PARTIAL** | All 8 editable Mermaid diagram sources provided in **Part 4**; team to build MS Office Gantt from **§4.8**. |
| **F26** | Formal approval records for scope deferrals (caregiver multi-profile, >3 lab formats, modified ACs). | **OPEN (Supervisor Sign-off)** | Obtain written/minuted PO approval for deferred items. |
| **F27** | Dated, de-identified running-system screenshots tied to build `0a2a776`. | **OPEN (Team Capture)** | Capture live screenshots from Android APK + React Portal (`localhost:5173`) and label separately from mockups. |

### 5.2 Ready-to-Use Corrected Bibliography Entries (`D12`, P3 Chapter 7)

Replace the three misattributed entries carried from P1/P2 with these verified records:

- **`[5]`** Ajami, S., & Bagheri-Tadi, T. (2013). Barriers for Adopting Electronic Health Records (EHRs) by Physicians. *Acta Informatica Medica*, 21(2), 129–134. Available at: https://pubmed.ncbi.nlm.nih.gov/24058254/
- **`[10]`** Sheikh, J. A., et al. (2025). *(Verify exact article title from PubMed record 41080996 before final print)*. *Asian Bioethics Review*, 17(4), 697–716. Available at: https://pubmed.ncbi.nlm.nih.gov/41080996/
- **`[12]`** Ittefaq, M., & Iqbal, A. (2018). Digitization of the health sector in Pakistan: Challenges and opportunities to online health communication: A case study of MARHAM social and mobile media. *Digital Health*, 4, 2055207618789281. Available at: https://pubmed.ncbi.nlm.nih.gov/30057774/

*(Note: Verify all remaining references in P1 §7 / P2 §14 against their primary DOIs/URLs before finalizing Chapter 7.)*

### 5.3 Prioritized Pre-Drafting Action Plan (Top 6 Engineering Fixes to Reach 100% Green)

1. **Fix `DEF-01` (`report_router.py:178–191`):** Delegate risk-flag calculation in `verify_and_commit_report` to `triage_service.evaluate_risk_flag()` → turns backend pytest to **28/28 PASSED (100%)**.
2. **Fix `DEF-02` (`ocr_service.py:58` + `.venv`):** Install `paddlepaddle` and replace deprecated `use_angle_cls`/`show_log` arguments → measure genuine PaddleOCR CER across the 55 synthetic PNGs.
3. **Wire RBAC & Fix `DEF-03`/`DEF-04`:** Add `Depends(get_current_user)`/`require_role(...)` to non-auth routers, fix React `client.js` login (`role: "doctor"`, `jwt`), add `/patient/:id` QR redemption route in `App.jsx`, and fix `account_router.py` disk path deletion.
4. **Sync PostgreSQL Migration (`002_reconciled_schema.sql`):** Commit the SQL DDL from **§2.4** so PostgreSQL migrations match `models.py`.
5. **Add Automated `TC-11` Offline Cache Test:** Add a `sqflite_common_ffi` unit test in `mobile_app/test/` verifying 10-report caching, pruning, and offline readback.
6. **Establish Real Multi-Member Git Evidence (`F10`):** Have Sufyan Ilyas, Arham Zakir, and Umair Ali each open feature branches and reviewed Pull Requests on GitHub for the fixes and documentation updates above, then collect team-only governance items (`F01`–`F04`, `F06`, `F08`–`F09`, `F23`, `F26`–`F27`) before drafting the final Phase 3 `.docx`.
