"""Facility, medicine, and supplier catalogue endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.db.connection import db_session, ensure_database_initialized
from app.db.queries import fetch_paginated
from app.schemas.supply_chain import (
    FacilityRecord,
    MedicineRecord,
    PaginatedResponse,
    SupplierRecord,
)

router = APIRouter(tags=["catalogs"])


@router.get(
    "/facilities",
    response_model=PaginatedResponse[FacilityRecord],
    summary="List simulated Kolkata healthcare facilities",
)
def list_facilities(
    facility_type: str | None = Query(default=None, description="Filter by warehouse, hospital, chc, or phc"),
    zone: str | None = Query(default=None, description="Filter by Kolkata zone"),
    cold_chain_capable: bool | None = Query(default=None, description="Filter by cold-chain capability"),
    search: str | None = Query(default=None, description="Case-insensitive name/ID substring search"),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> PaginatedResponse[FacilityRecord]:
    ensure_database_initialized()
    like = f"%{search.strip()}%" if search and search.strip() else None
    conditions = [
        ("facility_type = ?", facility_type),
        ("zone = ?", zone),
        ("cold_chain_capable = ?", None if cold_chain_capable is None else int(cold_chain_capable)),
        ("(name LIKE ? OR facility_id LIKE ?)", [like, like] if like is not None else None),
    ]
    with db_session(read_only=True) as conn:
        total, rows = fetch_paginated(
            conn,
            select_sql="*",
            from_sql="facilities",
            conditions=conditions,
            order_by="facility_id ASC",
            limit=limit,
            offset=offset,
        )
    items = [
        FacilityRecord(
            facility_id=r["facility_id"],
            name=r["name"],
            facility_type=r["facility_type"],
            zone=r["zone"],
            latitude=float(r["latitude"]),
            longitude=float(r["longitude"]),
            bed_capacity=int(r["bed_capacity"]),
            daily_patient_throughput=int(r["daily_patient_throughput"]),
            storage_capacity_units=int(r["storage_capacity_units"]),
            cold_chain_capable=bool(r["cold_chain_capable"]),
            ultra_cold_capable=bool(r["ultra_cold_capable"]),
            is_simulated=bool(r["is_simulated"]),
        )
        for r in rows
    ]
    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get(
    "/facilities/{facility_id}",
    response_model=FacilityRecord,
    summary="Get a single simulated facility by ID",
)
def get_facility(facility_id: str) -> FacilityRecord:
    ensure_database_initialized()
    with db_session(read_only=True) as conn:
        r = conn.execute(
            "SELECT * FROM facilities WHERE facility_id = ?", (facility_id,)
        ).fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail=f"Facility '{facility_id}' not found.")
    return FacilityRecord(
        facility_id=r["facility_id"],
        name=r["name"],
        facility_type=r["facility_type"],
        zone=r["zone"],
        latitude=float(r["latitude"]),
        longitude=float(r["longitude"]),
        bed_capacity=int(r["bed_capacity"]),
        daily_patient_throughput=int(r["daily_patient_throughput"]),
        storage_capacity_units=int(r["storage_capacity_units"]),
        cold_chain_capable=bool(r["cold_chain_capable"]),
        ultra_cold_capable=bool(r["ultra_cold_capable"]),
        is_simulated=bool(r["is_simulated"]),
    )


@router.get(
    "/medicines",
    response_model=PaginatedResponse[MedicineRecord],
    summary="List essential medicine catalogue",
)
def list_medicines(
    category: str | None = Query(default=None),
    criticality_level: str | None = Query(default=None, description="vital, essential, or necessary"),
    storage_requirement: str | None = Query(default=None),
    primary_supplier_id: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> PaginatedResponse[MedicineRecord]:
    ensure_database_initialized()
    like = f"%{search.strip()}%" if search and search.strip() else None
    conditions = [
        ("category = ?", category),
        ("criticality_level = ?", criticality_level),
        ("storage_requirement = ?", storage_requirement),
        ("primary_supplier_id = ?", primary_supplier_id),
        ("(generic_name LIKE ? OR medicine_id LIKE ?)", [like, like] if like is not None else None),
    ]
    with db_session(read_only=True) as conn:
        total, rows = fetch_paginated(
            conn,
            select_sql="*",
            from_sql="medicines",
            conditions=conditions,
            order_by="medicine_id ASC",
            limit=limit,
            offset=offset,
        )
    items = [
        MedicineRecord(
            medicine_id=r["medicine_id"],
            generic_name=r["generic_name"],
            category=r["category"],
            dosage_form=r["dosage_form"],
            strength=r["strength"],
            unit_of_inventory=r["unit_of_inventory"],
            criticality_level=r["criticality_level"],
            storage_requirement=r["storage_requirement"],
            shelf_life_days=int(r["shelf_life_days"]),
            simulated_unit_cost_inr=float(r["simulated_unit_cost_inr"]),
            base_lead_time_days=int(r["base_lead_time_days"]),
            primary_supplier_id=r["primary_supplier_id"],
            is_simulated=bool(r["is_simulated"]),
        )
        for r in rows
    ]
    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get(
    "/medicines/{medicine_id}",
    response_model=MedicineRecord,
    summary="Get a single medicine by ID",
)
def get_medicine(medicine_id: str) -> MedicineRecord:
    ensure_database_initialized()
    with db_session(read_only=True) as conn:
        r = conn.execute(
            "SELECT * FROM medicines WHERE medicine_id = ?", (medicine_id,)
        ).fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail=f"Medicine '{medicine_id}' not found.")
    return MedicineRecord(
        medicine_id=r["medicine_id"],
        generic_name=r["generic_name"],
        category=r["category"],
        dosage_form=r["dosage_form"],
        strength=r["strength"],
        unit_of_inventory=r["unit_of_inventory"],
        criticality_level=r["criticality_level"],
        storage_requirement=r["storage_requirement"],
        shelf_life_days=int(r["shelf_life_days"]),
        simulated_unit_cost_inr=float(r["simulated_unit_cost_inr"]),
        base_lead_time_days=int(r["base_lead_time_days"]),
        primary_supplier_id=r["primary_supplier_id"],
        is_simulated=bool(r["is_simulated"]),
    )


@router.get(
    "/suppliers",
    response_model=PaginatedResponse[SupplierRecord],
    summary="List simulated pharmaceutical suppliers",
)
def list_suppliers(
    region: str | None = Query(default=None),
    cold_chain_certified: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> PaginatedResponse[SupplierRecord]:
    ensure_database_initialized()
    like = f"%{search.strip()}%" if search and search.strip() else None
    conditions = [
        ("region = ?", region),
        ("cold_chain_certified = ?", None if cold_chain_certified is None else int(cold_chain_certified)),
        ("(name LIKE ? OR supplier_id LIKE ?)", [like, like] if like is not None else None),
    ]
    with db_session(read_only=True) as conn:
        total, rows = fetch_paginated(
            conn,
            select_sql="*",
            from_sql="suppliers",
            conditions=conditions,
            order_by="supplier_id ASC",
            limit=limit,
            offset=offset,
        )
    items = [
        SupplierRecord(
            supplier_id=r["supplier_id"],
            name=r["name"],
            region=r["region"],
            cold_chain_certified=bool(r["cold_chain_certified"]),
            base_lead_time_days=int(r["base_lead_time_days"]),
            lead_time_std_days=float(r["lead_time_std_days"]),
            delay_probability=float(r["delay_probability"]),
            mean_delay_days=float(r["mean_delay_days"]),
            reliability_score=float(r["reliability_score"]),
            unit_cost_multiplier=float(r["unit_cost_multiplier"]),
            is_simulated=bool(r["is_simulated"]),
        )
        for r in rows
    ]
    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)
