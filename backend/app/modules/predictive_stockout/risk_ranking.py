"""Configurable network-wide shortage risk prioritization with in-memory caching."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import math
from pathlib import Path
from typing import Any

import numpy as np

from app.db.connection import db_session
from app.modules.predictive_stockout.features import (
    HistoricalSeriesPanel,
    assemble_horizon_features,
    build_origin_features,
)
from app.modules.predictive_stockout.models import (
    TrainedModelBundle,
    predict_croston_sba,
    predict_seasonal_naive,
)
from app.modules.predictive_stockout.stockout import (
    _pair_seed,
    run_monte_carlo_stockout,
)


@dataclass(frozen=True)
class RiskWeights:
    """Configurable composite risk prioritization weights (normalized to sum to 1.0)."""

    stockout_probability: float = 0.32
    criticality: float = 0.24
    expected_unmet_demand: float = 0.20
    time_to_shortage: float = 0.14
    replenishment_delay: float = 0.10

    def normalized(self) -> "RiskWeights":
        vals = (
            max(0.0, float(self.stockout_probability)),
            max(0.0, float(self.criticality)),
            max(0.0, float(self.expected_unmet_demand)),
            max(0.0, float(self.time_to_shortage)),
            max(0.0, float(self.replenishment_delay)),
        )
        total = sum(vals)
        if total <= 1e-12:
            return RiskWeights()
        return RiskWeights(*(round(v / total, 6) for v in vals))

    def cache_key(self) -> tuple[float, float, float, float, float]:
        n = self.normalized()
        return (
            n.stockout_probability,
            n.criticality,
            n.expected_unmet_demand,
            n.time_to_shortage,
            n.replenishment_delay,
        )


CRITICALITY_RISK_FACTOR: dict[str, float] = {
    "vital": 1.0,
    "essential": 0.65,
    "necessary": 0.35,
}

# In-memory cache keyed by (trained_at_utc, db_end_date, horizon_days)
_BASE_SIM_CACHE: dict[tuple[str, str, int], list[dict[str, Any]]] = {}


def clear_risk_cache() -> None:
    """Invalidate cached network simulations when models or dataset are regenerated."""
    _BASE_SIM_CACHE.clear()


def _predict_all_pairs_daily(
    panel: HistoricalSeriesPanel,
    bundle: TrainedModelBundle,
    horizon_days: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized daily forecasts across all (F * M) pairs for days 1..horizon_days -> (N_pairs, H)."""
    t0 = panel.num_days - 1
    num_f = len(panel.facility_ids)
    num_m = len(panel.medicine_ids)
    n_pairs = num_f * num_m
    origin_feats = build_origin_features(panel, t0)

    point_h = np.zeros((n_pairs, horizon_days), dtype=np.float64)
    lower_h = np.zeros((n_pairs, horizon_days), dtype=np.float64)
    upper_h = np.zeros((n_pairs, horizon_days), dtype=np.float64)

    model_name = bundle.selected_model_name
    croston_vec = predict_croston_sba(panel, t0) if model_name == "croston_sba" else None

    for d_idx, h in enumerate(range(1, horizon_days + 1)):
        x_mat = assemble_horizon_features(panel, t0, h, origin_feats=origin_feats)
        if model_name in bundle.point_models:
            p_vec = np.maximum(0.0, bundle.point_models[model_name].predict(x_mat))
        elif model_name == "seasonal_naive":
            p_vec = np.maximum(0.0, predict_seasonal_naive(panel, t0, h))
        elif model_name == "croston_sba" and croston_vec is not None:
            p_vec = np.maximum(0.0, croston_vec)
        else:
            p_vec = np.maximum(0.0, bundle.quantile_models["q50"].predict(x_mat))

        q10 = np.maximum(0.0, bundle.quantile_models["q10"].predict(x_mat))
        q50 = np.maximum(0.0, bundle.quantile_models["q50"].predict(x_mat))
        q90 = np.maximum(0.0, bundle.quantile_models["q90"].predict(x_mat))
        stacked = np.maximum.accumulate(np.vstack([q10, q50, q90]), axis=0)

        point_h[:, d_idx] = p_vec
        lower_h[:, d_idx] = np.minimum(stacked[0], p_vec)
        upper_h[:, d_idx] = np.maximum(stacked[2], p_vec)

    # Enforce structural zero-demand for incompatible cold-chain or zero-history series
    zero_hist = np.sum(panel.demand_tfm, axis=0).reshape(-1) == 0.0
    incompat = np.zeros(n_pairs, dtype=bool)
    for fi, f in enumerate(panel.facilities):
        if f["cold_chain_capable"] == 0:
            for mi, m in enumerate(panel.medicines):
                if m["storage_requirement"] == "refrigerated_2_8c":
                    incompat[fi * num_m + mi] = True
    zero_mask = zero_hist | incompat
    point_h[zero_mask, :] = 0.0
    lower_h[zero_mask, :] = 0.0
    upper_h[zero_mask, :] = 0.0

    return point_h, lower_h, upper_h


def _load_all_active_batches(
    db_path: Path | None,
    origin_date: date,
) -> dict[tuple[str, str], tuple[list[tuple[int, int]], int, int]]:
    """Load all active batches once for fast network risk scoring."""
    grouped: dict[tuple[str, str], list[tuple[int, int]]] = {}
    totals: dict[tuple[str, str], list[int]] = {}

    with db_session(db_path, read_only=True) as conn:
        rows = conn.execute(
            """
            SELECT facility_id, medicine_id, available_qty, reserved_qty, expiry_date
            FROM inventory_batches
            WHERE status = 'active'
            ORDER BY expiry_date ASC
            """
        ).fetchall()

    for r in rows:
        key = (r["facility_id"], r["medicine_id"])
        av = int(r["available_qty"])
        rs = int(r["reserved_qty"])
        exp_offset = (date.fromisoformat(r["expiry_date"]) - origin_date).days
        tot = totals.setdefault(key, [0, 0])
        tot[0] += av
        tot[1] += rs
        if av > 0 and exp_offset > 0:
            grouped.setdefault(key, []).append((av, exp_offset))

    result: dict[tuple[str, str], tuple[list[tuple[int, int]], int, int]] = {}
    for key, tot in totals.items():
        result[key] = (grouped.get(key, []), tot[0], tot[1])
    return result


def compute_network_base_profiles(
    *,
    panel: HistoricalSeriesPanel,
    bundle: TrainedModelBundle,
    horizon_days: int = 30,
    db_path: Path | None = None,
    n_simulations: int = 150,
) -> list[dict[str, Any]]:
    """Compute or retrieve cached Monte Carlo stockout profiles across all (facility, medicine) pairs."""
    cache_id = (bundle.trained_at_utc, panel.end_date.isoformat(), horizon_days)
    if cache_id in _BASE_SIM_CACHE:
        return _BASE_SIM_CACHE[cache_id]

    point_h, lower_h, upper_h = _predict_all_pairs_daily(panel, bundle, horizon_days)
    batches_map = _load_all_active_batches(db_path, panel.end_date)
    num_m = len(panel.medicine_ids)

    profiles: list[dict[str, Any]] = []
    for fi, fac in enumerate(panel.facilities):
        fid = fac["facility_id"]
        for mi, med in enumerate(panel.medicines):
            mid = med["medicine_id"]
            row_idx = fi * num_m + mi
            sup = panel.suppliers_by_id[med["primary_supplier_id"]]
            eff_lt = 0.5 * float(med["base_lead_time_days"]) + 0.5 * float(sup["base_lead_time_days"])
            expected = point_h[row_idx]
            lower = lower_h[row_idx]
            upper = upper_h[row_idx]

            batches_init, total_avail, total_res = batches_map.get((fid, mid), ([], 0, 0))
            expiring_within = sum(q for q, exp_off in batches_init if exp_off <= horizon_days)

            rng = np.random.Generator(
                np.random.PCG64(_pair_seed(bundle.seed, fid, mid, horizon_days))
            )
            (
                prob_stockout,
                exp_unmet,
                est_stockout_date,
                est_days_before_int,
                reorder_point,
                safety_stock,
                _,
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

            expected_delay_days = float(sup["delay_probability"]) * float(sup["mean_delay_days"])
            profiles.append(
                {
                    "facility_id": fid,
                    "facility_name": str(fac["name"]),
                    "facility_type": str(fac["facility_type"]),
                    "zone": str(fac["zone"]),
                    "medicine_id": mid,
                    "generic_name": str(med["generic_name"]),
                    "category": str(med["category"]),
                    "criticality_level": str(med["criticality_level"]),
                    "horizon_days": horizon_days,
                    "current_available_inventory": total_avail,
                    "current_reserved_inventory": total_res,
                    "expiring_within_horizon_units": expiring_within,
                    "total_expected_demand": round(float(np.sum(expected)), 2),
                    "probability_of_stockout": prob_stockout,
                    "expected_unmet_demand": exp_unmet,
                    "estimated_stockout_date": est_stockout_date,
                    "estimated_days_before_intervention": est_days_before_int,
                    "effective_lead_time_days": round(eff_lt, 2),
                    "expected_replenishment_delay_days": round(expected_delay_days, 2),
                    "reorder_point_units": reorder_point,
                    "recommended_safety_stock": safety_stock,
                }
            )

    _BASE_SIM_CACHE[cache_id] = profiles
    return profiles


def rank_network_risks(
    *,
    panel: HistoricalSeriesPanel,
    bundle: TrainedModelBundle,
    horizon_days: int = 30,
    weights: RiskWeights | None = None,
    db_path: Path | None = None,
) -> tuple[RiskWeights, list[dict[str, Any]]]:
    """Score and sort all facility-medicine pairs using configurable composite risk weights."""
    norm_w = (weights or RiskWeights()).normalized()
    profiles = compute_network_base_profiles(
        panel=panel,
        bundle=bundle,
        horizon_days=horizon_days,
        db_path=db_path,
    )

    max_unmet = max((p["expected_unmet_demand"] for p in profiles), default=0.0)
    unmet_denom = math.log1p(max(10.0, max_unmet))

    scored: list[dict[str, Any]] = []
    for p in profiles:
        prob_comp = float(p["probability_of_stockout"])
        crit_comp = CRITICALITY_RISK_FACTOR.get(p["criticality_level"], 0.35)
        unmet_comp = min(1.0, math.log1p(float(p["expected_unmet_demand"])) / unmet_denom)
        days_int = p["estimated_days_before_intervention"]
        if days_int is None:
            time_comp = 0.0
        else:
            time_comp = max(0.0, 1.0 - min(1.0, float(days_int) / float(horizon_days)))
        delay_comp = min(
            1.0,
            (float(p["effective_lead_time_days"]) + float(p["expected_replenishment_delay_days"])) / 21.0,
        )

        raw_score = (
            norm_w.stockout_probability * prob_comp
            + norm_w.criticality * crit_comp
            + norm_w.expected_unmet_demand * unmet_comp
            + norm_w.time_to_shortage * time_comp
            + norm_w.replenishment_delay * delay_comp
        )
        risk_score = round(100.0 * raw_score, 2)

        if risk_score >= 70.0 or (prob_comp >= 0.70 and p["criticality_level"] == "vital"):
            tier = "critical"
        elif risk_score >= 50.0 or prob_comp >= 0.45:
            tier = "high"
        elif risk_score >= 30.0 or prob_comp >= 0.15:
            tier = "moderate"
        else:
            tier = "low"

        item = dict(p)
        item["risk_score"] = risk_score
        item["risk_tier"] = tier
        item["score_components"] = {
            "stockout_probability_norm": round(prob_comp, 4),
            "criticality_norm": round(crit_comp, 4),
            "unmet_demand_norm": round(unmet_comp, 4),
            "time_urgency_norm": round(time_comp, 4),
            "replenishment_delay_norm": round(delay_comp, 4),
        }
        scored.append(item)

    scored.sort(
        key=lambda r: (
            -r["risk_score"],
            -r["probability_of_stockout"],
            -r["expected_unmet_demand"],
            r["facility_id"],
            r["medicine_id"],
        )
    )
    for rank_idx, item in enumerate(scored, start=1):
        item["rank"] = rank_idx

    return norm_w, scored
