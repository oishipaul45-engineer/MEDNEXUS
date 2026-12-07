"""Normalized SQLite DDL schema and index definitions for MEDNEXUS Phase 2."""

SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS dataset_metadata (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        preset TEXT NOT NULL CHECK (preset IN ('demo', 'research')),
        seed INTEGER NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        num_days INTEGER NOT NULL CHECK (num_days > 0),
        num_facilities INTEGER NOT NULL CHECK (num_facilities > 0),
        num_medicines INTEGER NOT NULL CHECK (num_medicines > 0),
        num_suppliers INTEGER NOT NULL CHECK (num_suppliers > 0),
        num_routes INTEGER NOT NULL CHECK (num_routes >= 0),
        num_scenarios INTEGER NOT NULL CHECK (num_scenarios >= 0),
        total_demand_records INTEGER NOT NULL CHECK (total_demand_records >= 0),
        total_batches INTEGER NOT NULL CHECK (total_batches >= 0),
        total_movements INTEGER NOT NULL CHECK (total_movements >= 0),
        generated_at_utc TEXT NOT NULL,
        generation_seconds REAL NOT NULL CHECK (generation_seconds >= 0),
        validation_passed INTEGER NOT NULL CHECK (validation_passed IN (0, 1)),
        is_simulated INTEGER NOT NULL DEFAULT 1 CHECK (is_simulated = 1),
        simulation_notice TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS facilities (
        facility_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        facility_type TEXT NOT NULL CHECK (facility_type IN ('warehouse', 'hospital', 'chc', 'phc')),
        zone TEXT NOT NULL,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        bed_capacity INTEGER NOT NULL CHECK (bed_capacity >= 0),
        daily_patient_throughput INTEGER NOT NULL CHECK (daily_patient_throughput >= 0),
        storage_capacity_units INTEGER NOT NULL CHECK (storage_capacity_units > 0),
        cold_chain_capable INTEGER NOT NULL CHECK (cold_chain_capable IN (0, 1)),
        ultra_cold_capable INTEGER NOT NULL CHECK (ultra_cold_capable IN (0, 1)),
        is_simulated INTEGER NOT NULL DEFAULT 1 CHECK (is_simulated = 1)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS suppliers (
        supplier_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        region TEXT NOT NULL,
        cold_chain_certified INTEGER NOT NULL CHECK (cold_chain_certified IN (0, 1)),
        base_lead_time_days INTEGER NOT NULL CHECK (base_lead_time_days > 0),
        lead_time_std_days REAL NOT NULL CHECK (lead_time_std_days >= 0),
        delay_probability REAL NOT NULL CHECK (delay_probability >= 0.0 AND delay_probability <= 1.0),
        mean_delay_days REAL NOT NULL CHECK (mean_delay_days >= 0.0),
        reliability_score REAL NOT NULL CHECK (reliability_score >= 0.0 AND reliability_score <= 1.0),
        unit_cost_multiplier REAL NOT NULL CHECK (unit_cost_multiplier > 0.0),
        is_simulated INTEGER NOT NULL DEFAULT 1 CHECK (is_simulated = 1)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS medicines (
        medicine_id TEXT PRIMARY KEY,
        generic_name TEXT NOT NULL,
        category TEXT NOT NULL,
        dosage_form TEXT NOT NULL,
        strength TEXT NOT NULL,
        unit_of_inventory TEXT NOT NULL,
        criticality_level TEXT NOT NULL CHECK (criticality_level IN ('vital', 'essential', 'necessary')),
        storage_requirement TEXT NOT NULL CHECK (storage_requirement IN ('ambient', 'refrigerated_2_8c', 'controlled_ambient_15_25c')),
        shelf_life_days INTEGER NOT NULL CHECK (shelf_life_days > 0),
        simulated_unit_cost_inr REAL NOT NULL CHECK (simulated_unit_cost_inr > 0.0),
        base_lead_time_days INTEGER NOT NULL CHECK (base_lead_time_days > 0),
        primary_supplier_id TEXT NOT NULL,
        is_simulated INTEGER NOT NULL DEFAULT 1 CHECK (is_simulated = 1),
        FOREIGN KEY (primary_supplier_id) REFERENCES suppliers(supplier_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS transportation_routes (
        route_id TEXT PRIMARY KEY,
        origin_facility_id TEXT NOT NULL,
        destination_facility_id TEXT NOT NULL,
        distance_km REAL NOT NULL CHECK (distance_km > 0.0),
        travel_time_minutes INTEGER NOT NULL CHECK (travel_time_minutes > 0),
        transport_cost_per_unit REAL NOT NULL CHECK (transport_cost_per_unit >= 0.0),
        fixed_dispatch_cost REAL NOT NULL CHECK (fixed_dispatch_cost >= 0.0),
        is_available INTEGER NOT NULL CHECK (is_available IN (0, 1)),
        cold_chain_compatible INTEGER NOT NULL CHECK (cold_chain_compatible IN (0, 1)),
        max_daily_capacity_units INTEGER NOT NULL CHECK (max_daily_capacity_units > 0),
        CHECK (origin_facility_id <> destination_facility_id),
        FOREIGN KEY (origin_facility_id) REFERENCES facilities(facility_id),
        FOREIGN KEY (destination_facility_id) REFERENCES facilities(facility_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS inventory_batches (
        batch_id TEXT PRIMARY KEY,
        batch_code TEXT NOT NULL,
        facility_id TEXT NOT NULL,
        medicine_id TEXT NOT NULL,
        supplier_id TEXT NOT NULL,
        manufacturing_date TEXT NOT NULL,
        expiry_date TEXT NOT NULL,
        received_date TEXT NOT NULL,
        initial_qty INTEGER NOT NULL CHECK (initial_qty >= 0),
        available_qty INTEGER NOT NULL CHECK (available_qty >= 0),
        reserved_qty INTEGER NOT NULL CHECK (reserved_qty >= 0),
        acquisition_cost_inr REAL NOT NULL CHECK (acquisition_cost_inr > 0.0),
        storage_requirement TEXT NOT NULL,
        storage_compatible INTEGER NOT NULL CHECK (storage_compatible IN (0, 1)),
        status TEXT NOT NULL CHECK (status IN ('active', 'depleted', 'expired')),
        CHECK (manufacturing_date < expiry_date),
        CHECK (received_date >= manufacturing_date),
        FOREIGN KEY (facility_id) REFERENCES facilities(facility_id),
        FOREIGN KEY (medicine_id) REFERENCES medicines(medicine_id),
        FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stock_movements (
        movement_id INTEGER PRIMARY KEY AUTOINCREMENT,
        movement_date TEXT NOT NULL,
        facility_id TEXT NOT NULL,
        medicine_id TEXT NOT NULL,
        batch_id TEXT NOT NULL,
        movement_type TEXT NOT NULL CHECK (
            movement_type IN ('INITIAL', 'RECEIPT', 'CONSUMPTION', 'EXPIRY', 'TRANSFER_OUT', 'TRANSFER_IN')
        ),
        quantity_delta INTEGER NOT NULL,
        related_facility_id TEXT,
        reference_id TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        FOREIGN KEY (facility_id) REFERENCES facilities(facility_id),
        FOREIGN KEY (medicine_id) REFERENCES medicines(medicine_id),
        FOREIGN KEY (batch_id) REFERENCES inventory_batches(batch_id),
        FOREIGN KEY (related_facility_id) REFERENCES facilities(facility_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS daily_demand_inventory (
        record_id INTEGER PRIMARY KEY AUTOINCREMENT,
        record_date TEXT NOT NULL,
        day_index INTEGER NOT NULL CHECK (day_index >= 0),
        facility_id TEXT NOT NULL,
        medicine_id TEXT NOT NULL,
        opening_qty INTEGER NOT NULL CHECK (opening_qty >= 0),
        supplier_receipts_qty INTEGER NOT NULL CHECK (supplier_receipts_qty >= 0),
        incoming_transfers_qty INTEGER NOT NULL CHECK (incoming_transfers_qty >= 0),
        receipts_qty INTEGER NOT NULL CHECK (receipts_qty >= 0),
        demand_qty INTEGER NOT NULL CHECK (demand_qty >= 0),
        fulfilled_demand_qty INTEGER NOT NULL CHECK (fulfilled_demand_qty >= 0),
        unmet_demand_qty INTEGER NOT NULL CHECK (unmet_demand_qty >= 0),
        expired_qty INTEGER NOT NULL CHECK (expired_qty >= 0),
        outgoing_transfers_qty INTEGER NOT NULL CHECK (outgoing_transfers_qty >= 0),
        closing_qty INTEGER NOT NULL CHECK (closing_qty >= 0),
        active_batch_count INTEGER NOT NULL CHECK (active_batch_count >= 0),
        near_expiry_qty INTEGER NOT NULL CHECK (near_expiry_qty >= 0),
        scenario_tag TEXT,
        CHECK (receipts_qty = supplier_receipts_qty + incoming_transfers_qty),
        CHECK (fulfilled_demand_qty + unmet_demand_qty = demand_qty),
        CHECK (opening_qty + receipts_qty - fulfilled_demand_qty - expired_qty - outgoing_transfers_qty = closing_qty),
        FOREIGN KEY (facility_id) REFERENCES facilities(facility_id),
        FOREIGN KEY (medicine_id) REFERENCES medicines(medicine_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS crisis_scenarios (
        scenario_id TEXT PRIMARY KEY,
        code TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        scenario_type TEXT NOT NULL,
        description TEXT NOT NULL,
        severity TEXT NOT NULL CHECK (severity IN ('moderate', 'high', 'critical')),
        start_day_offset INTEGER NOT NULL CHECK (start_day_offset >= 0),
        duration_days INTEGER NOT NULL CHECK (duration_days > 0),
        affected_zones_json TEXT NOT NULL,
        affected_categories_json TEXT NOT NULL,
        parameters_json TEXT NOT NULL,
        is_simulated INTEGER NOT NULL DEFAULT 1 CHECK (is_simulated = 1)
    )
    """,
)

INDEX_STATEMENTS: tuple[str, ...] = (
    "CREATE INDEX IF NOT EXISTS idx_facilities_type_zone ON facilities(facility_type, zone)",
    "CREATE INDEX IF NOT EXISTS idx_medicines_cat_crit ON medicines(category, criticality_level)",
    "CREATE INDEX IF NOT EXISTS idx_medicines_storage ON medicines(storage_requirement)",
    "CREATE INDEX IF NOT EXISTS idx_routes_origin_dest ON transportation_routes(origin_facility_id, destination_facility_id)",
    "CREATE INDEX IF NOT EXISTS idx_routes_avail_cold ON transportation_routes(is_available, cold_chain_compatible)",
    "CREATE INDEX IF NOT EXISTS idx_batches_fac_med_status ON inventory_batches(facility_id, medicine_id, status)",
    "CREATE INDEX IF NOT EXISTS idx_batches_expiry ON inventory_batches(expiry_date, status)",
    "CREATE INDEX IF NOT EXISTS idx_movements_date_fac_med ON stock_movements(movement_date, facility_id, medicine_id)",
    "CREATE INDEX IF NOT EXISTS idx_movements_batch ON stock_movements(batch_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_daily_date_fac_med ON daily_demand_inventory(record_date, facility_id, medicine_id)",
    "CREATE INDEX IF NOT EXISTS idx_daily_fac_med_day ON daily_demand_inventory(facility_id, medicine_id, day_index)",
    "CREATE INDEX IF NOT EXISTS idx_daily_scenario ON daily_demand_inventory(scenario_tag)",
    "CREATE INDEX IF NOT EXISTS idx_daily_unmet ON daily_demand_inventory(unmet_demand_qty)",
)

ALL_TABLES_DROP_ORDER: tuple[str, ...] = (
    "stock_movements",
    "daily_demand_inventory",
    "inventory_batches",
    "transportation_routes",
    "medicines",
    "suppliers",
    "facilities",
    "crisis_scenarios",
    "dataset_metadata",
)
