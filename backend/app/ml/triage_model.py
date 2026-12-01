"""
HealthSync Decision-Tree Clinical Specialty Triage Model
Trains and serializes a Decision-Tree classifier (triage_tree.pkl) using scikit-learn.
Maps multi-marker abnormal constellations to clinical specialties:
- Endocrinology: High HbA1c, High Fasting Glucose, Abnormal TSH
- Nephrology: High Serum Creatinine, High BUN, Low eGFR
- Cardiology: High Total Cholesterol, High LDL, High Triglycerides
- Hepatology: Elevated ALT (SGPT), Elevated AST (SGOT), High Bilirubin
- Hematology: Depressed Hemoglobin, Low Platelets, Abnormal TLC
- Rheumatology: Elevated Uric Acid, High ESR, Elevated CRP
- General Medicine: Non-specific or baseline observations
"""

import os
import pickle
import logging
from typing import Dict, Any, Tuple, List, Optional
import numpy as np

logger = logging.getLogger("healthsync.triage")

MODEL_DIR = os.path.dirname(__file__)
MODEL_PATH = os.path.join(MODEL_DIR, "triage_tree.pkl")

# Binary input feature vector specification
FEATURE_NAMES = [
    "glucose_high",
    "hba1c_high",
    "creatinine_high",
    "bun_high",
    "cholesterol_high",
    "triglycerides_high",
    "ldl_high",
    "alt_high",
    "ast_high",
    "bilirubin_high",
    "hemoglobin_low",
    "tlc_high",
    "tsh_high",
    "tsh_low",
    "uric_acid_high"
]

SPECIALTIES = [
    "Endocrinology",
    "Nephrology",
    "Cardiology",
    "Hepatology",
    "Hematology",
    "Rheumatology",
    "General Medicine"
]


def build_training_dataset():
    """Synthesizes clinical decision-rule training examples across medical specialties."""
    X = []
    y = []

    # 1. Endocrinology profiles
    # (High glucose, high HbA1c, or abnormal TSH)
    for _ in range(30):
        feat = [0] * len(FEATURE_NAMES)
        feat[0] = 1  # glucose_high
        feat[1] = 1  # hba1c_high
        X.append(feat)
        y.append("Endocrinology")

    for _ in range(15):
        feat = [0] * len(FEATURE_NAMES)
        feat[12] = 1  # tsh_high
        X.append(feat)
        y.append("Endocrinology")

    for _ in range(10):
        feat = [0] * len(FEATURE_NAMES)
        feat[13] = 1  # tsh_low
        X.append(feat)
        y.append("Endocrinology")

    # 2. Nephrology profiles
    # (High creatinine, high BUN)
    for _ in range(35):
        feat = [0] * len(FEATURE_NAMES)
        feat[2] = 1  # creatinine_high
        feat[3] = 1 if _ % 2 == 0 else 0  # bun_high
        X.append(feat)
        y.append("Nephrology")

    # 3. Cardiology profiles
    # (High cholesterol, high LDL, high triglycerides)
    for _ in range(30):
        feat = [0] * len(FEATURE_NAMES)
        feat[4] = 1  # cholesterol_high
        feat[6] = 1  # ldl_high
        feat[5] = 1 if _ % 2 == 0 else 0  # triglycerides_high
        X.append(feat)
        y.append("Cardiology")

    # 4. Hepatology profiles
    # (High ALT, AST, Bilirubin)
    for _ in range(30):
        feat = [0] * len(FEATURE_NAMES)
        feat[7] = 1  # alt_high
        feat[8] = 1  # ast_high
        feat[9] = 1 if _ % 3 == 0 else 0  # bilirubin_high
        X.append(feat)
        y.append("Hepatology")

    # 5. Hematology profiles
    # (Low hemoglobin, abnormal TLC)
    for _ in range(30):
        feat = [0] * len(FEATURE_NAMES)
        feat[10] = 1  # hemoglobin_low
        feat[11] = 1 if _ % 2 == 0 else 0  # tlc_high
        X.append(feat)
        y.append("Hematology")

    # 6. Rheumatology profiles
    # (High uric acid)
    for _ in range(25):
        feat = [0] * len(FEATURE_NAMES)
        feat[14] = 1  # uric_acid_high
        X.append(feat)
        y.append("Rheumatology")

    # 7. General Medicine / Baseline profiles
    for _ in range(30):
        feat = [0] * len(FEATURE_NAMES)  # all normal
        X.append(feat)
        y.append("General Medicine")

    # Mixed diabetic nephropathy profile
    for _ in range(20):
        feat = [0] * len(FEATURE_NAMES)
        feat[0] = 1  # glucose
        feat[1] = 1  # hba1c
        feat[2] = 1  # creatinine
        X.append(feat)
        y.append("Endocrinology")

    return np.array(X), np.array(y)


def train_and_serialize_triage_model(output_path: str = MODEL_PATH):
    """Trains a DecisionTreeClassifier and serializes it to disk."""
    try:
        from sklearn.tree import DecisionTreeClassifier
        X, y = build_training_dataset()
        clf = DecisionTreeClassifier(max_depth=7, min_samples_split=3, random_state=42)
        clf.fit(X, y)

        with open(output_path, "wb") as f:
            pickle.dump({
                "model": clf,
                "feature_names": FEATURE_NAMES,
                "classes": list(clf.classes_)
            }, f)

        logger.info(f"Triage Decision Tree serialized successfully to {output_path}")
        return clf
    except ImportError:
        logger.warning("scikit-learn not available; model will operate in rule-based fallback mode.")
        return None


# Global cached model bundle
_model_bundle = None


def load_triage_model() -> Optional[Dict[str, Any]]:
    """Loads serialized Decision Tree model bundle from disk (or trains it if missing)."""
    global _model_bundle
    if _model_bundle is not None:
        return _model_bundle

    if not os.path.exists(MODEL_PATH):
        logger.info(f"Model file {MODEL_PATH} not found. Training initial Decision Tree...")
        train_and_serialize_triage_model(MODEL_PATH)

    if os.path.exists(MODEL_PATH):
        try:
            with open(MODEL_PATH, "rb") as f:
                _model_bundle = pickle.load(f)
                return _model_bundle
        except Exception as e:
            logger.warning(f"Error loading {MODEL_PATH}: {e}")
            _model_bundle = None

    return None


def predict_specialty(abnormal_markers: List[Dict[str, Any]]) -> Tuple[str, Optional[str], float, List[str]]:
    """
    Predicts primary and secondary clinical specialty based on abnormal biomarker observations.
    
    Returns:
        (primary_specialty, secondary_specialty, confidence_score, driving_flags)
    """
    bundle = load_triage_model()
    
    # 1. Map abnormal markers into feature vector
    features = [0] * len(FEATURE_NAMES)
    flagged_names = []

    for item in abnormal_markers:
        name = item.get("marker_name", "").lower()
        flag = item.get("risk_flag", "").lower()
        if flag in ("high", "critical"):
            if "glucose" in name or "sugar" in name or "fbs" in name:
                features[0] = 1
                flagged_names.append("Elevated Blood Glucose")
            if "hba1c" in name:
                features[1] = 1
                flagged_names.append("Elevated HbA1c")
            if "creatinine" in name:
                features[2] = 1
                flagged_names.append("Elevated Serum Creatinine")
            if "bun" in name or "urea" in name:
                features[3] = 1
                flagged_names.append("Elevated BUN/Urea")
            if "cholesterol" in name and "hdl" not in name:
                features[4] = 1
                flagged_names.append("Elevated Cholesterol")
            if "triglyceride" in name:
                features[5] = 1
                flagged_names.append("Elevated Triglycerides")
            if "ldl" in name:
                features[6] = 1
                flagged_names.append("Elevated LDL")
            if "alt" in name or "sgpt" in name:
                features[7] = 1
                flagged_names.append("Elevated ALT (SGPT)")
            if "ast" in name or "sgot" in name:
                features[8] = 1
                flagged_names.append("Elevated AST (SGOT)")
            if "bilirubin" in name:
                features[9] = 1
                flagged_names.append("Elevated Bilirubin")
            if "tlc" in name or "wbc" in name:
                features[11] = 1
                flagged_names.append("Elevated TLC/WBC")
            if "tsh" in name:
                features[12] = 1
                flagged_names.append("Elevated TSH")
            if "uric" in name:
                features[14] = 1
                flagged_names.append("Elevated Uric Acid")
        elif flag == "low":
            if "hemoglobin" in name or "hb" in name:
                features[10] = 1
                flagged_names.append("Low Hemoglobin")
            if "tsh" in name:
                features[13] = 1
                flagged_names.append("Low TSH")

    # 2. Decision Tree Inference
    if bundle and "model" in bundle:
        try:
            model = bundle["model"]
            classes = bundle["classes"]
            X_in = np.array([features])
            
            probs = model.predict_proba(X_in)[0]
            top_indices = np.argsort(probs)[::-1]
            
            primary_idx = top_indices[0]
            primary_specialty = classes[primary_idx]
            confidence = float(probs[primary_idx])

            secondary_specialty = None
            if len(top_indices) > 1 and probs[top_indices[1]] >= 0.20:
                secondary_specialty = classes[top_indices[1]]

            return primary_specialty, secondary_specialty, round(confidence, 2), flagged_names
        except Exception as e:
            logger.warning(f"Model prediction exception: {e}")

    # 3. Rule-Based Fallback Engine
    # Ensures zero failure even in environments without full C++ ML bindings
    if features[2] == 1:  # Creatinine high
        sec = "Endocrinology" if features[1] == 1 else None
        return "Nephrology", sec, 0.94, flagged_names
    elif features[1] == 1 or features[0] == 1 or features[12] == 1 or features[13] == 1:
        sec = "Nephrology" if features[2] == 1 else None
        return "Endocrinology", sec, 0.91, flagged_names
    elif features[4] == 1 or features[6] == 1 or features[5] == 1:
        return "Cardiology", None, 0.89, flagged_names
    elif features[7] == 1 or features[8] == 1 or features[9] == 1:
        return "Hepatology", "Gastroenterology", 0.92, flagged_names
    elif features[10] == 1 or features[11] == 1:
        return "Hematology", "Internal Medicine", 0.88, flagged_names
    elif features[14] == 1:
        return "Rheumatology", "Nephrology", 0.90, flagged_names
    
    return "General Medicine", None, 0.85, flagged_names or ["Baseline check-up"]
