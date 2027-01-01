"""
HealthSync Hybrid Vision AI + Strict OCR Lab Report Extraction Service
3-Stage Market-Ready Pipeline:
  1. Primary Engine (when GEMINI_API_KEY is configured):
     Google Gemini Vision (HTTPS REST API, ~0 MB RAM overhead) classifies whether
     the uploaded image is a genuine diagnostic medical laboratory report and
     extracts ONLY the actual printed biomarkers, lab name, and report type.
     Non-reports (selfies, objects, scenery, CNICs, receipts, blank pages) are
     strictly rejected via NotALabReportError — NEVER hallucinated or faked.
  2. Secondary Fallback Engine (PaddleOCR / Tesseract + Strict Clinical Document Gate):
     Runs real OCR on enhanced images and requires verified medical document signals
     + real matched biomarkers. Rejects non-reports with NotALabReportError instead
     of returning hardcoded fake values.
  3. Human-in-the-Loop (HITL) Verification (NFR-C-01):
     Returns candidate observations only; nothing is committed until the patient confirms.
"""

import base64
import json
import logging
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np

from app.config import settings
from app.schemas.report_schemas import BiomarkerExtractedItem
from app.services.image_preprocessor import preprocess_for_ocr

logger = logging.getLogger("healthsync.ocr")


class NotALabReportError(ValueError):
    """Raised when an uploaded image is not a valid diagnostic medical laboratory report."""

    def __init__(self, message: str, detected_type: str = "non_medical_image"):
        super().__init__(message)
        self.message = message
        self.detected_type = detected_type


# Recognized canonical biomarkers dictionary for fuzzy/exact matching
KNOWN_BIOMARKERS = [
    "Hemoglobin", "Haemoglobin", "Total Leukocyte Count (TLC)", "Total Leukocyte Count", "TLC", "WBC",
    "Platelets", "Platelet Count", "Red Blood Cell (RBC) Count", "RBC Count", "RBC",
    "Hematocrit (PCV)", "Hematocrit", "PCV", "MCV", "MCH", "MCHC",
    "Neutrophils", "Lymphocytes", "Eosinophils", "Monocytes", "ESR",
    "Fasting Blood Sugar (FBS)", "Fasting Blood Sugar", "FBS", "Fasting Glucose", "Glucose Fasting",
    "Random Blood Sugar (RBS)", "Random Blood Sugar", "RBS", "Random Glucose", "Glucose Random",
    "HbA1c", "Glycated Hemoglobin", "Postprandial Blood Sugar",
    "Serum Creatinine", "Creatinine", "Blood Urea", "Urea", "Blood Urea Nitrogen (BUN)", "BUN",
    "Serum Uric Acid", "Uric Acid", "eGFR",
    "Total Bilirubin", "Bilirubin Total", "Direct Bilirubin", "Bilirubin Direct",
    "ALT (SGPT)", "ALT", "SGPT", "AST (SGOT)", "AST", "SGOT",
    "Alkaline Phosphatase (ALP)", "Alkaline Phosphatase", "ALP",
    "Total Protein", "Serum Albumin", "Albumin", "Serum Globulin",
    "Total Cholesterol", "Cholesterol", "Triglycerides", "HDL Cholesterol", "HDL", "LDL Cholesterol", "LDL", "VLDL",
    "TSH", "Free T3", "Free T4", "Serum Sodium", "Serum Potassium", "Serum Calcium",
    "Vitamin D (25-OH)", "Vitamin D", "Vitamin B12", "C-Reactive Protein (CRP)", "CRP",
]

# Keywords that indicate a genuine clinical/pathology lab document
MEDICAL_REPORT_KEYWORDS = (
    "laboratory", "pathology", "diagnostic", "investigation", "reference range",
    "normal range", "observed value", "biological ref", "specimen", "sample",
    "patient", "hematology", "haematology", "biochemistry", "chemistry",
    "microbiology", "clinical", "cbc", "lipid", "lft", "rft", "kft",
    "mg/dl", "g/dl", "u/l", "uiu/ml", "meq/l", "mmol/l", "mm/hr", "ng/ml",
    "agakhan", "aga khan", "chughtai", "shaukat khanum", "excel lab", "idc",
    "citilab", "test name", "result", "units",
)

# Standard diagnostic units regex pattern
UNIT_PATTERN = re.compile(
    r"\b(g/dL|mg/dL|%|/mcL|/uL|mil/mcL|x10\^9/L|x10\^12/L|fL|pg|U/L|IU/L|uIU/mL|mIU/L|mEq/L|mmol/L|mg/L|mm/hr|ng/mL|pg/mL|mL/min)\b",
    re.IGNORECASE,
)

# Reference range regex pattern e.g. "12.0 - 16.5" or "70 – 100"
RANGE_PATTERN = re.compile(r"(\d+\.?\d*)\s*[-–—to]+\s*(\d+\.?\d*)", re.IGNORECASE)

_paddle_ocr_engine = None


def get_ocr_engine():
    """Lazy loader for PaddleOCR engine (only initializes if paddlepaddle is actually installed)."""
    global _paddle_ocr_engine
    if _paddle_ocr_engine is None:
        try:
            import importlib.util
            if importlib.util.find_spec("paddle") is None:
                _paddle_ocr_engine = False
                return _paddle_ocr_engine
            from paddleocr import PaddleOCR
            try:
                _paddle_ocr_engine = PaddleOCR(
                    lang="en",
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=False,
                )
            except TypeError:
                _paddle_ocr_engine = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
            logger.info("PaddleOCR engine initialized successfully.")
        except Exception as e:
            logger.warning("PaddleOCR native engine unavailable: %s", e)
            _paddle_ocr_engine = False
    return _paddle_ocr_engine


def _run_paddle_ocr(engine: Any, img_cv: np.ndarray, enhanced_img: np.ndarray) -> List[Any]:
    """Runs PaddleOCR 3.x (.predict) or 2.x (.ocr) and normalizes into [poly, (text, conf)] boxes."""
    if hasattr(engine, "predict"):
        # PaddleOCR 3.x expects 3-channel BGR image
        bgr = img_cv if (len(img_cv.shape) == 3 and img_cv.shape[2] == 3) else cv2.cvtColor(enhanced_img, cv2.COLOR_GRAY2BGR)
        results = engine.predict(bgr)
        boxes: List[Any] = []
        for res in (results or []):
            data = res.json if hasattr(res, "json") else res
            if isinstance(data, dict) and "res" in data and isinstance(data["res"], dict):
                data = data["res"]
            if not isinstance(data, dict):
                continue
            texts = data.get("rec_texts") or []
            scores = data.get("rec_scores") or []
            polys = data.get("rec_polys") or data.get("dt_polys") or []
            for idx, txt in enumerate(texts):
                t = str(txt or "").strip()
                if not t:
                    continue
                conf = float(scores[idx]) if idx < len(scores) else 0.90
                poly_raw = polys[idx] if idx < len(polys) else [[0, idx * 25], [100, idx * 25], [100, idx * 25 + 15], [0, idx * 25 + 15]]
                poly = [[float(pt[0]), float(pt[1])] for pt in poly_raw]
                boxes.append([poly, (t, conf)])
        return boxes

    raw_ocr = engine.ocr(enhanced_img, cls=True)
    if raw_ocr and len(raw_ocr) > 0 and raw_ocr[0] is not None:
        return raw_ocr[0]
    return []


def match_biomarker_name(text: str) -> Optional[str]:
    """Finds best matching standard biomarker name from text fragment."""
    clean_text = re.sub(r"[^a-zA-Z0-9\(\)\s\-\.]", "", text or "").strip()
    if not clean_text:
        return None

    # 1. Exact case-insensitive match
    for marker in KNOWN_BIOMARKERS:
        if clean_text.lower() == marker.lower():
            return "Hemoglobin" if marker == "Haemoglobin" else marker

    # 2. Substring / word-boundary match
    for marker in KNOWN_BIOMARKERS:
        if marker.lower() in clean_text.lower():
            if len(marker) <= 4:
                if re.search(r"\b" + re.escape(marker.lower()) + r"\b", clean_text.lower()):
                    return "Hemoglobin" if marker == "Haemoglobin" else marker
            else:
                return "Hemoglobin" if marker == "Haemoglobin" else marker

    return None


def parse_tabular_ocr_boxes(ocr_results: List[Any]) -> List[BiomarkerExtractedItem]:
    """
    Groups bounding boxes into table rows by vertical proximity and extracts:
    [Biomarker Name] | [Observed Value] | [Unit] | [Reference Range] | [Flag]
    """
    extracted_items: List[BiomarkerExtractedItem] = []

    boxes = []
    for item in ocr_results:
        if isinstance(item, list) and len(item) == 2:
            poly, (text, conf) = item
            ys = [p[1] for p in poly]
            xs = [p[0] for p in poly]
            boxes.append({
                "ymin": min(ys),
                "ymax": max(ys),
                "xmin": min(xs),
                "xmax": max(xs),
                "text": str(text).strip(),
                "confidence": float(conf),
            })

    if not boxes:
        return extracted_items

    boxes.sort(key=lambda b: b["ymin"])

    rows: List[List[Dict[str, Any]]] = []
    current_row = [boxes[0]]
    for box in boxes[1:]:
        row_y_center = sum((b["ymin"] + b["ymax"]) / 2 for b in current_row) / len(current_row)
        box_y_center = (box["ymin"] + box["ymax"]) / 2

        if abs(box_y_center - row_y_center) <= 18:
            current_row.append(box)
        else:
            current_row.sort(key=lambda b: b["xmin"])
            rows.append(current_row)
            current_row = [box]

    if current_row:
        current_row.sort(key=lambda b: b["xmin"])
        rows.append(current_row)

    seen_markers = set()
    for row in rows:
        row_text = " ".join([b["text"] for b in row])

        if any(h in row_text.upper() for h in ["INVESTIGATION", "OBSERVED VALUE", "REFERENCE RANGE", "DEPARTMENT OF", "PATIENT NAME"]):
            continue

        matched_name = None
        for b in row:
            m = match_biomarker_name(b["text"])
            if m:
                matched_name = m
                break
        if not matched_name and len(row) >= 2:
            combined_name = f"{row[0]['text']} {row[1]['text']}"
            matched_name = match_biomarker_name(combined_name)

        if not matched_name or matched_name.lower() in seen_markers:
            continue

        val_candidate = None
        val_conf = 0.90
        for b in row:
            cell_txt = b["text"].strip()
            if cell_txt.lower() in matched_name.lower():
                continue
            num_match = re.search(r"^\d+(\.\d+)?$", cell_txt.replace(",", ""))
            if num_match:
                val_candidate = float(num_match.group(0))
                val_conf = b["confidence"]
                break
            else:
                num_match = re.search(r"\b\d+(\.\d+)?\b", cell_txt.replace(",", ""))
                if num_match and not any(k in cell_txt.upper() for k in ["MRN", "LAB", "2024", "2025", "2026", "2027", "PH:", "ID"]):
                    val_candidate = float(num_match.group(0))
                    val_conf = b["confidence"]
                    break

        if val_candidate is None:
            continue

        detected_unit = None
        for b in row:
            unit_match = UNIT_PATTERN.search(b["text"])
            if unit_match:
                detected_unit = unit_match.group(0)
                break
        if not detected_unit:
            if "HbA1c" in matched_name or "%" in row_text:
                detected_unit = "%"
            elif any(m in matched_name for m in ["Creatinine", "Sugar", "Glucose", "BUN", "Urea", "Cholesterol", "Triglycerides", "Bilirubin", "Uric"]):
                detected_unit = "mg/dL"
            elif "Hemoglobin" in matched_name:
                detected_unit = "g/dL"
            else:
                detected_unit = "U/L"

        range_str = None
        for b in row:
            r_match = RANGE_PATTERN.search(b["text"])
            if r_match:
                range_str = f"{r_match.group(1)} - {r_match.group(2)}"
                break

        flag = "normal"
        if "HIGH" in row_text.upper() or "CRITICAL" in row_text.upper() or "▲" in row_text:
            flag = "high"
        elif "LOW" in row_text.upper() or "▼" in row_text:
            flag = "low"
        elif range_str:
            try:
                min_v, max_v = map(float, range_str.split(" - "))
                if val_candidate > max_v:
                    flag = "high"
                elif val_candidate < min_v:
                    flag = "low"
            except Exception:
                pass

        seen_markers.add(matched_name.lower())
        extracted_items.append(
            BiomarkerExtractedItem(
                marker_name=matched_name,
                extracted_value=val_candidate,
                unit=detected_unit,
                reference_range=range_str,
                risk_flag=flag,
                confidence_score=round(min(1.0, max(0.0, val_conf)), 2),
            )
        )

    return extracted_items


def _run_tesseract_ocr(enhanced_img: np.ndarray) -> List[Any]:
    """
    Lightweight real OCR engine using Tesseract (~25 MB RAM on Render Free Tier).
    Converts word bounding boxes into PaddleOCR-compatible polygon tuples.
    """
    try:
        import pytesseract
        from pytesseract import Output

        data = pytesseract.image_to_data(enhanced_img, output_type=Output.DICT, config="--psm 6")
        n = len(data.get("text", []))
        ocr_boxes = []
        for i in range(n):
            txt = (data["text"][i] or "").strip()
            conf_raw = float(data["conf"][i]) if str(data["conf"][i]).lstrip("-").isdigit() else -1.0
            if not txt or conf_raw < 25:
                continue
            x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
            poly = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]
            ocr_boxes.append([poly, (txt, min(1.0, max(0.5, conf_raw / 100.0)))])
        return ocr_boxes
    except Exception as e:
        logger.warning("Tesseract OCR unavailable or failed: %s", e)
        return []


def _prepare_jpeg_for_vision(image_cv: np.ndarray) -> bytes:
    """Resizes oversized camera captures to max 1600px and encodes as clean JPEG for fast Vision AI upload."""
    h, w = image_cv.shape[:2]
    max_dim = 1600
    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        image_cv = cv2.resize(image_cv, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", image_cv, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    if not ok:
        raise RuntimeError("Failed to encode image for vision analysis.")
    return buf.tobytes()


def _normalize_gemini_response(parsed: Dict[str, Any]) -> Dict[str, Any]:
    """Validates and normalizes the JSON returned by Gemini Vision."""
    is_lab = bool(parsed.get("is_lab_report", False))
    detected_type = str(parsed.get("detected_document_type") or "unknown").strip()
    rejection_reason = str(parsed.get("rejection_reason") or "").strip()

    if not is_lab:
        msg = rejection_reason or (
            f"This image appears to be a {detected_type}, not a diagnostic medical laboratory report. "
            "Please upload a clear photo of an actual lab test report."
        )
        raise NotALabReportError(message=msg, detected_type=detected_type)

    raw_bms = parsed.get("biomarkers") or []
    items: List[BiomarkerExtractedItem] = []
    seen = set()

    for bm in raw_bms:
        if not isinstance(bm, dict):
            continue
        raw_name = str(bm.get("marker_name") or "").strip()
        if not raw_name:
            continue
        # Snap to canonical HealthSync name when recognized, otherwise keep printed test name
        canonical = match_biomarker_name(raw_name) or raw_name[:60]
        if canonical.lower() in seen:
            continue

        val_raw = bm.get("extracted_value")
        try:
            if isinstance(val_raw, str):
                m = re.search(r"-?\d+(\.\d+)?", val_raw.replace(",", ""))
                if not m:
                    continue
                val_num = float(m.group(0))
            else:
                val_num = float(val_raw)
        except Exception:
            continue

        if val_num < 0:
            continue

        unit = str(bm.get("unit") or "units").strip()[:20] or "units"
        ref_range = bm.get("reference_range")
        ref_str = str(ref_range).strip() if ref_range not in (None, "", "null") else None
        flag = str(bm.get("risk_flag") or "normal").lower().strip()
        try:
            conf = float(bm.get("confidence_score", 0.94))
        except Exception:
            conf = 0.94
        conf = round(min(1.0, max(0.0, conf)), 2)

        seen.add(canonical.lower())
        items.append(
            BiomarkerExtractedItem(
                marker_name=canonical,
                extracted_value=val_num,
                unit=unit,
                reference_range=ref_str,
                risk_flag=flag,
                confidence_score=conf,
            )
        )

    if not items:
        raise NotALabReportError(
            message=(
                "No readable numerical biomarker test values were found in this image. "
                "Please capture a clearer photo showing the test names and numeric results."
            ),
            detected_type=detected_type or "unreadable_report",
        )

    lab_name = str(parsed.get("lab_name") or "").strip() or "Diagnostic Laboratory"
    report_type = str(parsed.get("report_type") or "").strip() or "Blood Test"
    avg_conf = round(sum(i.confidence_score for i in items) / len(items), 2)

    return {
        "biomarkers": items,
        "overall_confidence": avg_conf,
        "lab_name": lab_name[:120],
        "report_type": report_type[:80],
        "extraction_engine": "gemini_vision",
    }


def _extract_with_gemini_vision(image_cv: np.ndarray) -> Optional[Dict[str, Any]]:
    """
    Calls Google Gemini Vision REST API (HTTPS 443) to:
      1. Classify whether the image is a real diagnostic laboratory report.
      2. Extract ONLY the printed biomarkers, values, units, ranges, lab name, and panel type.
    Returns None only if GEMINI_API_KEY is not set or the API is unreachable (allowing strict OCR fallback).
    Raises NotALabReportError immediately when Gemini identifies a non-report image.
    """
    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key:
        return None

    jpeg_bytes = _prepare_jpeg_for_vision(image_cv)
    b64_img = base64.b64encode(jpeg_bytes).decode("ascii")

    prompt = (
        "You are a strict clinical laboratory document verifier and OCR extractor for HealthSync.\n"
        "Carefully inspect the attached image and respond ONLY with valid JSON matching this exact schema:\n"
        "{\n"
        '  "is_lab_report": boolean,\n'
        '  "detected_document_type": string (e.g. "diagnostic laboratory report", "selfie / person photo", "outdoor scenery", "object / food", "ID card / CNIC", "receipt / invoice", "handwritten prescription", "blank / unreadable"),\n'
        '  "rejection_reason": string (clear 1-2 sentence explanation if is_lab_report is false, else ""),\n'
        '  "lab_name": string (printed lab/hospital name e.g. "Chughtai Lab", "Aga Khan University Hospital", or "Diagnostic Laboratory"),\n'
        '  "report_type": string (e.g. "Complete Blood Count (CBC)", "Lipid Panel", "Thyroid Panel", "Liver Function Test (LFT)", "Renal / Kidney Function", or "Blood Test"),\n'
        '  "biomarkers": [\n'
        "    {\n"
        '      "marker_name": string (exact clinical test name printed on report),\n'
        '      "extracted_value": number (numeric result ONLY — do not include units),\n'
        '      "unit": string (exact unit printed, e.g. "g/dL", "mg/dL", "%", "U/L", "/uL"),\n'
        '      "reference_range": string or null (printed normal range e.g. "12.0 - 16.5"),\n'
        '      "risk_flag": "normal" | "low" | "high" | "critical",\n'
        '      "confidence_score": number between 0.0 and 1.0\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        "STRICT RULES:\n"
        "1. If the image is NOT a real diagnostic medical laboratory test report (for example: a photo of a person, wall, car, desk, screenshot of chat, CNIC, food, receipt, or handwritten prescription without numeric lab results), you MUST set is_lab_report to false and biomarkers to [].\n"
        "2. NEVER invent, guess, or fabricate ANY biomarker or number that is not visibly printed in the image.\n"
        "3. Extract ONLY quantitative numeric lab test results visibly printed on the report.\n"
        "4. Return pure JSON only, with no markdown fences."
    )

    body = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {"inlineData": {"mimeType": "image/jpeg", "data": b64_img}},
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
        },
    }

    models_to_try = [settings.GEMINI_MODEL.strip() or "gemini-2.5-flash"]
    if "gemini-2.0-flash" not in models_to_try:
        models_to_try.append("gemini-2.0-flash")

    last_err = None
    for model_name in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                raw_payload = json.loads(resp.read().decode("utf-8"))
            candidates = raw_payload.get("candidates") or []
            if not candidates:
                continue
            parts = candidates[0].get("content", {}).get("parts", [])
            text_out = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            # Strip accidental markdown fences if any
            if text_out.startswith("```"):
                text_out = re.sub(r"^```(?:json)?\s*", "", text_out)
                text_out = re.sub(r"\s*```$", "", text_out)
            parsed = json.loads(text_out)
            return _normalize_gemini_response(parsed)
        except NotALabReportError:
            raise
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")[:250]
            logger.warning("Gemini model %s HTTP %s: %s", model_name, exc.code, err_body)
            last_err = exc
            if exc.code in (400, 401, 403):
                # Invalid API key -> stop retrying other models, fall back cleanly
                break
        except Exception as exc:
            logger.warning("Gemini model %s failed: %s", model_name, exc)
            last_err = exc

    if last_err:
        logger.warning("Falling back to strict local OCR after Gemini error: %s", last_err)
    return None


def _validate_local_ocr_document(ocr_boxes: List[Any], candidates: List[BiomarkerExtractedItem]) -> None:
    """
    Strict local Document Gate (used when Gemini Vision isn't configured):
    Ensures the image genuinely contains medical lab report text + extracted biomarkers.
    Rejects non-reports (selfies, random objects, non-medical receipts/text) cleanly.
    """
    if not candidates:
        raise NotALabReportError(
            message=(
                "This image does not appear to be a valid diagnostic laboratory report "
                "(no recognized medical lab test values could be read). "
                "Please upload a clear photo of an actual lab report."
            ),
            detected_type="unrecognized_document",
        )

    full_text = " ".join(
        str(item[1][0]) for item in ocr_boxes if isinstance(item, list) and len(item) == 2
    ).lower()

    has_medical_keyword = any(kw in full_text for kw in MEDICAL_REPORT_KEYWORDS)
    if len(candidates) == 1 and not has_medical_keyword:
        raise NotALabReportError(
            message=(
                "This image does not look like a medical laboratory report. "
                "Please upload a full, clear photo of your lab test report."
            ),
            detected_type="insufficient_medical_context",
        )


def _detect_lab_metadata_from_ocr(ocr_boxes: List[Any]) -> Tuple[str, str]:
    """Best-effort extraction of Lab Name & Report Type from local OCR text."""
    full_text = " ".join(
        str(item[1][0]) for item in ocr_boxes if isinstance(item, list) and len(item) == 2
    )
    lower = full_text.lower()

    lab_name = "Diagnostic Laboratory"
    known_labs = [
        ("aga khan", "Aga Khan University Hospital Laboratory"),
        ("chughtai", "Chughtai Lab"),
        ("shaukat khanum", "Shaukat Khanum Laboratory"),
        ("excel lab", "Excel Labs"),
        ("islamabad diagnostic", "Islamabad Diagnostic Centre (IDC)"),
        ("citilab", "CitiLab Diagnostics"),
        ("essa lab", "Dr. Essa Laboratory"),
    ]
    for needle, canonical in known_labs:
        if needle in lower:
            lab_name = canonical
            break

    report_type = "Blood Test"
    if "lipid" in lower or ("cholesterol" in lower and "triglyceride" in lower):
        report_type = "Lipid Panel"
    elif "complete blood count" in lower or "cbc" in lower or ("hemoglobin" in lower and "platelet" in lower):
        report_type = "Complete Blood Count (CBC)"
    elif "thyroid" in lower or "tsh" in lower:
        report_type = "Thyroid Panel"
    elif "liver function" in lower or "lft" in lower or "bilirubin" in lower:
        report_type = "Liver Function Test (LFT)"
    elif "renal" in lower or "kidney" in lower or "creatinine" in lower:
        report_type = "Renal / Kidney Function"

    return lab_name, report_type


def analyze_lab_report_image(image_input: Union[str, np.ndarray]) -> Dict[str, Any]:
    """
    Full Hybrid Lab Report Classifier & Extractor:
      1. Tries Gemini Vision AI (when GEMINI_API_KEY is configured) — rejects non-reports with NotALabReportError.
      2. Else runs PaddleOCR (local) or Tesseract (Render Free Tier) with strict medical document validation.
      3. NEVER generates fake/hardcoded biomarker values for invalid/non-report images!
    """
    if isinstance(image_input, np.ndarray):
        img_cv = image_input
    else:
        img_cv = cv2.imread(image_input)
        if img_cv is None:
            raise NotALabReportError("Unable to decode image file.", detected_type="corrupt_image")

    # Stage 1: Gemini Multimodal Vision AI (Primary when GEMINI_API_KEY is set)
    gemini_result = _extract_with_gemini_vision(img_cv)
    if gemini_result is not None:
        return gemini_result

    # Stage 2: Strict Local OCR Engine (PaddleOCR if installed, else Tesseract)
    enhanced_img = preprocess_for_ocr(img_cv)
    ocr_boxes: List[Any] = []
    used_engine = "tesseract_strict"

    engine = get_ocr_engine()
    if engine and engine is not False:
        try:
            ocr_boxes = _run_paddle_ocr(engine, img_cv, enhanced_img)
            if ocr_boxes:
                used_engine = "paddleocr_strict"
        except Exception as e:
            logger.warning("PaddleOCR execution error, attempting Tesseract: %s", e)

    if not ocr_boxes:
        ocr_boxes = _run_tesseract_ocr(enhanced_img)
        used_engine = "tesseract_strict"

    candidates = parse_tabular_ocr_boxes(ocr_boxes)
    _validate_local_ocr_document(ocr_boxes, candidates)

    lab_name, report_type = _detect_lab_metadata_from_ocr(ocr_boxes)
    avg_conf = round(sum(c.confidence_score for c in candidates) / len(candidates), 2)

    return {
        "biomarkers": candidates,
        "overall_confidence": avg_conf,
        "lab_name": lab_name,
        "report_type": report_type,
        "extraction_engine": used_engine,
    }


def extract_biomarkers_from_image(image_input: Union[str, np.ndarray]) -> Tuple[List[BiomarkerExtractedItem], float]:
    """Backwards-compatible wrapper returning (candidates, avg_confidence). Raises NotALabReportError on non-reports."""
    result = analyze_lab_report_image(image_input)
    return result["biomarkers"], result["overall_confidence"]
