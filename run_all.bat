@echo off
TITLE HealthSync - Unified Multi-Platform Launcher

echo ===============================================================================
echo                HEALTHSYNC DIGITAL HEALTH PHR & CLINICAL PLATFORM
echo          Unified Local Development Launcher (SDS Phase II, Section 11)
echo ===============================================================================
echo.

REM 1. Check Python Virtual Environment
if not exist ".venv\Scripts\activate.bat" (
    echo [ERROR] Virtual environment (.venv) not found!
    echo Please create it first: python -m venv .venv ^&^& .venv\Scripts\pip install -r backend\requirements.txt
    pause
    exit /b 1
)

echo [1/3] Launching FastAPI Backend Server (Uvicorn)...
start "HealthSync Backend API" cmd /k "call .venv\Scripts\activate.bat && cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"

timeout /t 2 /nobreak >nul

REM 2. Check and Launch React Doctor Portal
echo [2/3] Launching React Doctor Web Portal (Vite)...
if not exist "doctor_portal\node_modules" (
    echo [INFO] Installing Doctor Portal npm dependencies...
    start "HealthSync Doctor Portal Setup" /wait cmd /c "cd doctor_portal && npm install"
)
start "HealthSync Doctor Portal" cmd /k "cd doctor_portal && npm run dev"

timeout /t 2 /nobreak >nul

echo [3/3] System Services Online!
echo ===============================================================================
echo   ACTIVE SERVICES:
echo   - Backend REST API:        http://127.0.0.1:8000
echo   - Swagger API Docs:        http://127.0.0.1:8000/docs
echo   - React Doctor Portal:     http://localhost:5173
echo ===============================================================================
echo.
echo   MOBILE APP LAUNCH INSTRUCTIONS (Flutter):
echo   -----------------------------------------------------------------------------
echo   To run the Patient Mobile Application on an Android Emulator or Physical Device:
echo     1. Open a new terminal / command prompt.
echo     2. Navigate to mobile directory:   cd mobile_app
echo     3. Fetch Flutter packages:         flutter pub get
echo     4. Run on target device:           flutter run
echo.
echo   To run Mobile App in Google Chrome for rapid UI testing:
echo     cd mobile_app ^&^& flutter run -d chrome
echo ===============================================================================
echo Press any key to exit this launcher window (background servers will stay open).
pause >nul
@echo on
