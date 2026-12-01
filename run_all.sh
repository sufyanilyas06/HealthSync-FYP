#!/usr/bin/env bash
# ===============================================================================
#                HEALTHSYNC DIGITAL HEALTH PHR & CLINICAL PLATFORM
#          Unified Local Development Launcher (SDS Phase II, Section 11)
# ===============================================================================

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT"

echo "==============================================================================="
echo "                HEALTHSYNC DIGITAL HEALTH PHR & CLINICAL PLATFORM"
echo "          Unified Local Development Launcher (SDS Phase II, Section 11)"
echo "==============================================================================="
echo ""

# 1. Activate Python virtualenv & Start Backend
echo "[1/3] Starting FastAPI Backend API (Port 8000)..."
if [ -d ".venv" ]; then
    source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate 2>/dev/null
else
    echo "[ERROR] Python .venv virtual environment not found in $PROJECT_ROOT"
    exit 1
fi

(cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload) &
BACKEND_PID=$!
echo "Backend running on PID $BACKEND_PID (http://0.0.0.0:8000)"

# 2. Start React Doctor Web Portal
echo "[2/3] Starting React Doctor Web Portal (Vite, Port 5173)..."
if [ ! -d "doctor_portal/node_modules" ]; then
    echo "Installing Doctor Portal npm dependencies..."
    (cd doctor_portal && npm install)
fi

(cd doctor_portal && npm run dev) &
PORTAL_PID=$!
echo "Doctor Portal running on PID $PORTAL_PID (http://localhost:5173)"

echo ""
echo "==============================================================================="
echo "  ACTIVE SERVICES:"
echo "  - Backend REST API:        http://127.0.0.1:8000"
echo "  - Interactive Swagger Docs: http://127.0.0.1:8000/docs"
echo "  - Doctor Web Portal:       http://localhost:5173"
echo "==============================================================================="
echo ""
echo "  MOBILE APP LAUNCH INSTRUCTIONS (Flutter):"
echo "  -----------------------------------------------------------------------------"
echo "  To launch the Patient Mobile App on Emulator / Connected Device:"
echo "    1. cd mobile_app"
echo "    2. flutter pub get"
echo "    3. flutter run"
echo ""
echo "  To run Mobile App in Chrome for UI preview:"
echo "    cd mobile_app && flutter run -d chrome"
echo "==============================================================================="
echo "Press Ctrl+C to terminate all services."

trap "kill $BACKEND_PID $PORTAL_PID 2>/dev/null; exit 0" SIGINT SIGTERM
wait
