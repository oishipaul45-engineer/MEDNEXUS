"""Probabilistic stockout intelligence using reproducible Monte Carlo FEFO simulation."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from app.db.connection import db_session
from app.modules.predictive_stockout.features import HistoricalSeriesPanel
from app.modules.predictive_stockout.models import (
    TrainedModelBundle,
    predict_pair_horizon,
)

CRITICALITY_Z_SCORE: dict[str, float] = {
    "vital": 2.326,      # ~99% service level
    "essential": 1.645,  # ~95% service level
    "necessary": 1.282,  # ~90% service level
}


@dataclass(frozen=True)
class StockoutSimulationResult:
    facility_id: str
    facility_name: str
    facility_type: str
    medicine_id: str
    generic_name: str
    criticality_level: str
    horizon_days: int
    forecast_origin_date: str
    model_used: str
    n_simulations: int
    current_available_inventory: int
    current_reserved_inventory: int
    expiring_within_horizon_units: int
    effective_lead_time_days: float
    reorder_point_units: int
    recommended_safety_stock: int
    total_expected_demand: float
    total_lower_demand: float
    total_upper_demand: float
    probability_of_stockout: float
    expected_unmet_demand: float
    estimated_stockout_date: str | None
    estimated_days_before_intervention: int | None
    daily_trajectory: list[dict[str, Any]]


def _pair_seed(base_seed: int, facility_id: str, medicine_id: str, horizon_days: int) -> int:
    digest = hashlib.sha256(f"{base_seed}:{facility_id}:{medicine_id}:{horizon_days}".encode()).digest()
    return int.from_bytes(digest[:8], "little")


def _load_active_batches_for_pair(
    db_path: Path | None,
    facility_id: str,
    medicine_id: str,
    origin_date: date,
) -> tuple[list[tuple[int, int]], int, int]:
    """Return ([(avail_qty, expiry_offset_days), ...] FEFO-sorted, total_avail, total_reserved)."""
    with db_session(db_path, read_only=True) as conn:
        rows = conn.execute(
            """
            SELECT available_qty, reserved_qty, expiry_date
            FROM inventory_batches
            WHERE facility_id = ? AND medicine_id = ? AND status = 'active'
            ORDER BY expiry_date ASC
            """,
            (facility_id, medicine_id),
        ).fetchall()

    batches: list[tuple[int, int]] = []
    total_avail = 0
    total_res = 0
    for r in rows:
        av = int(r["available_qty"])
        rs = int(r["reserved_qty"])
        exp_offset = (date.fromisoformat(r["expiry_date"]) - origin_date).days
        total_avail += av
        total_res += rs
        if av > 0 and exp_offset > 0:
            batches.append((av, exp_offset))

    return batches, total_avail, total_res


def _sample_split_normal_demand(
    rng: np.random.Generator,
    expected: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
    n_simulations: int,
) -> np.ndarray:
    """Draw non-negative integer demand paths (n_simulations, H) calibrated to (q10, point, q90)."""
    h_len = expected.size
    if float(np.sum(expected)) <= 0.0 and float(np.sum(upper)) <= 0.0:
        return np.zeros((n_simulations, h_len), dtype=np.int64)

    # Calibrate asymmetric standard deviations from q10/q90 (~1.28155 sigma)
    z80 = 1.28155
    sigma_lo = np.maximum(0.0, (expected - lower) / z80)
    sigma_hi = np.maximum(0.0, (upper - expected) / z80)

    z = rng.standard_normal((n_simulations, h_len))
    raw = np.where(z < 0.0, expected[None, :] + z * sigma_lo[None, :], expected[None, :] + z * sigma_hi[None, :])
    raw = np.maximum(0.0, raw)
    # Zero out paths where expected and upper are identically 0
    zero_cols = (expected <= 0.0) & (upper <= 0.0)
    raw[:, zero_cols] = 0.0
    return np.rint(raw).astype(np.int64)


def run_monte_carlo_stockout(
    *,
    rng: np.random.Generator,
    batches_init: list[tuple[int, int]],
    expected: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
    horizon_days: int,
    origin_date: date,
    eff_lead_time: float,
    lt_std: float,
    delay_prob: float,
    mean_delay: float,
    reliability: float,
    shelf_life_days: int,
    criticality_level: str,
    n_simulations: int = 400,
) -> tuple[float, float, str | None, int | None, int, int, list[dict[str, Any]]]:
    """Run N reproducible FEFO Monte Carlo inventory paths over days 1..horizon_days."""
    demand_paths = _sample_split_normal_demand(rng, expected, lower, upper, n_simulations)

    mean_daily = float(np.mean(expected))
    sigma_daily = float(np.mean(np.maximum(0.0, (upper - lower) / (2.0 * 1.28155))))
    lt_var = float(lt_std ** 2 + delay_prob * (mean_delay ** 2))
    z_crit = CRITICALITY_Z_SCORE.get(criticality_level, 1.645)
    safety_stock = max(0, int(round(z_crit * math.sqrt(max(0.0, eff_lead_time * (sigma_daily ** 2) + (mean_daily ** 2) * lt_var)))))
    reorder_point = max(0, int(round(mean_daily * eff_lead_time)) + safety_stock)
    target_order_up_to = max(reorder_point + max(1, int(round(mean_daily * 10.0))), safety_stock)

    avail_traj = np.zeros((n_simulations, horizon_days), dtype=np.int64)
    receipts_traj = np.zeros((n_simulations, horizon_days), dtype=np.int64)
    fulfilled_traj = np.zeros((n_simulations, horizon_days), dtype=np.int64)
    expired_traj = np.zeros((n_simulations, horizon_days), dtype=np.int64)
    unmet_total = np.zeros(n_simulations, dtype=np.int64)
    first_stockout_day = np.full(n_simulations, -1, dtype=np.int64)
    first_intervention_day = np.full(n_simulations, -1, dtype=np.int64)

    for s in range(n_simulations):
        # Mutable batch list: [[qty, exp_offset], ...]
        b_list = [[q, exp] for q, exp in batches_init]
        pending_arrivals: dict[int, int] = {}
        on_order = 0

        for d in range(1, horizon_days + 1):
            # 1. Expire batches reaching expiry on day d
            exp_today = 0
            if b_list:
                kept: list[list[int]] = []
                for b in b_list:
                    if b[1] <= d:
                        exp_today += b[0]
                    else:
                        kept.append(b)
                b_list = kept
            expired_traj[s, d - 1] = exp_today

            # 2. Receive supplier replenishment scheduled for day d (no double counting)
            arr_qty = pending_arrivals.pop(d, 0)
            if arr_qty > 0:
                on_order = max(0, on_order - arr_qty)
                b_list.append([arr_qty, d + max(30, shelf_life_days - 15)])
            receipts_traj[s, d - 1] = arr_qty

            # 3. Fulfill daily demand strictly in FEFO order from available (non-reserved) stock
            dem_d = int(demand_paths[s, d - 1])
            fulfilled_d = 0
            if dem_d > 0 and b_list:
                rem = dem_d
                kept_after: list[list[int]] = []
                for b in b_list:
                    if rem > 0 and b[0] > 0:
                        take = min(b[0], rem)
                        b[0] -= take
                        rem -= take
                        fulfilled_d += take
                    if b[0] > 0:
                        kept_after.append(b)
                b_list = kept_after
                if rem > 0:
                    unmet_total[s] += rem
                    if first_stockout_day[s] == -1:
                        first_stockout_day[s] = d
            elif dem_d > 0:
                unmet_total[s] += dem_d
                if first_stockout_day[s] == -1:
                    first_stockout_day[s] = d
            fulfilled_traj[s, d - 1] = fulfilled_d

            closing_avail = sum(b[0] for b in b_list)
            avail_traj[s, d - 1] = closing_avail

            # 4. Track intervention point & place at most one replenishment trigger when below ROP
            if closing_avail <= reorder_point and mean_daily > 0.0:
                if first_intervention_day[s] == -1:
                    first_intervention_day[s] = max(0, d - int(round(eff_lead_time)))
                if closing_avail + on_order <= reorder_point and d < horizon_days:
                    order_qty = max(1, target_order_up_to - (closing_avail + on_order))
                    lt = max(1, int(round(rng.normal(eff_lead_time, lt_std))))
                    if rng.random() < delay_prob:
                        lt += max(1, int(round(rng.exponential(max(0.5, mean_delay)))))
                    if rng.random() > reliability:
                        order_qty = max(1, int(round(order_qty * rng.uniform(0.65, 0.90))))
                    arr_day = d + lt
                    if arr_day <= horizon_days:
                        pending_arrivals[arr_day] = pending_arrivals.get(arr_day, 0) + order_qty
                    on_order += order_qty

    prob_stockout = float(np.mean(first_stockout_day != -1))
    exp_unmet = float(np.mean(unmet_total))

    stockout_days = first_stockout_day[first_stockout_day != -1]
    est_stockout_date: str | None = None
    if stockout_days.size > 0:
        med_day = int(round(float(np.median(stockout_days))))
        est_stockout_date = (origin_date + timedelta(days=med_day)).isoformat()

    int_days = first_intervention_day[first_intervention_day != -1]
    est_days_before_int: int | None = None
    if mean_daily > 0.0:
        if int_days.size > 0:
            est_days_before_int = max(0, int(round(float(np.median(int_days)))))
        elif stockout_days.size > 0:
            est_days_before_int = max(0, int(round(float(np.median(stockout_days)) - eff_lead_time)))
        else:
            est_days_before_int = horizon_days

    p10_inv = np.percentile(avail_traj, 10, axis=0)
    p50_inv = np.percentile(avail_traj, 50, axis=0)
    p90_inv = np.percentile(avail_traj, 90, axis=0)
    mean_inv = np.mean(avail_traj, axis=0)
    mean_rec = np.mean(receipts_traj, axis=0)
    mean_ful = np.mean(fulfilled_traj, axis=0)
    mean_exp = np.mean(expired_traj, axis=0)

    daily_trajectory = [
        {
            "day_offset": d + 1,
            "forecast_date": (origin_date + timedelta(days=d + 1)).isoformat(),
            "expected_daily_demand": round(float(expected[d]), 3),
            "lower_daily_demand": round(float(lower[d]), 3),
            "upper_daily_demand": round(float(upper[d]), 3),
            "projected_available_inventory_mean": round(float(mean_inv[d]), 4),
            "projected_available_inventory_p50": round(float(p50_inv[d]), 2),
            "projected_available_inventory_p10": round(float(p10_inv[d]), 2),
            "projected_available_inventory_p90": round(float(p90_inv[d]), 2),
            "projected_receipts_mean": round(float(mean_rec[d]), 4),
            "projected_fulfilled_demand_mean": round(float(mean_ful[d]), 4),
            "projected_expired_units_mean": round(float(mean_exp[d]), 4),
        }
        for d in range(horizon_days)
    ]

    return (
        round(prob_stockout, 4),
        round(exp_unmet, 3),
        est_stockout_date,
        est_days_before_int,
        reorder_point,
        safety_stock,
        daily_trajectory,
    )


def simulate_pair_stockout(
    *,
    panel: HistoricalSeriesPanel,
    bundle: TrainedModelBundle,
    facility_id: str,
    medicine_id: str,
    horizon_days: int = 30,
    db_path: Path | None = None,
    n_simulations: int = 400,
) -> StockoutSimulationResult:
    """Compute probabilistic demand forecast and Monte Carlo stockout profile for one (facility, medicine)."""
    if horizon_days < 1 or horizon_days > 30:
        raise ValueError("horizon_days must be between 1 and 30.")

    expected, lower, upper = predict_pair_horizon(
        panel=panel,
        bundle=bundle,
        facility_id=facility_id,
        medicine_id=medicine_id,
        horizon_days=horizon_days,
    )

    fi = panel.fac_idx[facility_id]
    mi = panel.med_idx[medicine_id]
    fac = panel.facilities[fi]
    med = panel.medicines[mi]
    sup = panel.suppliers_by_id[med["primary_supplier_id"]]

    batches_init, total_avail, total_res = _load_active_batches_for_pair(
        db_path=db_path,
        facility_id=facility_id,
        medicine_id=medicine_id,
        origin_date=panel.end_date,
    )
    expiring_within = sum(q for q, exp_off in batches_init if exp_off <= horizon_days)

    eff_lt = 0.5 * float(med["base_lead_time_days"]) + 0.5 * float(sup["base_lead_time_days"])
    rng = np.random.Generator(
        np.random.PCG64(_pair_seed(bundle.seed, facility_id, medicine_id, horizon_days))
    )

    (
        prob_stockout,
        exp_unmet,
        est_stockout_date,
        est_days_before_int,
        reorder_point,
        safety_stock,
        trajectory,
    ) = run_monte_carlo_stockout(
        rng=rng,
        batches_init=batches_init,
        expected=expected,
        lower=lower,
        upper=upper,
        horizon_days=horizon_days,
        origin_date=panel.end_date,
        eff_lead_time=eff_lt,
        lt_std=float(sup["lead_time_std_days"]),
        delay_prob=float(sup["delay_probability"]),
        mean_delay=float(sup["mean_delay_days"]),
        reliability=float(sup["reliability_score"]),
        shelf_life_days=int(med["shelf_life_days"]),
        criticality_level=str(med["criticality_level"]),
        n_simulations=n_simulations,
    )

    return StockoutSimulationResult(
        facility_id=facility_id,
        facility_name=str(fac["name"]),
        facility_type=str(fac["facility_type"]),
        medicine_id=medicine_id,
        generic_name=str(med["generic_name"]),
        criticality_level=str(med["criticality_level"]),
        horizon_days=horizon_days,
        forecast_origin_date=panel.end_date.isoformat(),
        model_used=bundle.selected_model_name,
        n_simulations=n_simulations,
        current_available_inventory=total_avail,
        current_reserved_inventory=total_res,
        expiring_within_horizon_units=expiring_within,
        effective_lead_time_days=round(eff_lt, 2),
        reorder_point_units=reorder_point,
        recommended_safety_stock=safety_stock,
        total_expected_demand=round(float(np.sum(expected)), 3),
        total_lower_demand=round(float(np.sum(lower)), 3),
        total_upper_demand=round(float(np.sum(upper)), 3),
        probability_of_stockout=prob_stockout,
        expected_unmet_demand=exp_unmet,
        estimated_stockout_date=est_stockout_date,
        estimated_days_before_intervention=est_days_before_int,
        daily_trajectory=trajectory,
    )
