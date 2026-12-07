"""Typed Pydantic v2 schemas for MEDNEXUS Phase 3 predictive stockout & explainability endpoints."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ModelTrainRequest(BaseModel):
    mode: Literal["demo", "research"] = "demo"
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    background: bool = True


class TrainingJobResponse(BaseModel):
    job_id: str
    mode: str
    seed: int
    status: str
    submitted_at_utc: str
    started_at_utc: str | None = None
    finished_at_utc: str | None = None
    error: str | None = None
    selected_model_name: str | None = None
    training_duration_seconds: float | None = None
    evaluation_duration_seconds: float | None = None
    artifact_path: str | None = None


class ModelStatusResponse(BaseModel):
    trained: bool
    bundle_version: str | None = None
    mode: str | None = None
    dataset_preset: str | None = None
    seed: int | None = None
    trained_at_utc: str | None = None
    training_duration_seconds: float | None = None
    evaluation_duration_seconds: float | None = None
    selected_model_name: str | None = None
    selection_criterion: str | None = None
    feature_count: int = 0
    artifact_size_bytes: int | None = None
    active_or_last_job: TrainingJobResponse | None = None
    notice: str


class ModelEvaluationResponse(BaseModel):
    trained: bool
    bundle_version: str
    mode: str
    dataset_preset: str
    seed: int
    selected_model_name: str
    selection_criterion: str
    training_duration_seconds: float
    evaluation_duration_seconds: float
    split_metadata: dict[str, Any]
    validation_report: dict[str, Any]
    test_report: dict[str, Any]
    feature_importances: dict[str, float]


class DailyForecastPoint(BaseModel):
    day_offset: int
    forecast_date: str
    expected_daily_demand: float
    lower_daily_demand: float
    upper_daily_demand: float
    projected_available_inventory_mean: float
    projected_available_inventory_p50: float
    projected_available_inventory_p10: float
    projected_available_inventory_p90: float
    projected_receipts_mean: float
    projected_fulfilled_demand_mean: float
    projected_expired_units_mean: float


class MedicineForecastResponse(BaseModel):
    facility_id: str
    facility_name: str
    facility_type: str
    medicine_id: str
    generic_name: str
    criticality_level: str
    horizon_days: int
    forecast_origin_date: str
    model_used: str
    n_simulations: int
    current_available_inventory: int
    current_reserved_inventory: int
    expiring_within_horizon_units: int
    effective_lead_time_days: float
    reorder_point_units: int
    recommended_safety_stock: int
    total_expected_demand: float
    total_lower_demand: float
    total_upper_demand: float
    probability_of_stockout: float
    expected_unmet_demand: float
    estimated_stockout_date: str | None
    estimated_days_before_intervention: int | None
    daily_trajectory: list[DailyForecastPoint]
    is_simulated: bool = True


class UncertaintyPoint(BaseModel):
    day_offset: int
    forecast_date: str
    expected_daily_demand: float
    lower_q10_demand: float
    upper_q90_demand: float
    interval_width: float
    projected_inventory_p10: float
    projected_inventory_p50: float
    projected_inventory_p90: float


class PredictionUncertaintyResponse(BaseModel):
    facility_id: str
    medicine_id: str
    horizon_days: int
    forecast_origin_date: str
    model_used: str
    nominal_interval_coverage: float = 0.80
    total_expected_demand: float
    total_lower_demand: float
    total_upper_demand: float
    probability_of_stockout: float
    expected_unmet_demand: float
    daily_uncertainty: list[UncertaintyPoint]


class PredictionExplanationResponse(BaseModel):
    facility_id: str
    medicine_id: str
    horizon_days: int
    forecast_origin_date: str
    model_used: str
    epistemic_note: str
    evidence: dict[str, Any]
    predictive_associations: list[str]
    causal_mechanisms: list[str]


class RiskItemRecord(BaseModel):
    rank: int
    facility_id: str
    facility_name: str
    facility_type: str
    zone: str
    medicine_id: str
    generic_name: str
    category: str
    criticality_level: str
    horizon_days: int
    current_available_inventory: int
    current_reserved_inventory: int
    expiring_within_horizon_units: int
    total_expected_demand: float
    probability_of_stockout: float
    expected_unmet_demand: float
    estimated_stockout_date: str | None
    estimated_days_before_intervention: int | None
    effective_lead_time_days: float
    expected_replenishment_delay_days: float
    reorder_point_units: int
    recommended_safety_stock: int
    risk_score: float
    risk_tier: str
    score_components: dict[str, float]


class RiskRankingResponse(BaseModel):
    horizon_days: int
    model_used: str
    normalized_weights: dict[str, float]
    total: int
    limit: int
    offset: int
    items: list[RiskItemRecord]
