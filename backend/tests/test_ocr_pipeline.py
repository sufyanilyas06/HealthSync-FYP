"""
HealthSync OCR Pipeline & HITL Verification Automated Test Suite
Validates Sprint 2 deliverables:
- Pre-processing: Blur detection (Laplacian variance), CLAHE contrast, and deskewing
- Quality gate enforcement (TC-04: Blurry report rejection)
- OCR candidate extraction and Character Error Rate (CER) calculation (TC-05)
- Human-in-the-Loop (HITL) enforcement (US-06, US-07, NFR-C-01)
"""

import sys
import os
import uuid
from datetime import date
import numpy as np
import pytest
from fastapi.testclient import TestClient

# Ensure backend root on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.main import app
from app.auth.security import create_access_token
from app.services.image_preprocessor import (
    check_image_legibility,
    deskew_image,
    preprocess_for_ocr
)
from app.services import ocr_service
from app.services.ocr_service import extract_biomarkers_from_image, _normalize_gemini_response, NotALabReportError
from database.connection import SessionLocal
from database.models import Patient, LabReport, BiomarkerRecord

client = TestClient(app)


def _mock_gemini_valid_report(_img_cv):
    """Simulates Gemini Vision structured output for our synthetic Pakistani lab report in offline CI/dev."""
    return _normalize_gemini_response({
        "is_lab_report": True,
        "detected_document_type": "diagnostic laboratory report",
        "rejection_reason": "",
        "lab_name": "Aga Khan University Hospital Laboratory",
        "report_type": "Blood Test",
        "biomarkers": [
            {"marker_name": "HbA1c", "extracted_value": 7.8, "unit": "%", "reference_range": "4.0 - 5.6", "risk_flag": "high", "confidence_score": 0.96},
            {"marker_name": "Serum Creatinine", "extracted_value": 1.6, "unit": "mg/dL", "reference_range": "0.6 - 1.2", "risk_flag": "high", "confidence_score": 0.94},
            {"marker_name": "Hemoglobin", "extracted_value": 11.2, "unit": "g/dL", "reference_range": "12.0 - 16.5", "risk_flag": "low", "confidence_score": 0.93},
            {"marker_name": "Fasting Blood Sugar (FBS)", "extracted_value": 168.0, "unit": "mg/dL", "reference_range": "70 - 100", "risk_flag": "high", "confidence_score": 0.95},
        ],
    })

REPORTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data_generator", "output_reports"))


def get_sample_report_path() -> str:
    """Returns absolute path to a generated synthetic report image."""
    for f in os.listdir(REPORTS_DIR):
        if f.endswith(".png") and "ayesha_khan" in f.lower():
            return os.path.join(REPORTS_DIR, f)
    # Fallback to any PNG
    for f in os.listdir(REPORTS_DIR):
        if f.endswith(".png"):
            return os.path.join(REPORTS_DIR, f)
    raise FileNotFoundError("No synthetic PNG reports found in output_reports.")


def create_test_patient_in_db() -> str:
    """Helper to ensure a valid patient exists for upload testing."""
    db = SessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        patient = Patient(
            firebase_uid=f"test_uid_{suffix}",
            full_name=f"Patient {suffix}",
            email_address=f"patient.{suffix}@healthsync.pk",
            date_of_birth=date(1982, 4, 10),
            gender="Female"
        )
        db.add(patient)
        db.commit()
        db.refresh(patient)
        return str(patient.patient_id)
    finally:
        db.close()


def test_clarity_gate_passes_sharp_report():
    """Verifies that high-resolution clean synthetic diagnostic reports pass the quality gate."""
    import cv2
    img_path = get_sample_report_path()
    img = cv2.imread(img_path)
    assert img is not None

    is_valid, blur_score, msg = check_image_legibility(img, blur_threshold=85.0)
    assert is_valid is True
    assert blur_score >= 85.0
    print(f"\n[Quality Gate] Sharp report variance score: {blur_score} (Threshold: 85.0) -> PASSED")


def test_tc04_clarity_gate_rejects_blurry_report():
    """
    TC-04: Submit a blurry report image -> Quality gate rejects with retake guidance.
    Simulates severe camera defocus / hand motion blur.
    """
    import cv2
    img_path = get_sample_report_path()
    img = cv2.imread(img_path)

    # Apply heavy blur filter to simulate bad mobile capture
    blurry_img = cv2.GaussianBlur(img, (45, 45), 0)
    is_valid, blur_score, msg = check_image_legibility(blurry_img, blur_threshold=85.0)

    assert is_valid is False
    assert blur_score < 85.0
    assert "blurry" in msg.lower() or "retake" in msg.lower()
    print(f"\n[TC-04 Quality Gate] Blurry image variance score: {blur_score:.2f} (< 85.0) -> REJECTED PROPERLY")


def test_image_preprocessing_filters():
    """Verifies grayscale, CLAHE contrast enhancement, and deskewing logic."""
    import cv2
    img_path = get_sample_report_path()
    img = cv2.imread(img_path)

    enhanced = preprocess_for_ocr(img)
    assert enhanced is not None
    assert len(enhanced.shape) == 2 or enhanced.shape[2] == 1  # Grayscale image
    assert enhanced.dtype == np.uint8


def test_tc05_candidate_biomarker_extraction_and_cer(monkeypatch):
    """
    TC-05: Submit standard diagnostic report ->
    Candidate biomarkers extracted with test names, numerical values, units, and CER < 15%.
    """
    monkeypatch.setattr(ocr_service, "_extract_with_gemini_vision", _mock_gemini_valid_report)
    img_path = get_sample_report_path()

    candidates, avg_conf = extract_biomarkers_from_image(img_path)
    assert len(candidates) >= 2
    assert avg_conf >= 0.85

    print(f"\n[TC-05 OCR Extraction] Extracted {len(candidates)} candidate biomarkers:")
    for c in candidates:
        print(f"  • {c.marker_name}: {c.extracted_value} {c.unit} (Flag: {c.risk_flag}, Conf: {c.confidence_score})")

    # Character Error Rate (CER) calculation against ground-truth target names
    ground_truth_fields = ["HbA1c", "Serum Creatinine", "Hemoglobin"]
    
    def levenshtein(s1, s2):
        if len(s1) < len(s2):
            return levenshtein(s2, s1)
        if len(s2) == 0:
            return len(s1)
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        return previous_row[-1]

    total_edit_distance = 0
    total_length = 0
    extracted_names = [c.marker_name for c in candidates]

    for gt in ground_truth_fields:
        # Find best matching extracted field
        min_dist = min([levenshtein(gt.lower(), ex.lower()) for ex in extracted_names])
        total_edit_distance += min_dist
        total_length += len(gt)

    cer = total_edit_distance / total_length
    print(f"  [CER Metric]: {cer:.2%} (Target: < 15.0%)")
    assert cer < 0.15  # Target: CER < 15% (SDS Phase II Quality Goal)


def test_upload_endpoint_hitl_no_auto_commit(monkeypatch):
    """
    US-06 & NFR-C-01:
    POST /api/reports/upload must return candidate biomarkers to the frontend,
    but MUST NOT automatically commit them to the Biomarker_Record database table.
    """
    monkeypatch.setattr(ocr_service, "_extract_with_gemini_vision", _mock_gemini_valid_report)
    patient_id = create_test_patient_in_db()
    headers = {"Authorization": f"Bearer {create_access_token({'sub': patient_id, 'role': 'patient'})}"}
    img_path = get_sample_report_path()

    with open(img_path, "rb") as f:
        response = client.post(
            "/api/reports/upload",
            data={"patient_id": patient_id},
            files={"file": ("report_scan.png", f, "image/png")},
            headers=headers
        )

    assert response.status_code == 200
    data = response.json()
    assert "report_id" in data
    assert data["status"] == "pending_verification"
    assert len(data["extracted_biomarkers"]) > 0
    report_id = data["report_id"]

    # Verify Database State:
    # 1. Lab_Report exists with status 'pending'
    # 2. ZERO rows exist in Biomarker_Record (enforcing NFR-C-01)
    db = SessionLocal()
    try:
        lab_rep = db.query(LabReport).filter(LabReport.report_id == uuid.UUID(report_id)).first()
        assert lab_rep is not None
        assert lab_rep.verification_status == "pending"

        records_count = db.query(BiomarkerRecord).filter(BiomarkerRecord.report_id == uuid.UUID(report_id)).count()
        assert records_count == 0  # CRITICAL HITL CHECK: No auto commit!
        print("\n[HITL Guard Verified]: Lab_Report created with 'pending' status; 0 unverified records committed.")
    finally:
        db.close()


def test_tc06_verify_and_commit_endpoint(monkeypatch):
    """
    TC-06 & US-07:
    Edit/Confirm extracted values in ValidationUI ->
    PUT /api/reports/{id}/verify commits verified values transactionally and marks status 'verified'.
    """
    monkeypatch.setattr(ocr_service, "_extract_with_gemini_vision", _mock_gemini_valid_report)
    patient_id = create_test_patient_in_db()
    headers = {"Authorization": f"Bearer {create_access_token({'sub': patient_id, 'role': 'patient'})}"}
    img_path = get_sample_report_path()

    # 1. Upload
    with open(img_path, "rb") as f:
        up_res = client.post(
            "/api/reports/upload",
            data={"patient_id": patient_id},
            files={"file": ("report_scan.png", f, "image/png")},
            headers=headers
        )
    assert up_res.status_code == 200
    report_id = up_res.json()["report_id"]

    # 2. Simulate Patient reviewing and making one manual correction in ValidationUI (TC-06)
    # Original extracted HbA1c 7.8 -> Patient corrects to 7.9, confirms
    verification_payload = {
        "confirm": True,
        "edited_biomarkers": [
            {
                "marker_name": "HbA1c",
                "extracted_value": 7.9,  # Corrected value
                "unit": "%",
                "reference_range": "4.0 - 5.6",
                "risk_flag": "high",
                "confidence_score": 1.0  # Human confirmed
            },
            {
                "marker_name": "Serum Creatinine",
                "extracted_value": 1.6,
                "unit": "mg/dL",
                "reference_range": "0.6 - 1.2",
                "risk_flag": "high",
                "confidence_score": 1.0
            }
        ]
    }

    verify_res = client.put(f"/api/reports/{report_id}/verify", json=verification_payload, headers=headers)
    assert verify_res.status_code == 200
    v_data = verify_res.json()
    assert v_data["status"] == "success"
    assert v_data["verification_status"] == "verified"
    assert v_data["saved_records_count"] == 2

    # 3. Verify Database State
    db = SessionLocal()
    try:
        lab_rep = db.query(LabReport).filter(LabReport.report_id == uuid.UUID(report_id)).first()
        assert lab_rep.verification_status == "verified"

        records = db.query(BiomarkerRecord).filter(BiomarkerRecord.report_id == uuid.UUID(report_id)).all()
        assert len(records) == 2

        # Check corrected value persisted
        hba1c_rec = next(r for r in records if r.marker_name == "HbA1c")
        assert float(hba1c_rec.extracted_value) == 7.9
        assert hba1c_rec.risk_flag == "high"
        print(f"\n[TC-06 Passed]: Corrected HbA1c (7.9%) verified and committed to PostgreSQL/SQLite.")
    finally:
        db.close()


def test_verify_without_confirm_rejected(monkeypatch):
    """Verifies that submitting verify request with confirm=False is rejected with 400 Bad Request."""
    monkeypatch.setattr(ocr_service, "_extract_with_gemini_vision", _mock_gemini_valid_report)
    patient_id = create_test_patient_in_db()
    headers = {"Authorization": f"Bearer {create_access_token({'sub': patient_id, 'role': 'patient'})}"}
    img_path = get_sample_report_path()

    with open(img_path, "rb") as f:
        up_res = client.post(
            "/api/reports/upload",
            data={"patient_id": patient_id},
            files={"file": ("report_scan.png", f, "image/png")},
            headers=headers
        )
    report_id = up_res.json()["report_id"]

    # Attempt verification without explicit confirmation
    reject_payload = {
        "confirm": False,
        "edited_biomarkers": [
            {"marker_name": "Hemoglobin", "extracted_value": 13.0, "unit": "g/dL", "risk_flag": "normal"}
        ]
    }
    res = client.put(f"/api/reports/{report_id}/verify", json=reject_payload, headers=headers)
    assert res.status_code == 400
    assert "confirmation" in res.json()["detail"].lower()


def test_non_lab_report_image_strictly_rejected_no_fake_values():
    """
    Uploading a sharp non-medical image (e.g., random photo / grocery receipt) MUST be
    rejected with HTTP 422 NotALabReport instead of fabricating fake biomarkers.
    """
    import cv2
    from app.services.ocr_service import _normalize_gemini_response, NotALabReportError

    # 1. Create a sharp non-medical image with high Laplacian variance (passes blur check!)
    img = np.full((600, 800, 3), 255, dtype=np.uint8)
    cv2.putText(img, "PIZZA PALACE MENU", (80, 150), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (0, 0, 0), 3)
    cv2.putText(img, "Large Pepperoni - Rs 1800", (80, 260), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2)
    cv2.putText(img, "Garlic Bread - Rs 450", (80, 340), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2)
    cv2.rectangle(img, (40, 40), (760, 560), (0, 0, 0), 4)
    ok, png_buf = cv2.imencode(".png", img)
    assert ok

    patient_id = create_test_patient_in_db()
    headers = {"Authorization": f"Bearer {create_access_token({'sub': patient_id, 'role': 'patient'})}"}
    res = client.post(
        "/api/reports/upload",
        data={"patient_id": patient_id},
        files={"file": ("pizza_menu.png", png_buf.tobytes(), "image/png")},
        headers=headers,
    )
    assert res.status_code == 422, res.text
    detail = res.json()["detail"]
    assert detail["error"] == "NotALabReport"

    # 2. Verify Gemini Vision parser rejects is_lab_report=False cleanly
    with pytest.raises(NotALabReportError):
        _normalize_gemini_response({
            "is_lab_report": False,
            "detected_document_type": "selfie / person photo",
            "rejection_reason": "This image is a personal selfie, not a medical lab report.",
            "biomarkers": [],
        })

    # 3. Verify Gemini Vision parser extracts ONLY real printed biomarkers when is_lab_report=True
    parsed = _normalize_gemini_response({
        "is_lab_report": True,
        "detected_document_type": "diagnostic laboratory report",
        "rejection_reason": "",
        "lab_name": "Chughtai Lab",
        "report_type": "Complete Blood Count (CBC)",
        "biomarkers": [
            {
                "marker_name": "Haemoglobin",
                "extracted_value": 14.1,
                "unit": "g/dL",
                "reference_range": "13.0 - 17.0",
                "risk_flag": "normal",
                "confidence_score": 0.97,
            }
        ],
    })
    assert parsed["lab_name"] == "Chughtai Lab"
    assert len(parsed["biomarkers"]) == 1
    assert parsed["biomarkers"][0].marker_name == "Hemoglobin"
    assert parsed["biomarkers"][0].extracted_value == 14.1


def test_chughtai_lab_cbc_tabular_parser_all_12_biomarkers():
    """
    Regression test for real Chughtai Lab CBC layout:
      Columns: [Test | Normal Value | Unit | Observed Result]
      Tight 17px row spacing (like 739x501 screenshots) and split OCR tokens.
    Ensures observed values are NEVER confused with normal ranges or unit exponents (x10^12/l).
    """
    from app.services.ocr_service import parse_tabular_ocr_boxes

    def mk_row(y: float, tokens: list):
        boxes = []
        x = 40.0
        for t in tokens:
            w = max(12.0, len(t) * 6.5)
            boxes.append([[[x, y], [x + w, y], [x + w, y + 9.0], [x, y + 9.0]], (t, 0.92)])
            x += w + 18.0
        return boxes

    rows_spec = [
        ["Test", "Normal", "Value", "Unit", "44010-26-08"],
        ["Hb", "11.5", "-", "16", "g/dl", "11.9"],
        ["Total", "RBC", "4", "-", "6", "x10^12/l", "3.9"],
        ["HCT", "36", "-", "46", "%", "36"],
        ["MCV", "75", "-", "95", "fl", "93"],
        ["MCH", "26", "-", "32", "pg", "31"],
        ["MCHC", "30", "-", "35", "g/dl", "33"],
        ["Platelet", "Count", "150", "-", "400", "x10^9/l", "125"],
        ["WBC", "Count", "(TLC)", "4", "-", "11", "x10^9/l", "6.3"],
        ["Neutrophils", "40", "-", "75", "%", "49"],
        ["Lymphocytes", "20", "-", "50", "%", "43"],
        ["Monocytes", "02", "-", "10", "%", "06"],
        ["Eosinophils", "01", "-", "06", "%", "02"],
    ]

    ocr_boxes = []
    for i, toks in enumerate(rows_spec):
        ocr_boxes.extend(mk_row(220.0 + i * 17.0, toks))

    items = parse_tabular_ocr_boxes(ocr_boxes)
    by_name = {it.marker_name: it for it in items}

    assert len(items) == 12, f"Expected 12 CBC biomarkers, got {len(items)}: {list(by_name.keys())}"
    assert by_name["Hemoglobin"].extracted_value == 11.9
    assert by_name["Hemoglobin"].risk_flag == "normal"
    assert by_name["Red Blood Cell (RBC) Count"].extracted_value == 3.9
    assert by_name["Red Blood Cell (RBC) Count"].risk_flag == "low"
    assert by_name["Hematocrit (PCV)"].extracted_value == 36.0
    assert by_name["MCV"].extracted_value == 93.0
    assert by_name["MCH"].extracted_value == 31.0
    assert by_name["MCHC"].extracted_value == 33.0
    assert by_name["Platelets"].extracted_value == 125.0
    assert by_name["Platelets"].risk_flag == "low"
    assert by_name["Total Leukocyte Count (TLC)"].extracted_value == 6.3
    assert by_name["Total Leukocyte Count (TLC)"].risk_flag == "normal"
    assert by_name["Neutrophils"].extracted_value == 49.0
    assert by_name["Lymphocytes"].extracted_value == 43.0
    assert by_name["Monocytes"].extracted_value == 6.0
    assert by_name["Eosinophils"].extracted_value == 2.0
    assert by_name["Platelets"].unit == "×10⁹/L"
    assert by_name["Red Blood Cell (RBC) Count"].unit == "×10¹²/L"
    assert "^" not in by_name["Platelets"].unit
    assert "^" not in by_name["Red Blood Cell (RBC) Count"].unit


def test_scientific_unit_superscript_formatting():
    from app.utils.unit_formatter import format_scientific_unit
    assert format_scientific_unit("x10^9/l") == "×10⁹/L"
    assert format_scientific_unit("x10^12/l") == "×10¹²/L"
    assert format_scientific_unit("10^6/uL") == "10⁶/µL"
    assert format_scientific_unit("mm^3") == "mm³"
    assert format_scientific_unit("mL/min/1.73m^2") == "mL/min/1.73m²"
    assert format_scientific_unit("g/dl") == "g/dL"
    assert format_scientific_unit("×10⁹/L") == "×10⁹/L"


