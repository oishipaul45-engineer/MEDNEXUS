"""Dataset status and on-demand deterministic generation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.core.config import get_settings
from app.data_engine.catalogs import SIMULATION_NOTICE
from app.data_engine.simulation import generate_dataset
from app.db.connection import db_session, ensure_database_initialized
from app.schemas.supply_chain import DatasetGenerateRequest, DatasetStatusResponse

router = APIRouter(prefix="/dataset", tags=["dataset"])


def _read_dataset_status() -> DatasetStatusResponse:
    settings = get_settings()
    db_path = settings.resolved_db_path
    ensure_database_initialized(db_path)

    with db_session(db_path, read_only=True) as conn:
        row = conn.execute("SELECT * FROM dataset_metadata WHERE id = 1").fetchone()

    if row is None:
        return DatasetStatusResponse(
            initialized=False,
            db_path=str(db_path),
            simulation_notice=SIMULATION_NOTICE,
        )

    return DatasetStatusResponse(
        initialized=True,
        db_path=str(db_path),
        preset=row["preset"],
        seed=int(row["seed"]),
        start_date=row["start_date"],
        end_date=row["end_date"],
        num_days=int(row["num_days"]),
        num_facilities=int(row["num_facilities"]),
        num_medicines=int(row["num_medicines"]),
        num_suppliers=int(row["num_suppliers"]),
        num_routes=int(row["num_routes"]),
        num_scenarios=int(row["num_scenarios"]),
        total_demand_records=int(row["total_demand_records"]),
        total_batches=int(row["total_batches"]),
        total_movements=int(row["total_movements"]),
        generated_at_utc=row["generated_at_utc"],
        generation_seconds=float(row["generation_seconds"]),
        validation_passed=bool(row["validation_passed"]),
        is_simulated=bool(row["is_simulated"]),
        simulation_notice=row["simulation_notice"],
    )


@router.get("/status", response_model=DatasetStatusResponse, summary="Get synthetic dataset status")
def get_dataset_status() -> DatasetStatusResponse:
    """Return metadata and readiness status of the local SQLite synthetic dataset."""
    return _read_dataset_status()


@router.post("/generate", response_model=DatasetStatusResponse, summary="Generate synthetic dataset")
def trigger_dataset_generation(payload: DatasetGenerateRequest) -> DatasetStatusResponse:
    """Deterministically generate either the lightweight 'demo' or full 'research' dataset."""
    try:
        generate_dataset(preset=payload.preset, seed=payload.seed, reset=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    from app.modules.predictive_stockout.service import invalidate_runtime_caches

    invalidate_runtime_caches()
    return _read_dataset_status()
