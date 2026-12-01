"""
HealthSync Triage, Longitudinal Trends & Redundancy Router
Exposes:
- GET /api/biomarkers/{patientId}/trends (US-09)
- GET /api/summary/{patientId} (US-10)
- POST /api/triage/{patientId} (US-11)
- POST /api/redundancy/check (US-12)
"""

from uuid import UUID
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database.connection import get_db
from app.schemas.triage_schemas import (
    BiomarkerTrendResponse,
    DeltaSummaryResponse,
    TriageRequest,
    TriageResponse,
    RedundancyCheckRequest,
    RedundancyCheckResponse
)
from app.services.trend_service import (
    get_biomarker_time_series,
    generate_patient_delta_summary
)
from app.services.triage_service import (
    perform_specialty_triage,
    check_redundant_testing
)

router = APIRouter(prefix="/api", tags=["Analytics, Trends & AI Triage"])


@router.get(
    "/biomarkers/{patientId}/trends",
    response_model=BiomarkerTrendResponse,
    summary="Fetch longitudinal biomarker time-series data with threshold overlay"
)
async def get_patient_biomarker_trends(
    patientId: UUID,
    marker_name: str = Query(..., description="Biomarker name to track (e.g. HbA1c, Fasting Glucose, Serum Creatinine)"),
    range: str = Query("all", alias="range", description="Time window filter: '3M', '6M', '1Y', or 'all'"),
    db: Session = Depends(get_db)
):
    """
    Realizes US-09:
    Renders time-series observations for GraphVisualization component.
    Includes target reference ranges and auto-computed delta indicator text.
    """
    return get_biomarker_time_series(patientId, marker_name, range, db)


@router.get(
    "/summary/{patientId}",
    response_model=DeltaSummaryResponse,
    summary="Generate plain-language delta health summary across historical reports"
)
async def get_patient_delta_summary(
    patientId: UUID,
    db: Session = Depends(get_db)
):
    """
    Realizes US-10:
    Generates an automated, plain-language delta narrative across recent laboratory history (requires >= 3 reports).
    """
    return generate_patient_delta_summary(patientId, db)


@router.post(
    "/triage/{patientId}",
    response_model=TriageResponse,
    summary="Classify abnormal biomarker pattern to clinical specialty via Decision Tree"
)
async def triage_patient_specialty(
    patientId: UUID,
    request: Optional[TriageRequest] = None,
    db: Session = Depends(get_db)
):
    """
    Realizes US-11 and enforces NFR-C-02:
    Evaluates abnormal biomarker pattern using the trained Decision-Tree classifier (.pkl).
    Returns recommended specialty, secondary specialty, confidence score, and mandatory safety disclaimer.
    """
    flags = [f.model_dump() for f in request.abnormal_flags] if request and request.abnormal_flags else None
    return perform_specialty_triage(patientId, flags, db)


@router.post(
    "/redundancy/check",
    response_model=RedundancyCheckResponse,
    summary="Detect duplicate diagnostic tests within a 30-day window"
)
async def check_duplicate_test(
    request: RedundancyCheckRequest,
    db: Session = Depends(get_db)
):
    """
    Realizes US-12:
    Prevents redundant, expensive laboratory tests by checking if a similar diagnostic test
    was already performed and verified within a 30-day window.
    """
    try:
        p_uuid = UUID(request.patient_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid patient_id format. Must be a valid UUID."
        )

    return check_redundant_testing(p_uuid, request.test_category, db, window_days=30)
