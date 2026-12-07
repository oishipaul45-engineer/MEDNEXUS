export interface PlannedModuleStatus {
  id: string;
  name: string;
  phase_status: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  phase: number;
  environment: string;
  timestamp_utc: string;
  uptime_seconds: number;
  python_version: string;
  cors_origins: string[];
  planned_modules: PlannedModuleStatus[];
}

export interface PaginatedResponse<T> {
  total: number;
  limit: number;
  offset: number;
  items: T[];
}

export interface DatasetStatusResponse {
  initialized: boolean;
  db_path: string;
  preset: string | null;
  seed: number | null;
  start_date: string | null;
  end_date: string | null;
  num_days: number;
  num_facilities: number;
  num_medicines: number;
  num_suppliers: number;
  num_routes: number;
  num_scenarios: number;
  total_demand_records: number;
  total_batches: number;
  total_movements: number;
  generated_at_utc: string | null;
  generation_seconds: number | null;
  validation_passed: boolean;
  is_simulated: boolean;
  simulation_notice: string;
}

export interface FacilityRecord {
  facility_id: string;
  name: string;
  facility_type: "warehouse" | "hospital" | "chc" | "phc";
  zone: string;
  latitude: number;
  longitude: number;
  bed_capacity: number;
  daily_patient_throughput: number;
  storage_capacity_units: number;
  cold_chain_capable: boolean;
  ultra_cold_capable: boolean;
  is_simulated: boolean;
}

export interface SupplierRecord {
  supplier_id: string;
  name: string;
  region: string;
  cold_chain_certified: boolean;
  base_lead_time_days: number;
  lead_time_std_days: number;
  delay_probability: number;
  mean_delay_days: number;
  reliability_score: number;
  unit_cost_multiplier: number;
  is_simulated: boolean;
}

export interface MedicineRecord {
  medicine_id: string;
  generic_name: string;
  category: string;
  dosage_form: string;
  strength: string;
  unit_of_inventory: string;
  criticality_level: "vital" | "essential" | "necessary";
  storage_requirement: string;
  shelf_life_days: number;
  simulated_unit_cost_inr: number;
  base_lead_time_days: number;
  primary_supplier_id: string;
  is_simulated: boolean;
}

export interface InventoryBatchRecord {
  batch_id: string;
  batch_code: string;
  facility_id: string;
  medicine_id: string;
  supplier_id: string;
  manufacturing_date: string;
  expiry_date: string;
  received_date: string;
  initial_qty: number;
  available_qty: number;
  reserved_qty: number;
  acquisition_cost_inr: number;
  storage_requirement: string;
  storage_compatible: boolean;
  status: "active" | "depleted" | "expired";
}

export interface ExpiryBatchInfo {
  batch_id: string;
  batch_code: string;
  facility_id: string;
  facility_name: string;
  medicine_id: string;
  generic_name: string;
  category: string;
  expiry_date: string;
  days_to_expiry: number;
  available_qty: number;
  reserved_qty: number;
  at_risk_value_inr: number;
  storage_compatible: boolean;
  status: string;
}

export interface TransportationRouteRecord {
  route_id: string;
  origin_facility_id: string;
  destination_facility_id: string;
  distance_km: number;
  travel_time_minutes: number;
  transport_cost_per_unit: number;
  fixed_dispatch_cost: number;
  is_available: boolean;
  cold_chain_compatible: boolean;
  max_daily_capacity_units: number;
}

export interface CrisisScenarioRecord {
  scenario_id: string;
  code: string;
  name: string;
  scenario_type: string;
  description: string;
  severity: "moderate" | "high" | "critical";
  start_day_offset: number;
  duration_days: number;
  affected_zones: string[];
  affected_categories: string[];
  parameters: Record<string, unknown>;
  is_simulated: boolean;
}

export interface NetworkSummaryResponse {
  initialized: boolean;
  preset: string | null;
  seed: number | null;
  start_date: string | null;
  end_date: string | null;
  num_days: number;
  facility_counts_by_type: Record<string, number>;
  medicine_counts_by_criticality: Record<string, number>;
  total_suppliers: number;
  total_routes: number;
  available_routes: number;
  cold_chain_routes: number;
  total_batches: number;
  active_batches: number;
  expired_batches: number;
  depleted_batches: number;
  current_available_units: number;
  current_reserved_units: number;
  total_demand_units: number;
  total_fulfilled_units: number;
  total_unmet_units: number;
  total_expired_units: number;
  total_transfer_units: number;
  scenario_count: number;
  is_simulated: boolean;
  simulation_notice: string;
}

export interface ModelStatusResponse {
  trained: boolean;
  bundle_version: string | null;
  mode: string | null;
  dataset_preset: string | null;
  seed: number | null;
  trained_at_utc: string | null;
  training_duration_seconds: number | null;
  evaluation_duration_seconds: number | null;
  selected_model_name: string | null;
  selection_criterion: string | null;
  feature_count: number;
  artifact_size_bytes: number | null;
  notice: string;
}

export interface PointMetricSummary {
  n_observations: number;
  mae: number;
  rmse: number;
  wape: number;
  mase: number | null;
  bias: number;
  normalized_bias: number;
}

export interface QuantileMetricSummary {
  n_observations: number;
  pinball_q10: number;
  pinball_q50: number;
  pinball_q90: number;
  mean_pinball_loss: number;
  coverage_80pct: number;
  mean_interval_width: number;
}

export interface ModelEvaluationBreakdown {
  overall: PointMetricSummary;
  vital_medicines: PointMetricSummary;
  intermittent_demand: PointMetricSummary;
  by_horizon: Record<string, PointMetricSummary>;
  by_facility_type: Record<string, PointMetricSummary>;
}

export interface EvaluationPeriodReport {
  models: Record<string, ModelEvaluationBreakdown>;
  quantile_uncertainty: {
    overall: QuantileMetricSummary;
    vital_medicines: QuantileMetricSummary;
    intermittent_demand: QuantileMetricSummary;
    by_horizon: Record<string, QuantileMetricSummary>;
  };
}

export interface ModelEvaluationResponse {
  trained: boolean;
  bundle_version: string;
  mode: string;
  dataset_preset: string;
  seed: number;
  selected_model_name: string;
  selection_criterion: string;
  training_duration_seconds: number;
  evaluation_duration_seconds: number;
  split_metadata: {
    train_rows: number;
    val_start_day: number;
    test_start_day: number;
    num_days: number;
    train_origins_count: number;
    val_origins: number[];
    test_origins: number[];
  };
  validation_report: EvaluationPeriodReport;
  test_report: EvaluationPeriodReport;
  feature_importances: Record<string, number>;
}

export interface DailyForecastPoint {
  day_offset: number;
  forecast_date: string;
  expected_daily_demand: number;
  lower_daily_demand: number;
  upper_daily_demand: number;
  projected_available_inventory_mean: number;
  projected_available_inventory_p50: number;
  projected_available_inventory_p10: number;
  projected_available_inventory_p90: number;
  projected_receipts_mean: number;
  projected_fulfilled_demand_mean: number;
  projected_expired_units_mean: number;
}

export interface MedicineForecastResponse {
  facility_id: string;
  facility_name: string;
  facility_type: string;
  medicine_id: string;
  generic_name: string;
  criticality_level: string;
  horizon_days: number;
  forecast_origin_date: string;
  model_used: string;
  n_simulations: number;
  current_available_inventory: number;
  current_reserved_inventory: number;
  expiring_within_horizon_units: number;
  effective_lead_time_days: number;
  reorder_point_units: number;
  recommended_safety_stock: number;
  total_expected_demand: number;
  total_lower_demand: number;
  total_upper_demand: number;
  probability_of_stockout: number;
  expected_unmet_demand: number;
  estimated_stockout_date: string | null;
  estimated_days_before_intervention: number | null;
  daily_trajectory: DailyForecastPoint[];
  is_simulated: boolean;
}

export interface UncertaintyPoint {
  day_offset: number;
  forecast_date: string;
  expected_daily_demand: number;
  lower_q10_demand: number;
  upper_q90_demand: number;
  interval_width: number;
  projected_inventory_p10: number;
  projected_inventory_p50: number;
  projected_inventory_p90: number;
}

export interface PredictionUncertaintyResponse {
  facility_id: string;
  medicine_id: string;
  horizon_days: number;
  forecast_origin_date: string;
  model_used: string;
  nominal_interval_coverage: number;
  total_expected_demand: number;
  total_lower_demand: number;
  total_upper_demand: number;
  probability_of_stockout: number;
  expected_unmet_demand: number;
  daily_uncertainty: UncertaintyPoint[];
}

export interface PredictionExplanationResponse {
  facility_id: string;
  medicine_id: string;
  horizon_days: number;
  forecast_origin_date: string;
  model_used: string;
  epistemic_note: string;
  evidence: {
    demand_growth: {
      trailing_7d_mean: number;
      trailing_28d_mean: number;
      absolute_change: number;
      percent_change: number;
      trailing_28d_unmet_units: number;
    };
    seasonal_pattern: {
      horizon_start_date: string;
      horizon_end_date: string;
      sundays_in_horizon: number;
      medicine_category: string;
      doy_phase_radians: number;
    };
    inventory_position: {
      current_available_inventory: number;
      current_reserved_inventory: number;
      estimated_days_of_cover: number | null;
      reorder_point_units: number;
      recommended_safety_stock: number;
    };
    batch_expiry: {
      expiring_within_horizon_units: number;
      shelf_life_days: number;
    };
    replenishment_uncertainty: {
      primary_supplier_id: string;
      primary_supplier_name: string;
      effective_lead_time_days: number;
      lead_time_std_days: number;
      delay_probability: number;
      mean_delay_days: number;
      reliability_score: number;
    };
    top_model_feature_importances: Array<{
      feature: string;
      importance_weight: number;
    }>;
  };
  predictive_associations: string[];
  causal_mechanisms: string[];
}

export interface RiskItemRecord {
  rank: number;
  facility_id: string;
  facility_name: string;
  facility_type: string;
  zone: string;
  medicine_id: string;
  generic_name: string;
  category: string;
  criticality_level: string;
  horizon_days: number;
  current_available_inventory: number;
  current_reserved_inventory: number;
  expiring_within_horizon_units: number;
  total_expected_demand: number;
  probability_of_stockout: number;
  expected_unmet_demand: number;
  estimated_stockout_date: string | null;
  estimated_days_before_intervention: number | null;
  effective_lead_time_days: number;
  expected_replenishment_delay_days: number;
  reorder_point_units: number;
  recommended_safety_stock: number;
  risk_score: number;
  risk_tier: "critical" | "high" | "moderate" | "low";
  score_components: Record<string, number>;
}

export interface RiskRankingResponse {
  horizon_days: number;
  model_used: string;
  normalized_weights: Record<string, number>;
  total: number;
  limit: number;
  offset: number;
  items: RiskItemRecord[];
}
