"""
HealthSync Scientific Unit Formatter
Converts ASCII caret exponents & lab unit shorthand into proper mathematical superscript typography:
  - x10^9/l, x10^9/L, 10^9/L  -> ×10⁹/L
  - x10^12/l, x10^12/L        -> ×10¹²/L
  - x10^6/uL, 10^6/uL         -> ×10⁶/µL / 10⁶/µL
  - mm^3, /mm^3               -> mm³, /mm³
  - mL/min/1.73m^2            -> mL/min/1.73m²
  - g/dl -> g/dL, mg/dl -> mg/dL, fl -> fL, /ul -> /µL
Idempotent: calling it repeatedly on already-formatted strings returns the exact same string.
"""

import re
from typing import Optional, Tuple

_SUPERSCRIPT_MAP = str.maketrans({
    "0": "⁰",
    "1": "¹",
    "2": "²",
    "3": "³",
    "4": "⁴",
    "5": "⁵",
    "6": "⁶",
    "7": "⁷",
    "8": "⁸",
    "9": "⁹",
    "+": "⁺",
    "-": "⁻",
})

_CARET_EXPONENT_RE = re.compile(r"\^\s*([+-]?\d+)")
_MULT_TEN_RE = re.compile(r"(?<![A-Za-z])[xX\*]\s*10(?=[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻])")
_TRAILING_L_RE = re.compile(r"/\s*l\b")


def to_superscript(exponent: str) -> str:
    """Converts ASCII digits/signs into Unicode mathematical superscript characters."""
    return (exponent or "").translate(_SUPERSCRIPT_MAP)


def format_scientific_unit(unit: Optional[str]) -> str:
    """
    Formats any clinical/scientific unit string into clean mathematical superscript notation.
    Example: 'x10^9/l' -> '×10⁹/L', '10^6/uL' -> '10⁶/µL', 'mm^3' -> 'mm³'.
    """
    raw = (unit or "").strip()
    if not raw:
        return ""

    # 1. Convert any caret power (^6, ^9, ^12, ^-3, ^2, ^3) to real Unicode superscripts
    formatted = _CARET_EXPONENT_RE.sub(lambda m: to_superscript(m.group(1)), raw)

    # 2. Replace 'x10⁹' or '*10¹²' with proper mathematical multiplication sign '×10⁹'
    formatted = _MULT_TEN_RE.sub("×10", formatted)

    # 3. Normalize common clinical casing & micro symbol
    formatted = re.sub(r"\bg\s*/\s*dl\b", "g/dL", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"\bmg\s*/\s*dl\b", "mg/dL", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"\bmg\s*/\s*l\b", "mg/L", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"\bmmol\s*/\s*l\b", "mmol/L", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"\bmeq\s*/\s*l\b", "mEq/L", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"\buiu\s*/\s*ml\b", "µIU/mL", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"\bmiu\s*/\s*l\b", "mIU/L", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"\bng\s*/\s*ml\b", "ng/mL", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"\bpg\s*/\s*ml\b", "pg/mL", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"\biu\s*/\s*l\b", "IU/L", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"(?<![A-Za-z])u\s*/\s*l\b", "U/L", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"/\s*ul\b", "/µL", formatted, flags=re.IGNORECASE)
    formatted = re.sub(r"\bfl\b", "fL", formatted, flags=re.IGNORECASE)
    formatted = _TRAILING_L_RE.sub("/L", formatted)

    return formatted


def scale_reference_bounds_for_unit(
    min_ref: Optional[float],
    max_ref: Optional[float],
    ref_unit: Optional[str],
    observed_unit: Optional[str],
) -> Tuple[Optional[float], Optional[float]]:
    """
    Aligns canonical MedicalReference bounds (e.g. Platelets 150000-450000 /mcL)
    when the report stores values in ×10⁹/L (150-450 ×10⁹/L) or ×10¹²/L vs mil/mcL.
    """
    if min_ref is None or max_ref is None:
        return min_ref, max_ref

    ru = (ref_unit or "").lower().strip()
    ou = format_scientific_unit(observed_unit).lower()

    if ru in ("/mcl", "/ul", "/µl", "/cmm") and ("10⁹/l" in ou or "10^9/l" in ou or "10³/µl" in ou):
        return round(min_ref / 1000.0, 2), round(max_ref / 1000.0, 2)

    return min_ref, max_ref
