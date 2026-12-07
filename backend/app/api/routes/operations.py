"""Batch inventory, stock movements, historical demand, and expiry endpoints."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Query

from app.db.connection import db_session, ensure_database_initialized
from app.db.queries import fetch_paginated
from app.schemas.supply_chain import (
    DailyDemandRecord,
    ExpiryBatchInfo,
    InventoryBatchRecord,
    PaginatedResponse,
    StockMovementRecord,
)

router = APIRouter(tags=["operations"])


@router.get(
    "/inventory",
    response_model=PaginatedResponse[InventoryBatchRecord],
    summary="List batch-level inventory records",
)
def list_inventory_batches(
    facility_id: str | None = Query(default=None),
    medicine_id: str | None = Query(default=None),
    supplier_id: str | None = Query(default=None),
    status: str | None = Query(default=None, description="active, depleted, or expired"),
    storage_compatible: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> PaginatedResponse[InventoryBatchRecord]:
    ensure_database_initialized()
    conditions = [
        ("facility_id = ?", facility_id),
        ("medicine_id = ?", medicine_id),
        ("supplier_id = ?", supplier_id),
        ("status = ?", status),
        ("storage_compatible = ?", None if storage_compatible is None else int(storage_compatible)),
    ]
    with db_session(read_only=True) as conn:
        total, rows = fetch_paginated(
            conn,
            select_sql="*",
            from_sql="inventory_batches",
            conditions=conditions,
            order_by="expiry_date ASC, batch_id ASC",
            limit=limit,
            offset=offset,
        )
    items = [
        InventoryBatchRecord(
            batch_id=r["batch_id"],
            batch_code=r["batch_code"],
            facility_id=r["facility_id"],
            medicine_id=r["medicine_id"],
            supplier_id=r["supplier_id"],
            manufacturing_date=r["manufacturing_date"],
            expiry_date=r["expiry_date"],
            received_date=r["received_date"],
            initial_qty=int(r["initial_qty"]),
            available_qty=int(r["available_qty"]),
            reserved_qty=int(r["reserved_qty"]),
            acquisition_cost_inr=float(r["acquisition_cost_inr"]),
            storage_requirement=r["storage_requirement"],
            storage_compatible=bool(r["storage_compatible"]),
            status=r["status"],
        )
        for r in rows
    ]
    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get(
    "/inventory/movements",
    response_model=PaginatedResponse[StockMovementRecord],
    summary="List batch stock movement ledger",
)
def list_stock_movements(
    facility_id: str | None = Query(default=None),
    medicine_id: str | None = Query(default=None),
    batch_id: str | None = Query(default=None),
    movement_type: str | None = Query(default=None),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> PaginatedResponse[StockMovementRecord]:
    ensure_database_initialized()
    conditions = [
        ("facility_id = ?", facility_id),
        ("medicine_id = ?", medicine_id),
        ("batch_id = ?", batch_id),
        ("movement_type = ?", movement_type),
        ("movement_date >= ?", start_date),
        ("movement_date <= ?", end_date),
    ]
    with db_session(read_only=True) as conn:
        total, rows = fetch_paginated(
            conn,
            select_sql="*",
            from_sql="stock_movements",
            conditions=conditions,
            order_by="movement_id ASC",
            limit=limit,
            offset=offset,
        )
    items = [
        StockMovementRecord(
            movement_id=int(r["movement_id"]),
            movement_date=r["movement_date"],
            facility_id=r["facility_id"],
            medicine_id=r["medicine_id"],
            batch_id=r["batch_id"],
            movement_type=r["movement_type"],
            quantity_delta=int(r["quantity_delta"]),
            related_facility_id=r["related_facility_id"],
            reference_id=r["reference_id"],
            notes=r["notes"],
        )
        for r in rows
    ]
    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get(
    "/demand",
    response_model=PaginatedResponse[DailyDemandRecord],
    summary="List historical daily demand, consumption, and inventory conservation records",
)
def list_historical_demand(
    facility_id: str | None = Query(default=None),
    medicine_id: str | None = Query(default=None),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    unmet_only: bool = Query(default=False),
    scenario_tag: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> PaginatedResponse[DailyDemandRecord]:
    ensure_database_initialized()
    conditions = [
        ("facility_id = ?", facility_id),
        ("medicine_id = ?", medicine_id),
        ("record_date >= ?", start_date),
        ("record_date <= ?", end_date),
        ("unmet_demand_qty > ?" if unmet_only else "unmet_demand_qty >= ?", 0),
        ("scenario_tag = ?", scenario_tag),
    ]
    with db_session(read_only=True) as conn:
        total, rows = fetch_paginated(
            conn,
            select_sql="*",
            from_sql="daily_demand_inventory",
            conditions=conditions,
            order_by="day_index ASC, facility_id ASC, medicine_id ASC",
            limit=limit,
            offset=offset,
        )
    items = [
        DailyDemandRecord(
            record_id=int(r["record_id"]),
            record_date=r["record_date"],
            day_index=int(r["day_index"]),
            facility_id=r["facility_id"],
            medicine_id=r["medicine_id"],
            opening_qty=int(r["opening_qty"]),
            supplier_receipts_qty=int(r["supplier_receipts_qty"]),
            incoming_transfers_qty=int(r["incoming_transfers_qty"]),
            receipts_qty=int(r["receipts_qty"]),
            demand_qty=int(r["demand_qty"]),
            fulfilled_demand_qty=int(r["fulfilled_demand_qty"]),
            unmet_demand_qty=int(r["unmet_demand_qty"]),
            expired_qty=int(r["expired_qty"]),
            outgoing_transfers_qty=int(r["outgoing_transfers_qty"]),
            closing_qty=int(r["closing_qty"]),
            active_batch_count=int(r["active_batch_count"]),
            near_expiry_qty=int(r["near_expiry_qty"]),
            scenario_tag=r["scenario_tag"],
        )
        for r in rows
    ]
    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get(
    "/expiry",
    response_model=PaginatedResponse[ExpiryBatchInfo],
    summary="List near-expiry and expired batch intelligence",
)
def list_expiry_information(
    facility_id: str | None = Query(default=None),
    medicine_id: str | None = Query(default=None),
    days_horizon: int = Query(default=60, ge=1, le=1500),
    include_expired: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> PaginatedResponse[ExpiryBatchInfo]:
    ensure_database_initialized()
    with db_session(read_only=True) as conn:
        meta = conn.execute("SELECT end_date FROM dataset_metadata WHERE id = 1").fetchone()
        if meta is None:
            return PaginatedResponse(total=0, limit=limit, offset=offset, items=[])

        ref_date = date.fromisoformat(meta["end_date"])
        cutoff_date = (ref_date + timedelta(days=days_horizon)).isoformat()

        status_filter = ("b.status IN (?, ?)", ["active", "expired"]) if include_expired else ("b.status = ?", "active")
        conditions = [
            ("b.facility_id = ?", facility_id),
            ("b.medicine_id = ?", medicine_id),
            status_filter,
            ("b.expiry_date <= ?", cutoff_date),
        ]

        from app.db.queries import build_where_clause

        where_sql, params = build_where_clause(conditions)
        total = int(
            conn.execute(
                f"SELECT COUNT(*) FROM inventory_batches b{where_sql}",
                params,
            ).fetchone()[0]
        )
        rows = conn.execute(
            f"""
            SELECT
                b.batch_id, b.batch_code, b.facility_id, f.name AS facility_name,
                b.medicine_id, m.generic_name, m.category, b.expiry_date,
                CAST(julianday(b.expiry_date) - julianday(?) AS INTEGER) AS days_to_expiry,
                b.available_qty, b.reserved_qty,
                ROUND((b.available_qty + b.reserved_qty) * b.acquisition_cost_inr, 2) AS at_risk_value_inr,
                b.storage_compatible, b.status
            FROM inventory_batches b
            JOIN facilities f ON b.facility_id = f.facility_id
            JOIN medicines m ON b.medicine_id = m.medicine_id
            {where_sql}
            ORDER BY b.expiry_date ASC, b.batch_id ASC
            LIMIT ? OFFSET ?
            """,
            [ref_date.isoformat(), *params, limit, offset],
        ).fetchall()

    items = [
        ExpiryBatchInfo(
            batch_id=r["batch_id"],
            batch_code=r["batch_code"],
            facility_id=r["facility_id"],
            facility_name=r["facility_name"],
            medicine_id=r["medicine_id"],
            generic_name=r["generic_name"],
            category=r["category"],
            expiry_date=r["expiry_date"],
            days_to_expiry=int(r["days_to_expiry"]),
            available_qty=int(r["available_qty"]),
            reserved_qty=int(r["reserved_qty"]),
            at_risk_value_inr=float(r["at_risk_value_inr"]),
            storage_compatible=bool(r["storage_compatible"]),
            status=r["status"],
        )
        for r in rows
    ]
    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)
