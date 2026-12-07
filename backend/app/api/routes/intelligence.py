from fastapi import APIRouter, HTTPException, Query

from app.modules.supply_intelligence.engine import analyze_medicine

router = APIRouter(
    prefix="/intelligence",
    tags=["Supply Intelligence"],
)


@router.get("/medicine/{medicine_id}")
def medicine_intelligence(
    medicine_id: str,
    horizon_days: int = Query(default=14, ge=7, le=30),
):
    try:
        return analyze_medicine(medicine_id, horizon_days)
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail=str(exc)
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=409, detail=str(exc)
        ) from exc


@router.get('/parallel/{medicine_id}')
def parallel_reality(medicine_id: str, horizon_days: int = Query(14, ge=7, le=30), surge: float = Query(1.0, ge=1, le=3)):
    from app.modules.supply_intelligence.parallel import compare
    try:
        return compare(medicine_id, horizon_days, surge)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
@router.get('/joint')
def joint_plan(medicines: str = Query(...), horizon_days: int = Query(14, ge=7, le=30), budget: float = Query(10000, ge=0)):
    from app.modules.supply_intelligence.joint import allocate
    try:
        return allocate([m.strip() for m in medicines.split(',') if m.strip()], horizon_days, budget)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/adaptive/{medicine_id}")
def adaptive_crisis(
    medicine_id: str,
    horizon_days: int = Query(14, ge=7, le=30),
    surge: float = Query(2, ge=1, le=3),
    budget: float = Query(50000, ge=0, le=1000000),
    failed_facility: str | None = Query(None, max_length=40),
):
    from app.modules.supply_intelligence.crisis import optimize_crisis
    try:
        return optimize_crisis(
            medicine_id, horizon_days, surge, budget, failed_facility
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
