"""FastAPI routes for Phase 3 predictive stockout intelligence, uncertainty, risk ranking, and XAI."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.modules.explainable_ai.explainer import build_prediction_explanation
from app.modules.predictive_stockout.models import TrainedModelBundle
from app.modules.predictive_stockout.risk_ranking import RiskWeights, rank_network_risks
from app.modules.predictive_stockout.service import (
    TrainingJobState,
    get_active_bundle,
    get_bundle_file_size_bytes,
    get_cached_panel,
    get_job_state,
    get_latest_job_state,
    submit_training_job,
)
from app.modules.predictive_stockout.stockout import simulate_pair_stockout
from app.schemas.forecasting import (
    DailyForecastPoint,
    MedicineForecastResponse,
    ModelEvaluationResponse,
    ModelStatusResponse,
    ModelTrainRequest,
    PredictionExplanationResponse,
    PredictionUncertaintyResponse,
    RiskItemRecord,
    RiskRankingResponse,
    TrainingJobResponse,
    UncertaintyPoint,
)

router = APIRouter(tags=["forecasting"])


def _job_to_schema(job: TrainingJobState | None) -> TrainingJobResponse | None:
    if job is None:
        return None
    return TrainingJobResponse(
        job_id=job.job_id,
        mode=job.mode,
        seed=job.seed,
        status=job.status,
        submitted_at_utc=job.submitted_at_utc,
        started_at_utc=job.started_at_utc,
        finished_at_utc=job.finished_at_utc,
        error=job.error,
        selected_model_name=job.selected_model_name,
        training_duration_seconds=job.training_duration_seconds,
        evaluation_duration_seconds=job.evaluation_duration_seconds,
        artifact_path=job.artifact_path,
    )


def _require_trained_bundle() -> TrainedModelBundle:
    bundle = get_active_bundle()
    if bundle is None:
        raise HTTPException(
            status_code=409,
            detail="No trained forecasting models found. Run POST /api/v1/models/train first; fabricated forecasts are disabled.",
        )
    return bundle


def _require_panel_and_pair(facility_id: str, medicine_id: str):
    try:
        panel = get_cached_panel()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if facility_id not in panel.fac_idx:
        raise HTTPException(status_code=404, detail=f"Facility '{facility_id}' not found.")
    if medicine_id not in panel.med_idx:
        raise HTTPException(status_code=404, detail=f"Medicine '{medicine_id}' not found.")
    return panel


@router.get("/models/status", response_model=ModelStatusResponse, summary="Get trained model status")
def get_model_status() -> ModelStatusResponse:
    bundle = get_active_bundle()
    last_job = _job_to_schema(get_latest_job_state())
    if bundle is None:
        return ModelStatusResponse(
            trained=False,
            active_or_last_job=last_job,
            notice="Models have not been trained yet. Forecasts will not be fabricated.",
        )
    return ModelStatusResponse(
        trained=True,
        bundle_version=bundle.bundle_version,
        mode=bundle.mode,
        dataset_preset=bundle.dataset_preset,
        seed=bundle.seed,
        trained_at_utc=bundle.trained_at_utc,
        training_duration_seconds=bundle.training_duration_seconds,
        evaluation_duration_seconds=bundle.evaluation_duration_seconds,
        selected_model_name=bundle.selected_model_name,
        selection_criterion=bundle.selection_criterion,
        feature_count=len(bundle.feature_names),
        artifact_size_bytes=get_bundle_file_size_bytes(),
        active_or_last_job=last_job,
        notice="Simulated prototype model bundle loaded from local artifact storage.",
    )


@router.post("/models/train", response_model=TrainingJobResponse, summary="Train forecasting models")
def trigger_model_training(payload: ModelTrainRequest) -> TrainingJobResponse:
    try:
        get_cached_panel()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    job = submit_training_job(
        mode=payload.mode,
        seed=payload.seed,
        background=payload.background,
    )
    resp = _job_to_schema(job)
    if not (resp is not None):
        raise RuntimeError('Invariant violated: resp is not None')
    return resp


@router.get("/models/jobs/{job_id}", response_model=TrainingJobResponse, summary="Get training job status")
def get_training_job_status(job_id: str) -> TrainingJobResponse:
    job = get_job_state(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Training job '{job_id}' not found.")
    resp = _job_to_schema(job)
    if not (resp is not None):
        raise RuntimeError('Invariant violated: resp is not None')
    return resp


@router.get("/models/evaluation", response_model=ModelEvaluationResponse, summary="Get model comparison and evaluation metrics")
def get_model_evaluation() -> ModelEvaluationResponse:
    bundle = _require_trained_bundle()
    return ModelEvaluationResponse(
        trained=True,
        bundle_version=bundle.bundle_version,
        mode=bundle.mode,
        dataset_preset=bundle.dataset_preset,
        seed=bundle.seed,
        selected_model_name=bundle.selected_model_name,
        selection_criterion=bundle.selection_criterion,
        training_duration_seconds=bundle.training_duration_seconds,
        evaluation_duration_seconds=bundle.evaluation_duration_seconds,
        split_metadata=bundle.split_metadata,
        validation_report=bundle.validation_report,
        test_report=bundle.test_report,
        feature_importances=bundle.feature_importances,
    )


@router.get(
    "/forecasts/medicine/{facility_id}/{medicine_id}",
    response_model=MedicineForecastResponse,
    summary="Get probabilistic 7d/14d/30d demand and stockout forecast",
)
def get_medicine_forecast(
    facility_id: str,
    medicine_id: str,
    horizon_days: int = Query(default=14, ge=1, le=30, description="Forecast horizon in days (e.g. 7, 14, 30)"),
) -> MedicineForecastResponse:
    bundle = _require_trained_bundle()
    panel = _require_panel_and_pair(facility_id, medicine_id)
    sim = simulate_pair_stockout(
        panel=panel,
        bundle=bundle,
        facility_id=facility_id,
        medicine_id=medicine_id,
        horizon_days=horizon_days,
    )
    return MedicineForecastResponse(
        facility_id=sim.facility_id,
        facility_name=sim.facility_name,
        facility_type=sim.facility_type,
        medicine_id=sim.medicine_id,
        generic_name=sim.generic_name,
        criticality_level=sim.criticality_level,
        horizon_days=sim.horizon_days,
        forecast_origin_date=sim.forecast_origin_date,
        model_used=sim.model_used,
        n_simulations=sim.n_simulations,
        current_available_inventory=sim.current_available_inventory,
        current_reserved_inventory=sim.current_reserved_inventory,
        expiring_within_horizon_units=sim.expiring_within_horizon_units,
        effective_lead_time_days=sim.effective_lead_time_days,
        reorder_point_units=sim.reorder_point_units,
        recommended_safety_stock=sim.recommended_safety_stock,
        total_expected_demand=sim.total_expected_demand,
        total_lower_demand=sim.total_lower_demand,
        total_upper_demand=sim.total_upper_demand,
        probability_of_stockout=sim.probability_of_stockout,
        expected_unmet_demand=sim.expected_unmet_demand,
        estimated_stockout_date=sim.estimated_stockout_date,
        estimated_days_before_intervention=sim.estimated_days_before_intervention,
        daily_trajectory=[DailyForecastPoint(**pt) for pt in sim.daily_trajectory],
    )


@router.get(
    "/forecasts/uncertainty/{facility_id}/{medicine_id}",
    response_model=PredictionUncertaintyResponse,
    summary="Get prediction intervals and inventory uncertainty quantiles",
)
def get_prediction_uncertainty(
    facility_id: str,
    medicine_id: str,
    horizon_days: int = Query(default=14, ge=1, le=30),
) -> PredictionUncertaintyResponse:
    bundle = _require_trained_bundle()
    panel = _require_panel_and_pair(facility_id, medicine_id)
    sim = simulate_pair_stockout(
        panel=panel,
        bundle=bundle,
        facility_id=facility_id,
        medicine_id=medicine_id,
        horizon_days=horizon_days,
    )
    return PredictionUncertaintyResponse(
        facility_id=sim.facility_id,
        medicine_id=sim.medicine_id,
        horizon_days=sim.horizon_days,
        forecast_origin_date=sim.forecast_origin_date,
        model_used=sim.model_used,
        total_expected_demand=sim.total_expected_demand,
        total_lower_demand=sim.total_lower_demand,
        total_upper_demand=sim.total_upper_demand,
        probability_of_stockout=sim.probability_of_stockout,
        expected_unmet_demand=sim.expected_unmet_demand,
        daily_uncertainty=[
            UncertaintyPoint(
                day_offset=pt["day_offset"],
                forecast_date=pt["forecast_date"],
                expected_daily_demand=pt["expected_daily_demand"],
                lower_q10_demand=pt["lower_daily_demand"],
                upper_q90_demand=pt["upper_daily_demand"],
                interval_width=round(pt["upper_daily_demand"] - pt["lower_daily_demand"], 3),
                projected_inventory_p10=pt["projected_available_inventory_p10"],
                projected_inventory_p50=pt["projected_available_inventory_p50"],
                projected_inventory_p90=pt["projected_available_inventory_p90"],
            )
            for pt in sim.daily_trajectory
        ],
    )


@router.get(
    "/forecasts/explain/{facility_id}/{medicine_id}",
    response_model=PredictionExplanationResponse,
    summary="Get deterministic explainable prediction evidence",
)
def get_prediction_explanation(
    facility_id: str,
    medicine_id: str,
    horizon_days: int = Query(default=14, ge=1, le=30),
) -> PredictionExplanationResponse:
    bundle = _require_trained_bundle()
    panel = _require_panel_and_pair(facility_id, medicine_id)
    sim = simulate_pair_stockout(
        panel=panel,
        bundle=bundle,
        facility_id=facility_id,
        medicine_id=medicine_id,
        horizon_days=horizon_days,
    )
    explanation = build_prediction_explanation(panel=panel, bundle=bundle, stockout=sim)
    return PredictionExplanationResponse(**explanation)


@router.get(
    "/risk/facility/{facility_id}",
    response_model=RiskRankingResponse,
    summary="Get prioritized shortage risks for a single facility",
)
def get_facility_shortage_risk(
    facility_id: str,
    horizon_days: int = Query(default=14, ge=1, le=30),
    criticality_level: str | None = Query(default=None),
    risk_tier: str | None = Query(default=None),
    w_stockout_probability: float = Query(default=0.32, ge=0.0, le=10.0),
    w_criticality: float = Query(default=0.24, ge=0.0, le=10.0),
    w_expected_unmet_demand: float = Query(default=0.20, ge=0.0, le=10.0),
    w_time_to_shortage: float = Query(default=0.14, ge=0.0, le=10.0),
    w_replenishment_delay: float = Query(default=0.10, ge=0.0, le=10.0),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> RiskRankingResponse:
    bundle = _require_trained_bundle()
    try:
        panel = get_cached_panel()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if facility_id not in panel.fac_idx:
        raise HTTPException(status_code=404, detail=f"Facility '{facility_id}' not found.")

    weights = RiskWeights(
        stockout_probability=w_stockout_probability,
        criticality=w_criticality,
        expected_unmet_demand=w_expected_unmet_demand,
        time_to_shortage=w_time_to_shortage,
        replenishment_delay=w_replenishment_delay,
    )
    norm_w, ranked = rank_network_risks(panel=panel, bundle=bundle, horizon_days=horizon_days, weights=weights)
    filtered = [
        r for r in ranked
        if r["facility_id"] == facility_id
        and (criticality_level is None or r["criticality_level"] == criticality_level)
        and (risk_tier is None or r["risk_tier"] == risk_tier)
    ]
    page = filtered[offset : offset + limit]
    return RiskRankingResponse(
        horizon_days=horizon_days,
        model_used=bundle.selected_model_name,
        normalized_weights={
            "stockout_probability": norm_w.stockout_probability,
            "criticality": norm_w.criticality,
            "expected_unmet_demand": norm_w.expected_unmet_demand,
            "time_to_shortage": norm_w.time_to_shortage,
            "replenishment_delay": norm_w.replenishment_delay,
        },
        total=len(filtered),
        limit=limit,
        offset=offset,
        items=[RiskItemRecord(**item) for item in page],
    )


@router.get(
    "/risk/network",
    response_model=RiskRankingResponse,
    summary="Get network-wide prioritized medicine shortage risks",
)
def get_network_shortage_risk(
    horizon_days: int = Query(default=14, ge=1, le=30),
    facility_type: str | None = Query(default=None),
    zone: str | None = Query(default=None),
    criticality_level: str | None = Query(default=None),
    risk_tier: str | None = Query(default=None),
    min_stockout_probability: float | None = Query(default=None, ge=0.0, le=1.0),
    w_stockout_probability: float = Query(default=0.32, ge=0.0, le=10.0),
    w_criticality: float = Query(default=0.24, ge=0.0, le=10.0),
    w_expected_unmet_demand: float = Query(default=0.20, ge=0.0, le=10.0),
    w_time_to_shortage: float = Query(default=0.14, ge=0.0, le=10.0),
    w_replenishment_delay: float = Query(default=0.10, ge=0.0, le=10.0),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> RiskRankingResponse:
    bundle = _require_trained_bundle()
    try:
        panel = get_cached_panel()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    weights = RiskWeights(
        stockout_probability=w_stockout_probability,
        criticality=w_criticality,
        expected_unmet_demand=w_expected_unmet_demand,
        time_to_shortage=w_time_to_shortage,
        replenishment_delay=w_replenishment_delay,
    )
    norm_w, ranked = rank_network_risks(panel=panel, bundle=bundle, horizon_days=horizon_days, weights=weights)
    filtered = [
        r for r in ranked
        if (facility_type is None or r["facility_type"] == facility_type)
        and (zone is None or r["zone"] == zone)
        and (criticality_level is None or r["criticality_level"] == criticality_level)
        and (risk_tier is None or r["risk_tier"] == risk_tier)
        and (min_stockout_probability is None or r["probability_of_stockout"] >= min_stockout_probability)
    ]
    page = filtered[offset : offset + limit]
    return RiskRankingResponse(
        horizon_days=horizon_days,
        model_used=bundle.selected_model_name,
        normalized_weights={
            "stockout_probability": norm_w.stockout_probability,
            "criticality": norm_w.criticality,
            "expected_unmet_demand": norm_w.expected_unmet_demand,
            "time_to_shortage": norm_w.time_to_shortage,
            "replenishment_delay": norm_w.replenishment_delay,
        },
        total=len(filtered),
        limit=limit,
        offset=offset,
        items=[RiskItemRecord(**item) for item in page],
    )
