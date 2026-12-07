"""Typed Pydantic v2 schemas for MEDNEXUS Phase 2 synthetic data endpoints."""

from __future__ import annotations

from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated response wrapper."""

    total: int
    limit: int
    offset: int
    items: list[T]


class DatasetStatusResponse(BaseModel):
    """Dataset readiness and metadata stored in SQLite."""

    initialized: bool
    db_path: str
    preset: str | None = None
    seed: int | None = None
    start_date: str | None = None
    end_date: str | None = None
    num_days: int = 0
    num_facilities: int = 0
    num_medicines: int = 0
    num_suppliers: int = 0
    num_routes: int = 0
    num_scenarios: int = 0
    total_demand_records: int = 0
    total_batches: int = 0
    total_movements: int = 0
    generated_at_utc: str | None = None
    generation_seconds: float | None = None
    validation_passed: bool = False
    is_simulated: bool = True
    simulation_notice: str


class DatasetGenerateRequest(BaseModel):
    """Request payload for triggering deterministic dataset generation."""

    preset: Literal["demo", "research"] = "demo"
    seed: int = Field(default=42, ge=0, le=2_147_483_647)


class FacilityRecord(BaseModel):
    facility_id: str
    name: str
    facility_type: str
    zone: str
    latitude: float
    longitude: float
    bed_capacity: int
    daily_patient_throughput: int
    storage_capacity_units: int
    cold_chain_capable: bool
    ultra_cold_capable: bool
    is_simulated: bool


class SupplierRecord(BaseModel):
    supplier_id: str
    name: str
    region: str
    cold_chain_certified: bool
    base_lead_time_days: int
    lead_time_std_days: float
    delay_probability: float
    mean_delay_days: float
    reliability_score: float
    unit_cost_multiplier: float
    is_simulated: bool


class MedicineRecord(BaseModel):
    medicine_id: str
    generic_name: str
    category: str
    dosage_form: str
    strength: str
    unit_of_inventory: str
    criticality_level: str
    storage_requirement: str
    shelf_life_days: int
    simulated_unit_cost_inr: float
    base_lead_time_days: int
    primary_supplier_id: str
    is_simulated: bool


class InventoryBatchRecord(BaseModel):
    batch_id: str
    batch_code: str
    facility_id: str
    medicine_id: str
    supplier_id: str
    manufacturing_date: str
    expiry_date: str
    received_date: str
    initial_qty: int
    available_qty: int
    reserved_qty: int
    acquisition_cost_inr: float
    storage_requirement: str
    storage_compatible: bool
    status: str


class StockMovementRecord(BaseModel):
    movement_id: int
    movement_date: str
    facility_id: str
    medicine_id: str
    batch_id: str
    movement_type: str
    quantity_delta: int
    related_facility_id: str | None
    reference_id: str
    notes: str


class DailyDemandRecord(BaseModel):
    record_id: int
    record_date: str
    day_index: int
    facility_id: str
    medicine_id: str
    opening_qty: int
    supplier_receipts_qty: int
    incoming_transfers_qty: int
    receipts_qty: int
    demand_qty: int
    fulfilled_demand_qty: int
    unmet_demand_qty: int
    expired_qty: int
    outgoing_transfers_qty: int
    closing_qty: int
    active_batch_count: int
    near_expiry_qty: int
    scenario_tag: str | None


class ExpiryBatchInfo(BaseModel):
    batch_id: str
    batch_code: str
    facility_id: str
    facility_name: str
    medicine_id: str
    generic_name: str
    category: str
    expiry_date: str
    days_to_expiry: int
    available_qty: int
    reserved_qty: int
    at_risk_value_inr: float
    storage_compatible: bool
    status: str


class TransportationRouteRecord(BaseModel):
    route_id: str
    origin_facility_id: str
    destination_facility_id: str
    distance_km: float
    travel_time_minutes: int
    transport_cost_per_unit: float
    fixed_dispatch_cost: float
    is_available: bool
    cold_chain_compatible: bool
    max_daily_capacity_units: int


class CrisisScenarioRecord(BaseModel):
    scenario_id: str
    code: str
    name: str
    scenario_type: str
    description: str
    severity: str
    start_day_offset: int
    duration_days: int
    affected_zones: list[str]
    affected_categories: list[str]
    parameters: dict[str, Any]
    is_simulated: bool


class NetworkSummaryResponse(BaseModel):
    """Real-time aggregated summary computed strictly from SQLite records."""

    initialized: bool
    preset: str | None
    seed: int | None
    start_date: str | None
    end_date: str | None
    num_days: int
    facility_counts_by_type: dict[str, int]
    medicine_counts_by_criticality: dict[str, int]
    total_suppliers: int
    total_routes: int
    available_routes: int
    cold_chain_routes: int
    total_batches: int
    active_batches: int
    expired_batches: int
    depleted_batches: int
    current_available_units: int
    current_reserved_units: int
    total_demand_units: int
    total_fulfilled_units: int
    total_unmet_units: int
    total_expired_units: int
    total_transfer_units: int
    scenario_count: int
    is_simulated: bool
    simulation_notice: str
