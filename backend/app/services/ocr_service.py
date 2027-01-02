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
import os
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np

from app.config import settings
from app.schemas.report_schemas import BiomarkerExtractedItem
from app.services.image_preprocessor import preprocess_for_ocr, prepare_upscaled_ocr_image
from app.utils.unit_formatter import format_scientific_unit

logger = logging.getLogger("healthsync.ocr")


class NotALabReportError(ValueError):
    """Raised when an uploaded image is not a valid diagnostic medical laboratory report."""

    def __init__(self, message: str, detected_type: str = "non_medical_image"):
        super().__init__(message)
        self.message = message
        self.detected_type = detected_type


# Canonical alias map for Pakistani & international lab reports (Chughtai, AKUH, IDC, SKMCH, CitiLab, Excel)
# Checked longest-first with strict word boundaries for short abbreviations (<= 4 chars).
BIOMARKER_ALIAS_MAP: Dict[str, str] = {
    # CBC / Hematology
    "Hemoglobin": "Hemoglobin",
    "Haemoglobin": "Hemoglobin",
    "Hgb": "Hemoglobin",
    "Hb": "Hemoglobin",
    "Total Leukocyte Count (TLC)": "Total Leukocyte Count (TLC)",
    "Total Leukocyte Count": "Total Leukocyte Count (TLC)",
    "WBC Count (TLC)": "Total Leukocyte Count (TLC)",
    "WBC Count": "Total Leukocyte Count (TLC)",
    "Total WBC": "Total Leukocyte Count (TLC)",
    "White Blood Cell Count": "Total Leukocyte Count (TLC)",
    "TLC": "Total Leukocyte Count (TLC)",
    "WBC": "Total Leukocyte Count (TLC)",
    "Platelet Count": "Platelets",
    "Platelets": "Platelets",
    "PLT": "Platelets",
    "Red Blood Cell (RBC) Count": "Red Blood Cell (RBC) Count",
    "Red Blood Cell Count": "Red Blood Cell (RBC) Count",
    "Red Blood Cells": "Red Blood Cell (RBC) Count",
    "Total RBC": "Red Blood Cell (RBC) Count",
    "RBC Count": "Red Blood Cell (RBC) Count",
    "RBC": "Red Blood Cell (RBC) Count",
    "Hematocrit (PCV)": "Hematocrit (PCV)",
    "Hematocrit": "Hematocrit (PCV)",
    "Haematocrit": "Hematocrit (PCV)",
    "HCT": "Hematocrit (PCV)",
    "PCV": "Hematocrit (PCV)",
    "MCV": "MCV",
    "MCH": "MCH",
    "MCHC": "MCHC",
    "RDW-CV": "RDW",
    "RDW-SD": "RDW",
    "RDW": "RDW",
    "Neutrophils": "Neutrophils",
    "Neutrophil": "Neutrophils",
    "Polymorphs": "Neutrophils",
    "Lymphocytes": "Lymphocytes",
    "Lymphocyte": "Lymphocytes",
    "Eosinophils": "Eosinophils",
    "Eosinophil": "Eosinophils",
    "Monocytes": "Monocytes",
    "Monocyte": "Monocytes",
    "Basophils": "Basophils",
    "Basophil": "Basophils",
    "ESR": "ESR",
    # Glycemic / Diabetes
    "Fasting Blood Sugar (FBS)": "Fasting Blood Sugar (FBS)",
    "Fasting Blood Sugar": "Fasting Blood Sugar (FBS)",
    "Fasting Glucose": "Fasting Blood Sugar (FBS)",
    "Glucose Fasting": "Fasting Blood Sugar (FBS)",
    "FBS": "Fasting Blood Sugar (FBS)",
    "Random Blood Sugar (RBS)": "Random Blood Sugar (RBS)",
    "Random Blood Sugar": "Random Blood Sugar (RBS)",
    "Random Glucose": "Random Blood Sugar (RBS)",
    "Glucose Random": "Random Blood Sugar (RBS)",
    "RBS": "Random Blood Sugar (RBS)",
    "HbA1c": "HbA1c",
    "Glycated Hemoglobin": "HbA1c",
    "Postprandial Blood Sugar": "Postprandial Blood Sugar",
    # Renal / Kidney (RFT)
    "Serum Creatinine": "Serum Creatinine",
    "Creatinine": "Serum Creatinine",
    "Blood Urea Nitrogen (BUN)": "Blood Urea Nitrogen (BUN)",
    "Blood Urea": "Blood Urea",
    "Urea": "Blood Urea",
    "BUN": "Blood Urea Nitrogen (BUN)",
    "Serum Uric Acid": "Serum Uric Acid",
    "Uric Acid": "Serum Uric Acid",
    "eGFR": "eGFR",
    # Liver (LFT)
    "Total Bilirubin": "Total Bilirubin",
    "Bilirubin Total": "Total Bilirubin",
    "Direct Bilirubin": "Direct Bilirubin",
    "Bilirubin Direct": "Direct Bilirubin",
    "ALT (SGPT)": "ALT (SGPT)",
    "SGPT": "ALT (SGPT)",
    "ALT": "ALT (SGPT)",
    "AST (SGOT)": "AST (SGOT)",
    "SGOT": "AST (SGOT)",
    "AST": "AST (SGOT)",
    "Alkaline Phosphatase (ALP)": "Alkaline Phosphatase (ALP)",
    "Alkaline Phosphatase": "Alkaline Phosphatase (ALP)",
    "ALP": "Alkaline Phosphatase (ALP)",
    "Total Protein": "Total Protein",
    "Serum Albumin": "Serum Albumin",
    "Albumin": "Serum Albumin",
    "Serum Globulin": "Serum Globulin",
    # Lipid Profile
    "Total Cholesterol": "Total Cholesterol",
    "Cholesterol": "Total Cholesterol",
    "Triglycerides": "Triglycerides",
    "HDL Cholesterol": "HDL Cholesterol",
    "HDL": "HDL Cholesterol",
    "LDL Cholesterol": "LDL Cholesterol",
    "LDL": "LDL Cholesterol",
    "VLDL": "VLDL",
    # Thyroid, Electrolytes & Vitamins
    "TSH": "TSH",
    "Free T3": "Free T3",
    "Free T4": "Free T4",
    "Serum Sodium": "Serum Sodium",
    "Sodium": "Serum Sodium",
    "Serum Potassium": "Serum Potassium",
    "Potassium": "Serum Potassium",
    "Serum Calcium": "Serum Calcium",
    "Calcium": "Serum Calcium",
    "Vitamin D (25-OH)": "Vitamin D (25-OH)",
    "Vitamin D": "Vitamin D (25-OH)",
    "Vitamin B12": "Vitamin B12",
    "C-Reactive Protein (CRP)": "C-Reactive Protein (CRP)",
    "CRP": "C-Reactive Protein (CRP)",
}

# Sorted longest-first so "HbA1c" always matches before "Hb", and "WBC Count (TLC)" before "WBC"
KNOWN_BIOMARKERS = sorted(BIOMARKER_ALIAS_MAP.keys(), key=len, reverse=True)

# Keywords that indicate a genuine clinical/pathology lab document
MEDICAL_REPORT_KEYWORDS = (
    "laboratory", "pathology", "diagnostic", "investigation", "reference range",
    "normal range", "normal value", "observed value", "biological ref", "specimen", "sample",
    "patient", "hematology", "haematology", "biochemistry", "chemistry",
    "microbiology", "clinical", "cbc", "blood c/e", "lipid", "lft", "rft", "kft",
    "peripheral smear", "reporting time", "platelet", "neutrophils", "lymphocytes",
    "monocytes", "eosinophils", "hemoglobin", "creatinine", "cholesterol",
    "mg/dl", "g/dl", "u/l", "uiu/ml", "meq/l", "mmol/l", "mm/hr", "ng/ml",
    "agakhan", "aga khan", "chughtai", "shaukat khanum", "excel lab", "idc",
    "citilab", "test name", "result", "units",
)

# Standard diagnostic units regex pattern (includes OCR variations like x10^9/l, x10*12/1, /cmm)
UNIT_PATTERN = re.compile(
    r"(?:x?\s*10\s*[\^\*°'\"~%]?\s*(?:9|12)\s*/\s*[l1i]|"
    r"mil\s*/\s*mcL|"
    r"g\s*/\s*d[l1]|"
    r"mg\s*/\s*d[l1]|"
    r"mg\s*/\s*[l1]|"
    r"uIU\s*/\s*m[l1]|"
    r"mIU\s*/\s*[l1]|"
    r"mEq\s*/\s*[l1]|"
    r"mmol\s*/\s*[l1]|"
    r"mm\s*/\s*hr|"
    r"ng\s*/\s*m[l1]|"
    r"pg\s*/\s*m[l1]|"
    r"m[l1]\s*/\s*min|"
    r"IU\s*/\s*[l1]|"
    r"U\s*/\s*[l1]|"
    r"/\s*(?:mcL|uL|cmm|mm3)|"
    r"\bf[l1]\b|"
    r"\bpg\b|"
    r"%)",
    re.IGNORECASE,
)

# Reference range regex pattern e.g. "12.0 - 16.5", "11.5 - 16", "02 - 10", "70 – 100"
RANGE_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*[-–—~]+\s*(\d+(?:\.\d+)?)", re.IGNORECASE)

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
    """Finds best matching canonical biomarker name from a text fragment."""
    clean_text = re.sub(r"[^a-zA-Z0-9\(\)\s\-\.]", "", text or "").strip()
    if not clean_text:
        return None

    lower_clean = clean_text.lower()

    # 1. Exact case-insensitive match
    for marker in KNOWN_BIOMARKERS:
        if lower_clean == marker.lower():
            return BIOMARKER_ALIAS_MAP[marker]

    # 2. Substring / strict word-boundary match (longest aliases checked first)
    for marker in KNOWN_BIOMARKERS:
        m_low = marker.lower()
        if m_low in lower_clean:
            if len(marker) <= 4:
                if re.search(r"(?<![a-z0-9])" + re.escape(m_low) + r"(?![a-z0-9])", lower_clean):
                    return BIOMARKER_ALIAS_MAP[marker]
            else:
                return BIOMARKER_ALIAS_MAP[marker]

    return None


def _normalize_unit_text(raw_unit: str) -> str:
    """Normalizes minor OCR character slips in units and formats powers as true superscripts."""
    u = re.sub(r"\s+", "", raw_unit or "")
    low = u.lower()
    if re.fullmatch(r"x?10[\^\*°'\"~%]?12/[l1i]", low):
        return "×10¹²/L"
    if re.fullmatch(r"x?10[\^\*°'\"~%]?9/[l1i]", low):
        return "×10⁹/L"
    if low in ("g/dl", "g/d1"):
        return "g/dL"
    if low in ("mg/dl", "mg/d1"):
        return "mg/dL"
    if low in ("fl", "f1"):
        return "fL"
    if low == "pg":
        return "pg"
    if low in ("u/l", "u/1"):
        return "U/L"
    if low in ("iu/l", "iu/1"):
        return "IU/L"
    return format_scientific_unit(u)


def _default_unit_for_marker(matched_name: str, row_text: str) -> str:
    if "HbA1c" in matched_name or "%" in row_text or matched_name in (
        "Hematocrit (PCV)", "Neutrophils", "Lymphocytes", "Monocytes", "Eosinophils", "Basophils", "RDW"
    ):
        return "%"
    if any(m in matched_name for m in ["Creatinine", "Sugar", "Glucose", "BUN", "Urea", "Cholesterol", "Triglycerides", "Bilirubin", "Uric"]):
        return "mg/dL"
    if matched_name in ("Hemoglobin", "MCHC"):
        return "g/dL"
    if matched_name == "MCV":
        return "fL"
    if matched_name == "MCH":
        return "pg"
    if matched_name == "Red Blood Cell (RBC) Count":
        return "×10¹²/L"
    if matched_name in ("Platelets", "Total Leukocyte Count (TLC)"):
        return "×10⁹/L"
    return "U/L"


def parse_tabular_ocr_boxes(ocr_results: List[Any]) -> List[BiomarkerExtractedItem]:
    """
    Column-order-agnostic tabular parser supporting BOTH major Pakistani lab report layouts:
      - Format A (AKUH / IDC):         [Test Name] | [Observed Value] | [Unit] | [Reference Range]
      - Format B (Chughtai / SKMCH):   [Test Name] | [Normal Value]   | [Unit] | [Observed Result]
    Uses dynamic box-height row grouping so tight tables on small screenshots never merge rows,
    and strips reference ranges + unit tokens before reading the observed numeric result.
    """
    extracted_items: List[BiomarkerExtractedItem] = []

    boxes = []
    for item in ocr_results:
        if isinstance(item, list) and len(item) == 2:
            poly, (text, conf) = item
            ys = [p[1] for p in poly]
            xs = [p[0] for p in poly]
            txt = str(text).strip()
            if not txt:
                continue
            boxes.append({
                "ymin": float(min(ys)),
                "ymax": float(max(ys)),
                "xmin": float(min(xs)),
                "xmax": float(max(xs)),
                "h": max(1.0, float(max(ys) - min(ys))),
                "y_center": (float(min(ys)) + float(max(ys))) / 2.0,
                "text": txt,
                "confidence": float(conf),
            })

    if not boxes:
        return extracted_items

    # Dynamic vertical row tolerance scaled to text height (prevents merging 17px-spaced rows!)
    heights = sorted(b["h"] for b in boxes)
    median_h = heights[len(heights) // 2]
    row_tolerance = max(6.0, min(22.0, median_h * 0.65))

    boxes.sort(key=lambda b: (b["y_center"], b["xmin"]))

    rows: List[List[Dict[str, Any]]] = []
    current_row = [boxes[0]]
    anchor_y = boxes[0]["y_center"]
    for box in boxes[1:]:
        row_y_center = sum(b["y_center"] for b in current_row) / len(current_row)
        if abs(box["y_center"] - anchor_y) <= row_tolerance and abs(box["y_center"] - row_y_center) <= row_tolerance:
            current_row.append(box)
        else:
            current_row.sort(key=lambda b: b["xmin"])
            rows.append(current_row)
            current_row = [box]
            anchor_y = box["y_center"]

    if current_row:
        current_row.sort(key=lambda b: b["xmin"])
        rows.append(current_row)

    header_skip_terms = (
        "INVESTIGATION", "OBSERVED VALUE", "REFERENCE RANGE", "NORMAL VALUE",
        "DEPARTMENT OF", "PATIENT NAME", "PATIENT DETAILS", "REPORTING TIME",
        "REGISTRATION DATE", "BLOOD C/E", "COMPLETE, CBC", "NOTE:",
    )

    seen_markers = set()
    for row in rows:
        row_text = " ".join(b["text"] for b in row)
        upper_row = row_text.upper()

        if any(h in upper_row for h in header_skip_terms):
            continue

        # Identify biomarker name from leftmost non-numeric tokens (longest match wins)
        # Never swallow standalone numbers, dashes, ranges, or units into the marker name!
        matched_name = None
        marker_end_idx = 0
        prefix_tokens: List[str] = []
        for idx, b in enumerate(row[:5]):
            tok = b["text"].strip()
            if (
                re.fullmatch(r"\d+(?:,\d{3})*(?:\.\d+)?", tok)
                or re.fullmatch(r"[-–—~]+", tok)
                or RANGE_PATTERN.search(tok)
                or UNIT_PATTERN.fullmatch(tok)
            ):
                break
            prefix_tokens.append(tok)
            m = match_biomarker_name(" ".join(prefix_tokens))
            if m:
                matched_name = m
                marker_end_idx = idx + 1

        if not matched_name:
            # Fallback: scan individual boxes
            for idx, b in enumerate(row):
                m = match_biomarker_name(b["text"])
                if m:
                    matched_name = m
                    marker_end_idx = idx + 1
                    break

        if not matched_name or matched_name.lower() in seen_markers:
            continue

        tail_boxes = row[marker_end_idx:] if marker_end_idx < len(row) else [
            b for b in row if b["text"].lower() not in matched_name.lower()
        ]
        if not tail_boxes:
            continue

        tail_text = " ".join(b["text"] for b in tail_boxes)

        # 1. Extract reference range FIRST across the whole tail (handles split tokens: "11.5", "-", "16")
        range_str = None
        r_match = RANGE_PATTERN.search(tail_text)
        cleaned_tail = tail_text
        if r_match:
            range_str = f"{r_match.group(1)} - {r_match.group(2)}"
            cleaned_tail = cleaned_tail[:r_match.start()] + " " + cleaned_tail[r_match.end():]
        else:
            # Handle OCR drop of dash inside range when 3+ numbers appear like "11.5 16 g/dl 11.9"
            # (Handled safely below only if unit splits range and result)
            pass

        # 2. Extract & strip unit token(s) BEFORE searching for observed numeric result
        # CRITICAL: Prevents extracting "10" or "12" from "x10^12/l" or "9" from "x10^9/l"!
        detected_unit = None
        u_match = UNIT_PATTERN.search(cleaned_tail)
        if u_match:
            detected_unit = _normalize_unit_text(u_match.group(0))
            cleaned_tail = UNIT_PATTERN.sub(" ", cleaned_tail)
        else:
            u_match_raw = UNIT_PATTERN.search(tail_text)
            if u_match_raw:
                detected_unit = _normalize_unit_text(u_match_raw.group(0))
                cleaned_tail = UNIT_PATTERN.sub(" ", cleaned_tail)

        # 3. Extract standalone numeric observed value from the remaining text (after stripping range + unit)
        val_candidate = None
        val_token_str = None
        num_tokens = re.findall(r"(?<![a-zA-Z0-9^/])(\d+(?:,\d{3})*(?:\.\d+)?)(?![a-zA-Z0-9^/])", cleaned_tail)
        filtered_nums = [
            t for t in num_tokens
            if t not in ("2019", "2020", "2021", "2022", "2023", "2024", "2025", "2026", "2027")
        ]

        if filtered_nums:
            # If a single number remains (works for BOTH Format A & Format B!), use it directly.
            # If multiple remain (e.g. OCR missed dash in "11.5 16  11.9"), take the rightmost value
            # when unit appeared before the last number (Chughtai layout), else the leftmost.
            if len(filtered_nums) == 1:
                val_token_str = filtered_nums[0]
            else:
                # Check if unit was found in tail_text and a number sits after the unit (Chughtai layout)
                last_unit_pos = u_match.end() if u_match else -1
                if last_unit_pos > 0:
                    after_unit = UNIT_PATTERN.sub(" ", tail_text[last_unit_pos:])
                    after_unit = RANGE_PATTERN.sub(" ", after_unit)
                    after_nums = re.findall(r"(?<![a-zA-Z0-9^/])(\d+(?:,\d{3})*(?:\.\d+)?)(?![a-zA-Z0-9^/])", after_unit)
                    val_token_str = after_nums[0] if after_nums else filtered_nums[-1]
                else:
                    val_token_str = filtered_nums[0]
            val_candidate = float(val_token_str.replace(",", ""))

        if val_candidate is None:
            continue

        # Estimate confidence from the matching value box
        val_conf = 0.88
        if val_token_str:
            for b in reversed(tail_boxes):
                if val_token_str in b["text"]:
                    val_conf = b["confidence"]
                    break

        if not detected_unit:
            detected_unit = _default_unit_for_marker(matched_name, row_text)

        flag = "normal"
        if "HIGH" in upper_row or "CRITICAL" in upper_row or "▲" in row_text:
            flag = "high"
        elif "LOW" in upper_row or "▼" in row_text:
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


def _extract_tesseract_boxes_single(img_gray: np.ndarray, psm: int = 6) -> List[Any]:
    """Runs a single Tesseract pass and returns PaddleOCR-compatible [poly, (text, conf)] boxes."""
    import pytesseract
    from pytesseract import Output

    data = pytesseract.image_to_data(img_gray, output_type=Output.DICT, config=f"--oem 3 --psm {psm}")
    n = len(data.get("text", []))
    ocr_boxes = []
    for i in range(n):
        txt = (data["text"][i] or "").strip()
        raw_c = str(data["conf"][i]).strip()
        try:
            conf_raw = float(raw_c)
        except ValueError:
            conf_raw = -1.0
        # Allow slightly lower confidence (15+) for short 1-3 char lab tokens like "Hb", "%", "-", "06", "fl"
        min_conf = 15.0 if len(txt) <= 4 else 25.0
        if not txt or conf_raw < min_conf:
            continue
        x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
        if w <= 0 or h <= 0:
            continue
        poly = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]
        ocr_boxes.append([poly, (txt, min(1.0, max(0.5, conf_raw / 100.0)))])
    return ocr_boxes


def _run_tesseract_ocr(img_cv: np.ndarray, enhanced_img: Optional[np.ndarray] = None) -> Tuple[List[Any], List[BiomarkerExtractedItem]]:
    """
    Multi-pass lightweight Tesseract OCR (~25 MB RAM on Render Free Tier):
      - Pass 1: Crisp upscaled grayscale (2200px) with --psm 6 (best for Chughtai/digital/WhatsApp reports)
      - Pass 2 (if < 4 markers found): Upscaled grayscale with --psm 4 (columnar lab tables)
      - Pass 3 (if still < 4 markers found): CLAHE + deskewed camera-enhanced image with --psm 6
    Picks whichever pass extracts the most real biomarkers.
    """
    try:
        upscaled = prepare_upscaled_ocr_image(img_cv)
        best_boxes: List[Any] = []
        best_candidates: List[BiomarkerExtractedItem] = []

        passes = [
            (upscaled, 6),
            (upscaled, 4),
        ]
        if enhanced_img is not None:
            passes.append((prepare_upscaled_ocr_image(enhanced_img, target_max_dim=1800), 6))

        for img_variant, psm in passes:
            boxes = _extract_tesseract_boxes_single(img_variant, psm=psm)
            candidates = parse_tabular_ocr_boxes(boxes)
            if len(candidates) > len(best_candidates) or (
                len(candidates) == len(best_candidates) and len(boxes) > len(best_boxes)
            ):
                best_boxes = boxes
                best_candidates = candidates
            # Early exit if Pass 1 already cleanly extracted a full lab panel
            if len(best_candidates) >= 5:
                break

        return best_boxes, best_candidates
    except Exception as e:
        logger.warning("Tesseract OCR unavailable or failed: %s", e)
        return [], []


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

        unit = format_scientific_unit(str(bm.get("unit") or "units").strip())[:24] or "units"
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


_last_gemini_status: str = "not_called"
_discovered_gemini_model: Optional[str] = None


def get_gemini_diagnostics() -> Dict[str, Any]:
    """Safe, secret-free diagnostic status for /health."""
    api_key = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or settings.GEMINI_API_KEY
        or ""
    ).strip()
    return {
        "configured": bool(api_key),
        "model": _discovered_gemini_model or (settings.GEMINI_MODEL or "gemini-2.5-flash").strip(),
        "last_status": _last_gemini_status if api_key else "not_configured",
    }


def _discover_active_gemini_flash_models(api_key: str) -> List[str]:
    """Queries Google's /v1beta/models endpoint to dynamically discover active Flash vision models."""
    url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100"
    req = urllib.request.Request(url, headers={"x-goog-api-key": api_key}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        flash_models: List[str] = []
        other_models: List[str] = []
        for m in payload.get("models") or []:
            methods = m.get("supportedGenerationMethods") or []
            if "generateContent" not in methods:
                continue
            name = str(m.get("name") or "").replace("models/", "").strip()
            low = name.lower()
            if not name or "embedding" in low or "tts" in low or "audio" in low or "image-generation" in low:
                continue
            if "flash" in low:
                flash_models.append(name)
            elif "gemini" in low:
                other_models.append(name)
        # Prefer newest stable flash models first
        flash_models.sort(reverse=True)
        return (flash_models + other_models)[:4]
    except Exception as exc:
        logger.warning("Gemini model discovery failed: %s", exc)
        return []


def _extract_with_gemini_vision(image_cv: np.ndarray) -> Optional[Dict[str, Any]]:
    """
    Calls Google Gemini Vision REST API (HTTPS 443) to:
      1. Classify whether the image is a real diagnostic laboratory report.
      2. Extract ONLY the printed biomarkers, values, units, ranges, lab name, and panel type.
    Automatically discovers active Flash models if a configured model ID returns 404.
    Returns None only if GEMINI_API_KEY is not set or the API is unreachable (allowing strict OCR fallback).
    Raises NotALabReportError immediately when Gemini identifies a non-report image.
    """
    global _last_gemini_status, _discovered_gemini_model
    api_key = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or settings.GEMINI_API_KEY
        or ""
    ).strip()
    if not api_key:
        _last_gemini_status = "not_configured"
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

    models_to_try: List[str] = []
    for candidate in (
        _discovered_gemini_model,
        settings.GEMINI_MODEL.strip() or "gemini-2.5-flash",
        "gemini-flash-latest",
        "gemini-2.5-flash-lite",
    ):
        if candidate and candidate not in models_to_try:
            models_to_try.append(candidate)

    attempts: List[str] = []
    last_err = None
    discovered_extra = False
    idx = 0

    while idx < len(models_to_try):
        model_name = models_to_try[idx]
        idx += 1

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

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                raw_payload = json.loads(resp.read().decode("utf-8"))
            candidates = raw_payload.get("candidates") or []
            if not candidates:
                attempts.append(f"{model_name}:empty")
                continue
            parts = candidates[0].get("content", {}).get("parts", [])
            text_out = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            if text_out.startswith("```"):
                text_out = re.sub(r"^```(?:json)?\s*", "", text_out)
                text_out = re.sub(r"\s*```$", "", text_out)
            parsed = json.loads(text_out)
            _discovered_gemini_model = model_name
            _last_gemini_status = f"ok:{model_name}"
            return _normalize_gemini_response(parsed)
        except NotALabReportError:
            _discovered_gemini_model = model_name
            _last_gemini_status = f"rejected_non_report:{model_name}"
            raise
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")
            reason = ""
            try:
                err_json = json.loads(err_body)
                reason = str(err_json.get("error", {}).get("status") or err_json.get("error", {}).get("message") or "")[:90]
            except Exception:
                reason = err_body[:90]
            logger.warning("Gemini model %s HTTP %s: %s", model_name, exc.code, reason)
            attempts.append(f"{model_name}:http_{exc.code}({reason})")
            last_err = exc
            if exc.code in (401, 403):
                # Invalid / unauthorized API key -> stop retrying other models
                break
            if exc.code == 404 and not discovered_extra:
                discovered_extra = True
                for dm in _discover_active_gemini_flash_models(api_key):
                    if dm not in models_to_try:
                        models_to_try.append(dm)
        except Exception as exc:
            logger.warning("Gemini model %s failed: %s", model_name, exc)
            attempts.append(f"{model_name}:{type(exc).__name__}")
            last_err = exc

    _last_gemini_status = " | ".join(attempts[-4:]) if attempts else "failed"
    if last_err:
        logger.warning("Falling back to strict local OCR after Gemini error: %s", _last_gemini_status)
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

    # Stage 2: Strict Local OCR Engine (PaddleOCR if installed, else Multi-Pass Tesseract)
    enhanced_img = preprocess_for_ocr(img_cv)
    ocr_boxes: List[Any] = []
    candidates: List[BiomarkerExtractedItem] = []
    used_engine = "tesseract_strict"

    engine = get_ocr_engine()
    if engine and engine is not False:
        try:
            ocr_boxes = _run_paddle_ocr(engine, img_cv, enhanced_img)
            if ocr_boxes:
                candidates = parse_tabular_ocr_boxes(ocr_boxes)
                used_engine = "paddleocr_strict"
        except Exception as e:
            logger.warning("PaddleOCR execution error, attempting Tesseract: %s", e)

    if not candidates:
        t_boxes, t_candidates = _run_tesseract_ocr(img_cv, enhanced_img)
        if t_candidates or not ocr_boxes:
            ocr_boxes = t_boxes
            candidates = t_candidates
            used_engine = "tesseract_strict"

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
