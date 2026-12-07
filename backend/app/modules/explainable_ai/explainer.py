"""Deterministic, evidence-backed explainability distinguishing predictive associations from causal mechanisms."""

from __future__ import annotations

from datetime import timedelta
import math
from typing import Any

import numpy as np

from app.modules.predictive_stockout.features import HistoricalSeriesPanel
from app.modules.predictive_stockout.models import TrainedModelBundle
from app.modules.predictive_stockout.stockout import StockoutSimulationResult


def build_prediction_explanation(
    *,
    panel: HistoricalSeriesPanel,
    bundle: TrainedModelBundle,
    stockout: StockoutSimulationResult,
) -> dict[str, Any]:
    """Generate structured deterministic explanation without any LLM or external API."""
    fi = panel.fac_idx[stockout.facility_id]
    mi = panel.med_idx[stockout.medicine_id]
    med = panel.medicines[mi]
    sup = panel.suppliers_by_id[med["primary_supplier_id"]]

    t0 = panel.num_days - 1
    dem_series = panel.demand_tfm[:, fi, mi]
    unmet_series = panel.unmet_tfm[:, fi, mi]

    w7 = dem_series[max(0, t0 - 6) : t0 + 1]
    w28 = dem_series[max(0, t0 - 27) : t0 + 1]
    mean_7 = float(np.mean(w7))
    mean_28 = float(np.mean(w28))
    growth_abs = mean_7 - mean_28
    growth_pct = ((mean_7 - mean_28) / mean_28 * 100.0) if mean_28 > 1e-6 else (100.0 if mean_7 > 0 else 0.0)

    # Seasonal calendar context across target horizon
    horizon_dates = [panel.end_date + timedelta(days=d) for d in range(1, stockout.horizon_days + 1)]
    weekend_days = sum(1 for dt in horizon_dates if dt.weekday() == 6)
    avg_forecast_daily = stockout.total_expected_demand / max(1, stockout.horizon_days)
    days_of_cover = (
        round(stockout.current_available_inventory / avg_forecast_daily, 2)
        if avg_forecast_daily > 1e-6
        else None
    )

    # Top model feature importances (from trained global model)
    top_features = [
        {"feature": name, "importance_weight": weight}
        for name, weight in list(bundle.feature_importances.items())[:8]
    ]

    # Separate predictive associations (learned statistical patterns) from causal inventory mechanisms
    predictive_associations: list[str] = [
        (
            f"Trailing 7-day demand averages {mean_7:.2f} units/day vs {mean_28:.2f} units/day over 28 days "
            f"({growth_pct:+.1f}% change), which the global {bundle.selected_model_name} model associates with "
            f"projected daily demand of {avg_forecast_daily:.2f} units/day."
        ),
        (
            f"Historical zero-demand rate is {float(np.mean(w28 == 0.0)) * 100:.1f}% over the last 28 days; "
            f"target {stockout.horizon_days}-day window includes {weekend_days} Sunday(s) with lower routine clinic throughput."
        ),
        (
            f"Global model top predictive signals are "
            + ", ".join(f"{item['feature']} ({item['importance_weight']:.3f})" for item in top_features[:4])
            + "."
        ),
    ]

    causal_mechanisms: list[str] = [
        (
            f"Physical stock accounting: {stockout.current_available_inventory} unreserved units are available "
            f"to fulfill demand; {stockout.current_reserved_inventory} reserved units are excluded from routine consumption."
        ),
        (
            f"Batch expiry accounting: {stockout.expiring_within_horizon_units} active units reach expiry within "
            f"the {stockout.horizon_days}-day window and are deterministically removed under FEFO rules."
        ),
        (
            f"Replenishment lead-time physics: primary supplier {sup['supplier_id']} has effective base lead time "
            f"{stockout.effective_lead_time_days:.1f} days (std {float(sup['lead_time_std_days']):.1f}d, "
            f"delay probability {float(sup['delay_probability']) * 100:.0f}%, reliability {float(sup['reliability_score']) * 100:.0f}%). "
            + (
                f"Current cover ({days_of_cover:.1f}d) is below effective lead time."
                if (days_of_cover is not None and days_of_cover < stockout.effective_lead_time_days)
                else "Current cover meets or exceeds base lead time."
            )
        ),
    ]

    return {
        "facility_id": stockout.facility_id,
        "medicine_id": stockout.medicine_id,
        "horizon_days": stockout.horizon_days,
        "forecast_origin_date": stockout.forecast_origin_date,
        "model_used": bundle.selected_model_name,
        "epistemic_note": (
            "Predictive associations reflect statistical patterns learned from synthetic demand history and are not "
            "proven clinical causal effects. Inventory depletion, FEFO batch expiry, and lead-time delays represent "
            "deterministic physical accounting rules inside the simulation."
        ),
        "evidence": {
            "demand_growth": {
                "trailing_7d_mean": round(mean_7, 3),
                "trailing_28d_mean": round(mean_28, 3),
                "absolute_change": round(growth_abs, 3),
                "percent_change": round(growth_pct, 2),
                "trailing_28d_unmet_units": int(np.sum(unmet_series[max(0, t0 - 27) : t0 + 1])),
            },
            "seasonal_pattern": {
                "horizon_start_date": (panel.end_date + timedelta(days=1)).isoformat(),
                "horizon_end_date": (panel.end_date + timedelta(days=stockout.horizon_days)).isoformat(),
                "sundays_in_horizon": weekend_days,
                "medicine_category": str(med["category"]),
                "doy_phase_radians": round(2.0 * math.pi * ((panel.end_date.timetuple().tm_yday - 1) / 365.0), 4),
            },
            "inventory_position": {
                "current_available_inventory": stockout.current_available_inventory,
                "current_reserved_inventory": stockout.current_reserved_inventory,
                "estimated_days_of_cover": days_of_cover,
                "reorder_point_units": stockout.reorder_point_units,
                "recommended_safety_stock": stockout.recommended_safety_stock,
            },
            "batch_expiry": {
                "expiring_within_horizon_units": stockout.expiring_within_horizon_units,
                "shelf_life_days": int(med["shelf_life_days"]),
            },
            "replenishment_uncertainty": {
                "primary_supplier_id": str(sup["supplier_id"]),
                "primary_supplier_name": str(sup["name"]),
                "effective_lead_time_days": stockout.effective_lead_time_days,
                "lead_time_std_days": float(sup["lead_time_std_days"]),
                "delay_probability": float(sup["delay_probability"]),
                "mean_delay_days": float(sup["mean_delay_days"]),
                "reliability_score": float(sup["reliability_score"]),
            },
            "top_model_feature_importances": top_features,
        },
        "predictive_associations": predictive_associations,
        "causal_mechanisms": causal_mechanisms,
    }
