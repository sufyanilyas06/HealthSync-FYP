# HealthSync — AI-Powered Personal Health Record (PHR) Ecosystem

**Group ID:** S26CS013 | **Product Owner:** Dr. Rabia Tehseen

HealthSync is an AI-powered Personal Health Record (PHR) ecosystem engineered for Pakistan's diagnostic landscape. It converts paper-based lab reports into normalized longitudinal health records using PaddleOCR, Human-in-the-Loop (HITL) verification, clinical reference evaluation, longitudinal trend tracking, and Decision-Tree specialty triage.

## Project Structure

- `backend/` — FastAPI REST API, SQLAlchemy ORM models, SIM OTP & 4-Digit PIN auth, PaddleOCR ingestion pipeline, AI Triage Decision Tree classifier (`triage_tree.pkl`), and pytest test suite.
- `mobile_app/` — Flutter Patient Mobile App with native Android SIM OTP dispatch (`SmsManager`), 4-Digit persistent PIN lock, camera report scanner, HITL verification screen, interactive biomarker trend charts (`fl_chart`), health timeline, QR sharing, and offline SQLite cache.
- `doctor_portal/` — React 18 + Vite Physician Web Portal featuring clinical dashboard, 1-page patient summary, and clinical recommendation authoring with FCM notifications.
- `docs/` & `ui_templates/` — SDS documentation and reference UI prototypes.
- `ARCHITECTURE.md` & `MODULES_STATE.md` — Full system architecture, API specifications, and sprint tracker.

## Quick Start

### Windows
```bat
run_all.bat
```

### Linux / macOS
```bash
chmod +x run_all.sh
./run_all.sh
```

### Manual Setup
1. **Backend (FastAPI):**
   ```bash
   cd backend
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
2. **Doctor Web Portal (React + Vite):**
   ```bash
   cd doctor_portal
   npm install
   npm run dev
   ```
3. **Patient Mobile App (Flutter):**
   ```bash
   cd mobile_app
   flutter pub get
   flutter run
   ```
