"""
HealthSync Seed Medical References Script
Populates the `Medical_Reference` table with standardized Pakistani diagnostic lab ranges:
- Complete Blood Count (CBC)
- Diabetes & Glycemic Panel
- Renal Function Tests (RFT / Kidney)
- Liver Function Tests (LFT)
- Lipid Profile (Cardiovascular)
- Thyroid Profile
- Serum Electrolytes & Vitamins

Idempotent: Safe to run repeatedly; inserts new markers and updates existing ones.
"""

import sys
import os
from decimal import Decimal

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.connection import SessionLocal, init_db
from database.models import MedicalReference

# Curated reference standards from top Pakistani diagnostic protocols (Chughtai, IDC, AKUH, SKMCH)
PAKISTAN_LAB_MEDICAL_REFERENCES = [
    # ── Complete Blood Count (CBC) ──
    {
        "marker_name": "Hemoglobin",
        "min_value": Decimal("12.00"),
        "max_value": Decimal("16.50"),
        "standard_unit": "g/dL",
        "assoc_specialty": "Hematology"
    },
    {
        "marker_name": "Total Leukocyte Count (TLC)",
        "min_value": Decimal("4000.00"),
        "max_value": Decimal("11000.00"),
        "standard_unit": "/mcL",
        "assoc_specialty": "Infectious Disease"
    },
    {
        "marker_name": "Platelets",
        "min_value": Decimal("150000.00"),
        "max_value": Decimal("450000.00"),
        "standard_unit": "/mcL",
        "assoc_specialty": "Hematology"
    },
    {
        "marker_name": "Red Blood Cell (RBC) Count",
        "min_value": Decimal("4.20"),
        "max_value": Decimal("5.90"),
        "standard_unit": "mil/mcL",
        "assoc_specialty": "Hematology"
    },
    {
        "marker_name": "Hematocrit (PCV)",
        "min_value": Decimal("36.00"),
        "max_value": Decimal("50.00"),
        "standard_unit": "%",
        "assoc_specialty": "Hematology"
    },
    {
        "marker_name": "MCV",
        "min_value": Decimal("80.00"),
        "max_value": Decimal("100.00"),
        "standard_unit": "fL",
        "assoc_specialty": "Hematology"
    },
    {
        "marker_name": "MCH",
        "min_value": Decimal("27.00"),
        "max_value": Decimal("33.00"),
        "standard_unit": "pg",
        "assoc_specialty": "Hematology"
    },
    {
        "marker_name": "MCHC",
        "min_value": Decimal("32.00"),
        "max_value": Decimal("36.00"),
        "standard_unit": "g/dL",
        "assoc_specialty": "Hematology"
    },
    {
        "marker_name": "Neutrophils",
        "min_value": Decimal("40.00"),
        "max_value": Decimal("75.00"),
        "standard_unit": "%",
        "assoc_specialty": "Infectious Disease"
    },
    {
        "marker_name": "Lymphocytes",
        "min_value": Decimal("20.00"),
        "max_value": Decimal("45.00"),
        "standard_unit": "%",
        "assoc_specialty": "Hematology"
    },
    {
        "marker_name": "Eosinophils",
        "min_value": Decimal("1.00"),
        "max_value": Decimal("6.00"),
        "standard_unit": "%",
        "assoc_specialty": "Immunology"
    },
    {
        "marker_name": "ESR",
        "min_value": Decimal("0.00"),
        "max_value": Decimal("20.00"),
        "standard_unit": "mm/hr",
        "assoc_specialty": "Internal Medicine"
    },

    # ── Glycemic Panel & Diabetes ──
    {
        "marker_name": "Fasting Blood Sugar (FBS)",
        "min_value": Decimal("70.00"),
        "max_value": Decimal("100.00"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Endocrinology"
    },
    {
        "marker_name": "Random Blood Sugar (RBS)",
        "min_value": Decimal("70.00"),
        "max_value": Decimal("140.00"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Endocrinology"
    },
    {
        "marker_name": "HbA1c",
        "min_value": Decimal("4.00"),
        "max_value": Decimal("5.60"),
        "standard_unit": "%",
        "assoc_specialty": "Endocrinology"
    },
    {
        "marker_name": "Postprandial Blood Sugar",
        "min_value": Decimal("70.00"),
        "max_value": Decimal("140.00"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Endocrinology"
    },

    # ── Renal Function Tests (RFT / Kidney) ──
    {
        "marker_name": "Serum Creatinine",
        "min_value": Decimal("0.60"),
        "max_value": Decimal("1.20"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Nephrology"
    },
    {
        "marker_name": "Blood Urea",
        "min_value": Decimal("15.00"),
        "max_value": Decimal("45.00"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Nephrology"
    },
    {
        "marker_name": "Blood Urea Nitrogen (BUN)",
        "min_value": Decimal("7.00"),
        "max_value": Decimal("20.00"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Nephrology"
    },
    {
        "marker_name": "Serum Uric Acid",
        "min_value": Decimal("3.50"),
        "max_value": Decimal("7.20"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Rheumatology"
    },
    {
        "marker_name": "eGFR",
        "min_value": Decimal("90.00"),
        "max_value": Decimal("120.00"),
        "standard_unit": "mL/min",
        "assoc_specialty": "Nephrology"
    },

    # ── Liver Function Tests (LFT) ──
    {
        "marker_name": "Total Bilirubin",
        "min_value": Decimal("0.20"),
        "max_value": Decimal("1.20"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Gastroenterology"
    },
    {
        "marker_name": "Direct Bilirubin",
        "min_value": Decimal("0.00"),
        "max_value": Decimal("0.30"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Gastroenterology"
    },
    {
        "marker_name": "ALT (SGPT)",
        "min_value": Decimal("7.00"),
        "max_value": Decimal("56.00"),
        "standard_unit": "U/L",
        "assoc_specialty": "Hepatology"
    },
    {
        "marker_name": "AST (SGOT)",
        "min_value": Decimal("10.00"),
        "max_value": Decimal("40.00"),
        "standard_unit": "U/L",
        "assoc_specialty": "Hepatology"
    },
    {
        "marker_name": "Alkaline Phosphatase (ALP)",
        "min_value": Decimal("44.00"),
        "max_value": Decimal("147.00"),
        "standard_unit": "U/L",
        "assoc_specialty": "Hepatology"
    },
    {
        "marker_name": "Total Protein",
        "min_value": Decimal("6.00"),
        "max_value": Decimal("8.30"),
        "standard_unit": "g/dL",
        "assoc_specialty": "Gastroenterology"
    },
    {
        "marker_name": "Serum Albumin",
        "min_value": Decimal("3.50"),
        "max_value": Decimal("5.00"),
        "standard_unit": "g/dL",
        "assoc_specialty": "Gastroenterology"
    },

    # ── Lipid Profile (Cardiovascular) ──
    {
        "marker_name": "Total Cholesterol",
        "min_value": Decimal("125.00"),
        "max_value": Decimal("200.00"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Cardiology"
    },
    {
        "marker_name": "Triglycerides",
        "min_value": Decimal("50.00"),
        "max_value": Decimal("150.00"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Cardiology"
    },
    {
        "marker_name": "HDL Cholesterol",
        "min_value": Decimal("40.00"),
        "max_value": Decimal("60.00"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Cardiology"
    },
    {
        "marker_name": "LDL Cholesterol",
        "min_value": Decimal("50.00"),
        "max_value": Decimal("100.00"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Cardiology"
    },
    {
        "marker_name": "VLDL Cholesterol",
        "min_value": Decimal("10.00"),
        "max_value": Decimal("30.00"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Cardiology"
    },

    # ── Thyroid Profile ──
    {
        "marker_name": "TSH",
        "min_value": Decimal("0.40"),
        "max_value": Decimal("4.50"),
        "standard_unit": "uIU/mL",
        "assoc_specialty": "Endocrinology"
    },
    {
        "marker_name": "Free T3",
        "min_value": Decimal("2.30"),
        "max_value": Decimal("4.20"),
        "standard_unit": "pg/mL",
        "assoc_specialty": "Endocrinology"
    },
    {
        "marker_name": "Free T4",
        "min_value": Decimal("0.80"),
        "max_value": Decimal("1.80"),
        "standard_unit": "ng/dL",
        "assoc_specialty": "Endocrinology"
    },

    # ── Electrolytes & Essential Vitamins ──
    {
        "marker_name": "Serum Sodium",
        "min_value": Decimal("135.00"),
        "max_value": Decimal("145.00"),
        "standard_unit": "mEq/L",
        "assoc_specialty": "Nephrology"
    },
    {
        "marker_name": "Serum Potassium",
        "min_value": Decimal("3.50"),
        "max_value": Decimal("5.10"),
        "standard_unit": "mEq/L",
        "assoc_specialty": "Cardiology"
    },
    {
        "marker_name": "Serum Calcium",
        "min_value": Decimal("8.50"),
        "max_value": Decimal("10.50"),
        "standard_unit": "mg/dL",
        "assoc_specialty": "Endocrinology"
    },
    {
        "marker_name": "Vitamin D (25-OH)",
        "min_value": Decimal("30.00"),
        "max_value": Decimal("100.00"),
        "standard_unit": "ng/mL",
        "assoc_specialty": "Endocrinology"
    },
    {
        "marker_name": "Vitamin B12",
        "min_value": Decimal("200.00"),
        "max_value": Decimal("900.00"),
        "standard_unit": "pg/mL",
        "assoc_specialty": "Hematology"
    },
    {
        "marker_name": "C-Reactive Protein (CRP)",
        "min_value": Decimal("0.00"),
        "max_value": Decimal("5.00"),
        "standard_unit": "mg/L",
        "assoc_specialty": "Internal Medicine"
    },
]


def seed_medical_references():
    """Seeds or updates medical reference standards in the database."""
    print("Initializing database schema...")
    init_db()

    db = SessionLocal()
    inserted_count = 0
    updated_count = 0

    try:
        print(f"Starting seed of {len(PAKISTAN_LAB_MEDICAL_REFERENCES)} standard diagnostic biomarkers...")
        for ref_data in PAKISTAN_LAB_MEDICAL_REFERENCES:
            existing = (
                db.query(MedicalReference)
                .filter(MedicalReference.marker_name == ref_data["marker_name"])
                .first()
            )
            if existing:
                existing.min_value = ref_data["min_value"]
                existing.max_value = ref_data["max_value"]
                existing.standard_unit = ref_data["standard_unit"]
                existing.assoc_specialty = ref_data["assoc_specialty"]
                updated_count += 1
            else:
                new_ref = MedicalReference(
                    marker_name=ref_data["marker_name"],
                    min_value=ref_data["min_value"],
                    max_value=ref_data["max_value"],
                    standard_unit=ref_data["standard_unit"],
                    assoc_specialty=ref_data["assoc_specialty"],
                )
                db.add(new_ref)
                inserted_count += 1

        db.commit()
        print(
            f"Successfully seeded Medical References:\n"
            f"  - Newly Created: {inserted_count}\n"
            f"  - Updated Existing: {updated_count}\n"
            f"  - Total Active References: {inserted_count + updated_count}"
        )
    except Exception as e:
        db.rollback()
        print(f"Error during seeding: {e}", file=sys.stderr)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_medical_references()
