# MEDNEXUS Data Dictionary (Phase 2)

> **SYNTHETIC DATA NOTICE:** All tables, identifiers, facility attributes, costs, demand trajectories, batches, and scenarios described in this document are **computationally generated synthetic simulation data**. They do **not** represent real clinical, patient, or hospital records.

---

## 1. `dataset_metadata`
Single-row metadata table (`id = 1`) describing the active SQLite dataset.

| Column | Type | Units / Domain | Description |
|---|---|---|---|
| `id` | `INTEGER` | `1` (PK) | Fixed singleton row identifier |
| `preset` | `TEXT` | `demo \| research` | Dataset size preset (`demo`: 90 days; `research`: 365 days) |
| `seed` | `INTEGER` | Non-negative integer | NumPy PCG64 seed used to generate the dataset |
| `start_date` | `TEXT` | ISO-8601 (`YYYY-MM-DD`) | Simulation start date (`2025-01-01`) |
| `end_date` | `TEXT` | ISO-8601 (`YYYY-MM-DD`) | Simulation end date (`2025-03-31` or `2025-12-31`) |
| `num_days` | `INTEGER` | Days | Simulated horizon length (`90` or `365`) |
| `num_facilities` | `INTEGER` | Count | Total simulated facilities (`25`) |
| `num_medicines` | `INTEGER` | Count | Total essential medicines (`100`) |
| `num_suppliers` | `INTEGER` | Count | Total simulated suppliers (`10`) |
| `num_routes` | `INTEGER` | Count | Directed intra-Kolkata transportation routes |
| `num_scenarios` | `INTEGER` | Count | Configured reproducible crisis scenarios (`6`) |
| `total_demand_records` | `INTEGER` | Rows | Count of `daily_demand_inventory` rows (`225,000` or `912,500`) |
| `total_batches` | `INTEGER` | Rows | Total created batch records |
| `total_movements` | `INTEGER` | Rows | Total batch ledger movement rows |
| `generated_at_utc` | `TEXT` | ISO-8601 UTC | Timestamp when generation completed |
| `generation_seconds` | `REAL` | Seconds | Measured generation wall-clock duration |
| `validation_passed` | `INTEGER` | `0 \| 1` | Whether generation-time invariants passed |
| `is_simulated` | `INTEGER` | `1` | Always `1` (synthetic marker) |
| `simulation_notice` | `TEXT` | Text | Explicit synthetic-data disclaimer |

---

## 2. `facilities`
25 simulated healthcare facilities across five Kolkata zones (`North`, `Central`, `South`, `East`, `West`).

| Column | Type | Units / Domain | Description |
|---|---|---|---|
| `facility_id` | `TEXT` | PK (`FAC-WH-*`, `FAC-HSP-*`, `FAC-CHC-*`, `FAC-PHC-*`) | Unique simulated facility ID |
| `name` | `TEXT` | Text (`[SIMULATED] ...`) | Clearly labeled simulated Kolkata facility name |
| `facility_type` | `TEXT` | `warehouse \| hospital \| chc \| phc` | Operational tier (`3` warehouses, `8` hospitals, `7` CHCs, `7` PHCs) |
| `zone` | `TEXT` | Kolkata zone | Geographic zone (`North/Central/South/East/West Kolkata`) |
| `latitude` | `REAL` | Decimal degrees (WGS84) | Simulated Kolkata latitude |
| `longitude` | `REAL` | Decimal degrees (WGS84) | Simulated Kolkata longitude |
| `bed_capacity` | `INTEGER` | Beds | Inpatient beds (`0` for warehouses) |
| `daily_patient_throughput` | `INTEGER` | Patients / day | Capacity scaling driver (`0` for warehouses) |
| `storage_capacity_units` | `INTEGER` | Inventory units | Maximum nominal storage capacity |
| `cold_chain_capable` | `INTEGER` | `0 \| 1` | Supports `2°C–8°C` refrigerated medicines |
| `ultra_cold_capable` | `INTEGER` | `0 \| 1` | Supports ultra-cold biological storage |
| `is_simulated` | `INTEGER` | `1` | Always `1` |

---

## 3. `suppliers`
10 simulated pharmaceutical suppliers.

| Column | Type | Units / Domain | Description |
|---|---|---|---|
| `supplier_id` | `TEXT` | PK (`SUP-01`..`SUP-10`) | Unique simulated supplier ID |
| `name` | `TEXT` | Text (`[SIMULATED] ...`) | Simulated supplier name |
| `region` | `TEXT` | `Kolkata Metro \| West Bengal \| National Hub` | Dispatch region |
| `cold_chain_certified` | `INTEGER` | `0 \| 1` | Certified for refrigerated shipments |
| `base_lead_time_days` | `INTEGER` | Days | Baseline replenishment lead time |
| `lead_time_std_days` | `REAL` | Days | Standard deviation of normal lead-time variation |
| `delay_probability` | `REAL` | `[0, 1]` | Probability of an extra stochastic delivery delay |
| `mean_delay_days` | `REAL` | Days | Exponential mean of extra delay when delayed |
| `reliability_score` | `REAL` | `[0, 1]` | Composite supplier reliability rating |
| `unit_cost_multiplier` | `REAL` | Ratio | Multiplicative factor on base medicine cost |
| `is_simulated` | `INTEGER` | `1` | Always `1` |

---

## 4. `medicines`
100 essential medicines modeled across 12 therapeutic categories.

| Column | Type | Units / Domain | Description |
|---|---|---|---|
| `medicine_id` | `TEXT` | PK (`MED-001`..`MED-100`) | Unique medicine ID |
| `generic_name` | `TEXT` | Text | Generic active ingredient / formulation name |
| `category` | `TEXT` | Therapeutic category | E.g., `Antibiotics`, `Cardiovascular`, `Emergency & Critical Care` |
| `dosage_form` | `TEXT` | Text | `Tablet`, `Capsule`, `Injection`, `IV Solution`, `Syrup`, `Inhaler`, `Vial`, `Drops`, `Prefilled Syringe`, `Powder for Oral Solution` |
| `strength` | `TEXT` | Text | Dosage strength (e.g., `500 mg`, `1 g/100 mL`) |
| `unit_of_inventory` | `TEXT` | Unit | Inventory counting unit (`Tablet`, `Vial`, `Ampoule`, `Bottle`, `Bag`, etc.) |
| `criticality_level` | `TEXT` | `vital \| essential \| necessary` | VED clinical criticality classification |
| `storage_requirement` | `TEXT` | `ambient \| refrigerated_2_8c \| controlled_ambient_15_25c` | Required storage temperature regime |
| `shelf_life_days` | `INTEGER` | Days | Nominal manufacturer shelf life from manufacturing date |
| `simulated_unit_cost_inr` | `REAL` | INR | Simulated baseline procurement cost per inventory unit |
| `base_lead_time_days` | `INTEGER` | Days | Medicine-specific base replenishment lead time |
| `primary_supplier_id` | `TEXT` | FK → `suppliers` | Assigned primary simulated supplier |
| `is_simulated` | `INTEGER` | `1` | Always `1` |

---

## 5. `transportation_routes`
Directed intra-Kolkata transfer corridors between facilities.

| Column | Type | Units / Domain | Description |
|---|---|---|---|
| `route_id` | `TEXT` | PK (`RTE-0001`..) | Unique directed route identifier |
| `origin_facility_id` | `TEXT` | FK → `facilities` | Dispatching facility |
| `destination_facility_id` | `TEXT` | FK → `facilities` | Receiving facility (`<> origin_facility_id`) |
| `distance_km` | `REAL` | Kilometers | Haversine distance × simulated road tortuosity factor |
| `travel_time_minutes` | `INTEGER` | Minutes | Estimated urban transit + handling duration |
| `transport_cost_per_unit` | `REAL` | INR / unit | Simulated variable per-unit transfer cost |
| `fixed_dispatch_cost` | `REAL` | INR / dispatch | Simulated fixed vehicle dispatch cost |
| `is_available` | `INTEGER` | `0 \| 1` | Baseline route availability flag |
| `cold_chain_compatible` | `INTEGER` | `0 \| 1` | Supports refrigerated `2°C–8°C` transfer |
| `max_daily_capacity_units` | `INTEGER` | Units / day | Daily corridor throughput cap |

---

## 6. `inventory_batches`
Batch-level physical inventory snapshots (end-of-horizon state).

| Column | Type | Units / Domain | Description |
|---|---|---|---|
| `batch_id` | `TEXT` | PK (`BAT-0000001`..) | Unique batch identifier |
| `batch_code` | `TEXT` | Text | Human-readable lot code (`KOL-MED-XXX-...`) |
| `facility_id` | `TEXT` | FK → `facilities` | Holding facility |
| `medicine_id` | `TEXT` | FK → `medicines` | Medicine held |
| `supplier_id` | `TEXT` | FK → `suppliers` | Originating supplier |
| `manufacturing_date` | `TEXT` | ISO-8601 | Batch manufacturing date (`< expiry_date`) |
| `expiry_date` | `TEXT` | ISO-8601 | Batch expiration date |
| `received_date` | `TEXT` | ISO-8601 | Date received at facility (`>= manufacturing_date`) |
| `initial_qty` | `INTEGER` | Units | Quantity upon creation/receipt (`>= 0`) |
| `available_qty` | `INTEGER` | Units | Unreserved dispensable/transferable quantity (`>= 0`) |
| `reserved_qty` | `INTEGER` | Units | Reserved emergency/clinical buffer (`>= 0`) |
| `acquisition_cost_inr` | `REAL` | INR / unit | Unit cost including supplier/transfer cost |
| `storage_requirement` | `TEXT` | Text | Required storage regime |
| `storage_compatible` | `INTEGER` | `0 \| 1` | Whether facility satisfies storage requirements |
| `status` | `TEXT` | `active \| depleted \| expired` | Terminal batch status (`expired`/`depleted` enforce 0 remaining units) |

---

## 7. `stock_movements`
Immutable batch-level ledger recording every quantity delta.

| Column | Type | Units / Domain | Description |
|---|---|---|---|
| `movement_id` | `INTEGER` | PK AUTOINCREMENT | Sequential movement identifier |
| `movement_date` | `TEXT` | ISO-8601 | Date of movement |
| `facility_id` | `TEXT` | FK → `facilities` | Facility where stock changed |
| `medicine_id` | `TEXT` | FK → `medicines` | Medicine affected |
| `batch_id` | `TEXT` | FK → `inventory_batches` | Batch affected |
| `movement_type` | `TEXT` | `INITIAL \| RECEIPT \| CONSUMPTION \| EXPIRY \| TRANSFER_OUT \| TRANSFER_IN` | Ledger event type |
| `quantity_delta` | `INTEGER` | Signed units | Positive for inflows, negative for outflows/consumption/expiry |
| `related_facility_id` | `TEXT \| NULL` | FK → `facilities` | Counterparty facility for transfers |
| `reference_id` | `TEXT` | Text | Order, transfer, expiry, or demand batch reference |
| `notes` | `TEXT` | Text | Descriptive audit note |

---

## 8. `daily_demand_inventory`
Daily facility-medicine-day time series (`225,000` rows in `demo`; `912,500` rows in `research`).

| Column | Type | Units / Domain | Description |
|---|---|---|---|
| `record_id` | `INTEGER` | PK AUTOINCREMENT | Sequential record ID |
| `record_date` | `TEXT` | ISO-8601 | Calendar date |
| `day_index` | `INTEGER` | `0 .. num_days - 1` | Zero-based day index |
| `facility_id` | `TEXT` | FK → `facilities` | Facility |
| `medicine_id` | `TEXT` | FK → `medicines` | Medicine |
| `opening_qty` | `INTEGER` | Units | Total on-hand (`available + reserved`) at start of day |
| `supplier_receipts_qty` | `INTEGER` | Units | Deliveries received from suppliers on `day_index` |
| `incoming_transfers_qty` | `INTEGER` | Units | Intra-city transfers received on `day_index` |
| `receipts_qty` | `INTEGER` | Units | `supplier_receipts_qty + incoming_transfers_qty` |
| `demand_qty` | `INTEGER` | Units | Total simulated clinical/institutional demand |
| `fulfilled_demand_qty` | `INTEGER` | Units | Actual consumption fulfilled from `available_qty` |
| `unmet_demand_qty` | `INTEGER` | Units | Stockout shortfall (`demand_qty - fulfilled_demand_qty`) |
| `expired_qty` | `INTEGER` | Units | Units expired on `day_index` (`expiry_date <= record_date`) |
| `outgoing_transfers_qty` | `INTEGER` | Units | Units transferred out to other facilities |
| `closing_qty` | `INTEGER` | Units | End-of-day on-hand (`opening + receipts - fulfilled - expired - outgoing`) |
| `active_batch_count` | `INTEGER` | Count | Active batches at end of day |
| `near_expiry_qty` | `INTEGER` | Units | End-of-day stock expiring within `<= 30` days (strictly causal) |
| `scenario_tag` | `TEXT \| NULL` | Scenario ID | Active crisis scenario tag when applicable |

---

## 9. `crisis_scenarios`
Six reproducible benchmark crisis scenarios (`SCN-OUTBREAK`, `SCN-SURGE`, `SCN-SUPPLIER`, `SCN-TRANSPORT`, `SCN-EXPIRY`, `SCN-SHORTAGE`).

| Column | Type | Units / Domain | Description |
|---|---|---|---|
| `scenario_id` | `TEXT` | PK | Scenario identifier |
| `code` | `TEXT` | UNIQUE | Machine-readable scenario code |
| `name` | `TEXT` | Text | Scenario display title |
| `scenario_type` | `TEXT` | Text | Normalized scenario category |
| `description` | `TEXT` | Text | Scenario mechanism summary |
| `severity` | `TEXT` | `moderate \| high \| critical` | Severity classification |
| `start_day_offset` | `INTEGER` | Days | Deterministic start day index |
| `duration_days` | `INTEGER` | Days | Active disruption window length |
| `affected_zones_json` | `TEXT` | JSON array | Impacted Kolkata zones |
| `affected_categories_json` | `TEXT` | JSON array | Impacted medicine categories |
| `parameters_json` | `TEXT` | JSON object | Quantitative shock parameters |
| `is_simulated` | `INTEGER` | `1` | Always `1` |
