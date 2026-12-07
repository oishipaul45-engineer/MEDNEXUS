"""Automated scientific validation and API verification tests for MEDNEXUS Phase 2."""

from __future__ import annotations

from pathlib import Path
import shutil
import sqlite3

import pytest

from app.api.routes.catalog import (
    get_facility,
    get_medicine,
    list_facilities,
    list_medicines,
    list_suppliers,
)
from app.api.routes.dataset import get_dataset_status, trigger_dataset_generation
from app.api.routes.health import get_health
from app.api.routes.network import (
    get_crisis_scenario,
    get_network_summary,
    list_crisis_scenarios,
    list_transportation_routes,
)
from app.api.routes.operations import (
    list_expiry_information,
    list_historical_demand,
    list_inventory_batches,
    list_stock_movements,
)
from app.core.config import get_settings
from app.data_engine.simulation import generate_dataset
from app.data_engine.validator import compute_causal_features_at_day, validate_database
from app.db.connection import db_session, ensure_database_initialized
from app.main import create_application
from app.schemas.supply_chain import DatasetGenerateRequest


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point settings.sqlite_db_path to an isolated temporary SQLite file per test."""
    db_file = tmp_path / "test_mednexus.db"
    monkeypatch.setenv("SQLITE_DB_PATH", str(db_file))
    get_settings.cache_clear()
    yield db_file
    get_settings.cache_clear()


def test_deterministic_generation_and_seed_sensitivity(tmp_path: Path) -> None:
    """Same seed must reproduce identical tables; different seed must alter stochastic demand."""
    db_a = tmp_path / "seed42_a.db"
    db_b = tmp_path / "seed42_b.db"
    db_c = tmp_path / "seed99.db"

    sum_a = generate_dataset(preset="demo", seed=42, db_path=db_a, reset=True)
    sum_b = generate_dataset(preset="demo", seed=42, db_path=db_b, reset=True)
    sum_c = generate_dataset(preset="demo", seed=99, db_path=db_c, reset=True)

    assert sum_a.total_demand_records == 25 * 100 * 90
    assert sum_a.total_batches == sum_b.total_batches
    assert sum_a.total_movements == sum_b.total_movements

    with db_session(db_a, read_only=True) as ca, db_session(db_b, read_only=True) as cb:
        rows_a = ca.execute(
            "SELECT record_date, facility_id, medicine_id, opening_qty, receipts_qty, demand_qty, "
            "fulfilled_demand_qty, unmet_demand_qty, expired_qty, outgoing_transfers_qty, closing_qty "
            "FROM daily_demand_inventory ORDER BY record_id"
        ).fetchall()
        rows_b = cb.execute(
            "SELECT record_date, facility_id, medicine_id, opening_qty, receipts_qty, demand_qty, "
            "fulfilled_demand_qty, unmet_demand_qty, expired_qty, outgoing_transfers_qty, closing_qty "
            "FROM daily_demand_inventory ORDER BY record_id"
        ).fetchall()
        assert [tuple(r) for r in rows_a] == [tuple(r) for r in rows_b]

        bat_a = ca.execute(
            "SELECT batch_id, initial_qty, available_qty, reserved_qty, expiry_date, status "
            "FROM inventory_batches ORDER BY batch_id"
        ).fetchall()
        bat_b = cb.execute(
            "SELECT batch_id, initial_qty, available_qty, reserved_qty, expiry_date, status "
            "FROM inventory_batches ORDER BY batch_id"
        ).fetchall()
        assert [tuple(r) for r in bat_a] == [tuple(r) for r in bat_b]

    with db_session(db_a, read_only=True) as ca, db_session(db_c, read_only=True) as cc:
        dem_a = [
            r[0]
            for r in ca.execute(
                "SELECT demand_qty FROM daily_demand_inventory ORDER BY record_id LIMIT 500"
            ).fetchall()
        ]
        dem_c = [
            r[0]
            for r in cc.execute(
                "SELECT demand_qty FROM daily_demand_inventory ORDER BY record_id LIMIT 500"
            ).fetchall()
        ]
        assert dem_a != dem_c
        assert sum_c.total_demand_records == sum_a.total_demand_records


def test_scientific_validation_invariants(tmp_path: Path) -> None:
    """Verify conservation, continuity, non-negativity, expiry chronology, and FK integrity."""
    db_file = tmp_path / "validate_demo.db"
    generate_dataset(preset="demo", seed=42, db_path=db_file, reset=True)

    report = validate_database(db_file)
    assert report.passed is True
    assert report.referential_integrity_violations == 0
    assert report.conservation_equation_violations == 0
    assert report.day_continuity_violations == 0
    assert report.negative_stock_violations == 0
    assert report.expiry_chronology_violations == 0
    assert report.demand_consumption_violations == 0
    assert report.causal_leakage_violations == 0
    assert report.ledger_reconciliation_violations == 0
    assert report.total_daily_records == 225_000


def test_no_future_leakage_in_causal_features(tmp_path: Path) -> None:
    """Truncating future days > t must not change features extracted at day t."""
    db_orig = tmp_path / "causal_orig.db"
    db_trunc = tmp_path / "causal_trunc.db"
    generate_dataset(preset="demo", seed=42, db_path=db_orig, reset=True)
    shutil.copyfile(db_orig, db_trunc)

    target_day = 45
    with sqlite3.connect(str(db_trunc)) as conn:
        conn.execute("DELETE FROM daily_demand_inventory WHERE day_index > ?", (target_day,))
        conn.commit()

    with db_session(db_orig, read_only=True) as c_orig, db_session(db_trunc, read_only=True) as c_trunc:
        for fac_id, med_id in (("FAC-HSP-01", "MED-001"), ("FAC-CHC-02", "MED-025"), ("FAC-WH-01", "MED-075")):
            f_orig = compute_causal_features_at_day(c_orig, fac_id, med_id, target_day)
            f_trunc = compute_causal_features_at_day(c_trunc, fac_id, med_id, target_day)
            assert f_orig == f_trunc


def test_startup_and_all_phase1_phase2_endpoints(isolated_db: Path) -> None:
    """Verify FastAPI route wiring, non-generating startup, and all typed endpoint handlers."""
    app = create_application()
    registered_paths = set(app.openapi()["paths"].keys())
    expected_paths = {
        "/health",
        "/api/v1/health",
        "/api/v1/dataset/status",
        "/api/v1/dataset/generate",
        "/api/v1/facilities",
        "/api/v1/facilities/{facility_id}",
        "/api/v1/medicines",
        "/api/v1/medicines/{medicine_id}",
        "/api/v1/suppliers",
        "/api/v1/inventory",
        "/api/v1/inventory/movements",
        "/api/v1/demand",
        "/api/v1/expiry",
        "/api/v1/transportation",
        "/api/v1/scenarios",
        "/api/v1/scenarios/{scenario_id}",
        "/api/v1/network/summary",
    }
    assert expected_paths.issubset(registered_paths)

    # Phase 1 health preserved
    h = get_health()
    assert h.status == "ok"
    assert h.phase >= 2

    # Startup schema init must leave dataset ungenerated
    ensure_database_initialized(isolated_db)
    st0 = get_dataset_status()
    assert st0.initialized is False

    # Generate demo dataset via endpoint handler
    gen = trigger_dataset_generation(DatasetGenerateRequest(preset="demo", seed=42))
    assert gen.initialized is True
    assert gen.preset == "demo"
    assert gen.num_facilities == 25
    assert gen.num_medicines == 100
    assert gen.num_scenarios == 6
    assert gen.total_demand_records == 225_000
    assert gen.validation_passed is True

    # Facilities (25 total, filterable & paginated)
    fac_all = list_facilities(facility_type=None, zone=None, cold_chain_capable=None, search=None, limit=50, offset=0)
    assert fac_all.total == 25
    assert all(item.is_simulated is True for item in fac_all.items)
    assert list_facilities(facility_type="hospital", zone=None, cold_chain_capable=None, search=None, limit=50, offset=0).total == 8
    fac_p1 = list_facilities(facility_type=None, zone=None, cold_chain_capable=None, search=None, limit=10, offset=0)
    fac_p2 = list_facilities(facility_type=None, zone=None, cold_chain_capable=None, search=None, limit=10, offset=10)
    assert {x.facility_id for x in fac_p1.items}.isdisjoint({x.facility_id for x in fac_p2.items})
    assert get_facility("FAC-WH-01").facility_type == "warehouse"
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc_fac:
        get_facility("FAC-DOES-NOT-EXIST")
    assert exc_fac.value.status_code == 404

    # Medicines (100 total, filterable)
    med_all = list_medicines(
        category=None, criticality_level=None, storage_requirement=None, primary_supplier_id=None, search=None, limit=100, offset=0
    )
    assert med_all.total == 100
    assert get_medicine("MED-001").medicine_id == "MED-001"
    with pytest.raises(HTTPException) as exc_med:
        get_medicine("MED-999")
    assert exc_med.value.status_code == 404

    # Suppliers (10 total)
    sup_all = list_suppliers(region=None, cold_chain_certified=None, search=None, limit=25, offset=0)
    assert sup_all.total == 10

    # Inventory batches & stock movements
    inv = list_inventory_batches(
        facility_id="FAC-HSP-01", medicine_id=None, supplier_id=None, status=None, storage_compatible=None, limit=20, offset=0
    )
    assert inv.total > 0
    mov = list_stock_movements(
        facility_id="FAC-HSP-01", medicine_id=None, batch_id=None, movement_type=None, start_date=None, end_date=None, limit=20, offset=0
    )
    assert mov.total > 0

    # Historical demand, filtering, & exact conservation check
    dem = list_historical_demand(
        facility_id="FAC-HSP-01", medicine_id="MED-001", start_date=None, end_date=None, unmet_only=False, scenario_tag=None, limit=90, offset=0
    )
    assert dem.total == 90
    for row in dem.items:
        assert (
            row.opening_qty
            + row.receipts_qty
            - row.fulfilled_demand_qty
            - row.expired_qty
            - row.outgoing_transfers_qty
            == row.closing_qty
        )
    dem_unmet = list_historical_demand(
        facility_id=None, medicine_id=None, start_date=None, end_date=None, unmet_only=True, scenario_tag=None, limit=20, offset=0
    )
    assert dem_unmet.total > 0
    assert all(r.unmet_demand_qty > 0 for r in dem_unmet.items)
    dem_outbreak = list_historical_demand(
        facility_id=None, medicine_id=None, start_date=None, end_date=None, unmet_only=False, scenario_tag="SCN-OUTBREAK", limit=20, offset=0
    )
    assert dem_outbreak.total > 0
    assert all(r.scenario_tag == "SCN-OUTBREAK" for r in dem_outbreak.items)

    # Expiry info
    exp = list_expiry_information(facility_id=None, medicine_id=None, days_horizon=180, include_expired=True, limit=25, offset=0)
    assert exp.total > 0

    # Transportation network
    trn = list_transportation_routes(
        origin_facility_id=None, destination_facility_id=None, cold_chain_compatible=None, is_available=None, limit=50, offset=0
    )
    assert trn.total > 100

    # Crisis scenarios (6 scenarios)
    scn = list_crisis_scenarios(severity=None, scenario_type=None, limit=20, offset=0)
    assert scn.total == 6
    assert get_crisis_scenario("SCN-OUTBREAK").scenario_id == "SCN-OUTBREAK"

    # Network summary
    ns = get_network_summary()
    assert ns.initialized is True
    assert ns.is_simulated is True
    assert ns.total_demand_units == ns.total_fulfilled_units + ns.total_unmet_units
    assert ns.total_expired_units > 0
    assert ns.total_transfer_units > 0
