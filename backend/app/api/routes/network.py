"""Transportation network, crisis scenarios, and real-time SQLite network summary endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Query

from app.data_engine.catalogs import SIMULATION_NOTICE
from app.db.connection import db_session, ensure_database_initialized
from app.db.queries import fetch_paginated
from app.schemas.supply_chain import (
    CrisisScenarioRecord,
    NetworkSummaryResponse,
    PaginatedResponse,
    TransportationRouteRecord,
)

router = APIRouter(tags=["network"])


@router.get(
    "/transportation",
    response_model=PaginatedResponse[TransportationRouteRecord],
    summary="List simulated intra-Kolkata transportation routes",
)
def list_transportation_routes(
    origin_facility_id: str | None = Query(default=None),
    destination_facility_id: str | None = Query(default=None),
    cold_chain_compatible: bool | None = Query(default=None),
    is_available: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> PaginatedResponse[TransportationRouteRecord]:
    ensure_database_initialized()
    conditions = [
        ("origin_facility_id = ?", origin_facility_id),
        ("destination_facility_id = ?", destination_facility_id),
        ("cold_chain_compatible = ?", None if cold_chain_compatible is None else int(cold_chain_compatible)),
        ("is_available = ?", None if is_available is None else int(is_available)),
    ]
    with db_session(read_only=True) as conn:
        total, rows = fetch_paginated(
            conn,
            select_sql="*",
            from_sql="transportation_routes",
            conditions=conditions,
            order_by="route_id ASC",
            limit=limit,
            offset=offset,
        )
    items = [
        TransportationRouteRecord(
            route_id=r["route_id"],
            origin_facility_id=r["origin_facility_id"],
            destination_facility_id=r["destination_facility_id"],
            distance_km=float(r["distance_km"]),
            travel_time_minutes=int(r["travel_time_minutes"]),
            transport_cost_per_unit=float(r["transport_cost_per_unit"]),
            fixed_dispatch_cost=float(r["fixed_dispatch_cost"]),
            is_available=bool(r["is_available"]),
            cold_chain_compatible=bool(r["cold_chain_compatible"]),
            max_daily_capacity_units=int(r["max_daily_capacity_units"]),
        )
        for r in rows
    ]
    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get(
    "/scenarios",
    response_model=PaginatedResponse[CrisisScenarioRecord],
    summary="List the 6 reproducible crisis scenarios",
)
def list_crisis_scenarios(
    severity: str | None = Query(default=None),
    scenario_type: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> PaginatedResponse[CrisisScenarioRecord]:
    ensure_database_initialized()
    conditions = [
        ("severity = ?", severity),
        ("scenario_type = ?", scenario_type),
    ]
    with db_session(read_only=True) as conn:
        total, rows = fetch_paginated(
            conn,
            select_sql="*",
            from_sql="crisis_scenarios",
            conditions=conditions,
            order_by="start_day_offset ASC, scenario_id ASC",
            limit=limit,
            offset=offset,
        )
    items = [
        CrisisScenarioRecord(
            scenario_id=r["scenario_id"],
            code=r["code"],
            name=r["name"],
            scenario_type=r["scenario_type"],
            description=r["description"],
            severity=r["severity"],
            start_day_offset=int(r["start_day_offset"]),
            duration_days=int(r["duration_days"]),
            affected_zones=json.loads(r["affected_zones_json"]),
            affected_categories=json.loads(r["affected_categories_json"]),
            parameters=json.loads(r["parameters_json"]),
            is_simulated=bool(r["is_simulated"]),
        )
        for r in rows
    ]
    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get(
    "/scenarios/{scenario_id}",
    response_model=CrisisScenarioRecord,
    summary="Get a single crisis scenario by ID",
)
def get_crisis_scenario(scenario_id: str) -> CrisisScenarioRecord:
    ensure_database_initialized()
    with db_session(read_only=True) as conn:
        r = conn.execute(
            "SELECT * FROM crisis_scenarios WHERE scenario_id = ?", (scenario_id,)
        ).fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found.")
    return CrisisScenarioRecord(
        scenario_id=r["scenario_id"],
        code=r["code"],
        name=r["name"],
        scenario_type=r["scenario_type"],
        description=r["description"],
        severity=r["severity"],
        start_day_offset=int(r["start_day_offset"]),
        duration_days=int(r["duration_days"]),
        affected_zones=json.loads(r["affected_zones_json"]),
        affected_categories=json.loads(r["affected_categories_json"]),
        parameters=json.loads(r["parameters_json"]),
        is_simulated=bool(r["is_simulated"]),
    )


@router.get(
    "/network/summary",
    response_model=NetworkSummaryResponse,
    summary="Get aggregated network supply-chain summary from SQLite",
)
def get_network_summary() -> NetworkSummaryResponse:
    ensure_database_initialized()
    with db_session(read_only=True) as conn:
        meta = conn.execute("SELECT * FROM dataset_metadata WHERE id = 1").fetchone()
        if meta is None:
            return NetworkSummaryResponse(
                initialized=False,
                preset=None,
                seed=None,
                start_date=None,
                end_date=None,
                num_days=0,
                facility_counts_by_type={},
                medicine_counts_by_criticality={},
                total_suppliers=0,
                total_routes=0,
                available_routes=0,
                cold_chain_routes=0,
                total_batches=0,
                active_batches=0,
                expired_batches=0,
                depleted_batches=0,
                current_available_units=0,
                current_reserved_units=0,
                total_demand_units=0,
                total_fulfilled_units=0,
                total_unmet_units=0,
                total_expired_units=0,
                total_transfer_units=0,
                scenario_count=0,
                is_simulated=True,
                simulation_notice=SIMULATION_NOTICE,
            )

        fac_counts = {
            r["facility_type"]: int(r["cnt"])
            for r in conn.execute(
                "SELECT facility_type, COUNT(*) AS cnt FROM facilities GROUP BY facility_type"
            ).fetchall()
        }
        med_counts = {
            r["criticality_level"]: int(r["cnt"])
            for r in conn.execute(
                "SELECT criticality_level, COUNT(*) AS cnt FROM medicines GROUP BY criticality_level"
            ).fetchall()
        }
        sup_count = int(conn.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0])
        route_agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total_routes,
                COALESCE(SUM(is_available), 0) AS available_routes,
                COALESCE(SUM(cold_chain_compatible), 0) AS cold_chain_routes
            FROM transportation_routes
            """
        ).fetchone()
        batch_agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total_batches,
                COALESCE(SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END), 0) AS active_batches,
                COALESCE(SUM(CASE WHEN status = 'expired' THEN 1 ELSE 0 END), 0) AS expired_batches,
                COALESCE(SUM(CASE WHEN status = 'depleted' THEN 1 ELSE 0 END), 0) AS depleted_batches,
                COALESCE(SUM(available_qty), 0) AS current_available_units,
                COALESCE(SUM(reserved_qty), 0) AS current_reserved_units
            FROM inventory_batches
            """
        ).fetchone()
        daily_agg = conn.execute(
            """
            SELECT
                COALESCE(SUM(demand_qty), 0) AS total_demand_units,
                COALESCE(SUM(fulfilled_demand_qty), 0) AS total_fulfilled_units,
                COALESCE(SUM(unmet_demand_qty), 0) AS total_unmet_units,
                COALESCE(SUM(expired_qty), 0) AS total_expired_units,
                COALESCE(SUM(outgoing_transfers_qty), 0) AS total_transfer_units
            FROM daily_demand_inventory
            """
        ).fetchone()
        scn_count = int(conn.execute("SELECT COUNT(*) FROM crisis_scenarios").fetchone()[0])

    return NetworkSummaryResponse(
        initialized=True,
        preset=meta["preset"],
        seed=int(meta["seed"]),
        start_date=meta["start_date"],
        end_date=meta["end_date"],
        num_days=int(meta["num_days"]),
        facility_counts_by_type=fac_counts,
        medicine_counts_by_criticality=med_counts,
        total_suppliers=sup_count,
        total_routes=int(route_agg["total_routes"]),
        available_routes=int(route_agg["available_routes"]),
        cold_chain_routes=int(route_agg["cold_chain_routes"]),
        total_batches=int(batch_agg["total_batches"]),
        active_batches=int(batch_agg["active_batches"]),
        expired_batches=int(batch_agg["expired_batches"]),
        depleted_batches=int(batch_agg["depleted_batches"]),
        current_available_units=int(batch_agg["current_available_units"]),
        current_reserved_units=int(batch_agg["current_reserved_units"]),
        total_demand_units=int(daily_agg["total_demand_units"]),
        total_fulfilled_units=int(daily_agg["total_fulfilled_units"]),
        total_unmet_units=int(daily_agg["total_unmet_units"]),
        total_expired_units=int(daily_agg["total_expired_units"]),
        total_transfer_units=int(daily_agg["total_transfer_units"]),
        scenario_count=scn_count,
        is_simulated=bool(meta["is_simulated"]),
        simulation_notice=meta["simulation_notice"],
    )
