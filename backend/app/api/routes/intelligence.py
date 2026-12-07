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
