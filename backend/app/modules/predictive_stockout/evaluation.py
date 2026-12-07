"""Scientific chronological & rolling-origin forecasting evaluation (no random splits, no MAPE on zeros)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from app.modules.predictive_stockout.features import HistoricalSeriesPanel


@dataclass(frozen=True)
class PointForecastMetrics:
    n_observations: int
    mae: float
    rmse: float
    wape: float
    mase: float | None
    bias: float
    normalized_bias: float


@dataclass(frozen=True)
class QuantileForecastMetrics:
    n_observations: int
    pinball_q10: float
    pinball_q50: float
    pinball_q90: float
    mean_pinball_loss: float
    coverage_80pct: float
    mean_interval_width: float


def compute_pinball_loss(y_true: np.ndarray, y_pred: np.ndarray, q: float) -> float:
    """Compute pinball (quantile) loss at quantile q in (0, 1)."""
    diff = y_true - y_pred
    loss = np.maximum(q * diff, (q - 1.0) * diff)
    return float(np.mean(loss))


def compute_point_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    *,
    mase_scale: float | None = None,
) -> PointForecastMetrics:
    """Compute MAE, RMSE, WAPE, valid MASE, and forecast bias without dividing by zero."""
    if y_true.size == 0:
        return PointForecastMetrics(
            n_observations=0,
            mae=0.0,
            rmse=0.0,
            wape=0.0,
            mase=None,
            bias=0.0,
            normalized_bias=0.0,
        )

    err = y_pred - y_true
    abs_err = np.abs(err)
    mae = float(np.mean(abs_err))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    sum_abs_y = float(np.sum(np.abs(y_true)))
    wape = float(np.sum(abs_err) / sum_abs_y) if sum_abs_y > 1e-9 else 0.0
    bias = float(np.mean(err))
    sum_y = float(np.sum(y_true))
    norm_bias = float(np.sum(err) / sum_y) if abs(sum_y) > 1e-9 else 0.0
    mase = float(mae / mase_scale) if (mase_scale is not None and mase_scale > 1e-9) else None

    return PointForecastMetrics(
        n_observations=int(y_true.size),
        mae=round(mae, 4),
        rmse=round(rmse, 4),
        wape=round(wape, 4),
        mase=round(mase, 4) if mase is not None else None,
        bias=round(bias, 4),
        normalized_bias=round(norm_bias, 4),
    )


def compute_quantile_metrics(
    y_true: np.ndarray,
    q10: np.ndarray,
    q50: np.ndarray,
    q90: np.ndarray,
) -> QuantileForecastMetrics:
    """Compute pinball loss across q10/q50/q90 and empirical 80% interval coverage."""
    if y_true.size == 0:
        return QuantileForecastMetrics(0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    p10 = compute_pinball_loss(y_true, q10, 0.10)
    p50 = compute_pinball_loss(y_true, q50, 0.50)
    p90 = compute_pinball_loss(y_true, q90, 0.90)
    cov = float(np.mean((y_true >= q10) & (y_true <= q90)))
    width = float(np.mean(q90 - q10))
    return QuantileForecastMetrics(
        n_observations=int(y_true.size),
        pinball_q10=round(p10, 4),
        pinball_q50=round(p50, 4),
        pinball_q90=round(p90, 4),
        mean_pinball_loss=round((p10 + p50 + p90) / 3.0, 4),
        coverage_80pct=round(cov, 4),
        mean_interval_width=round(width, 4),
    )


def compute_in_sample_mase_scale(
    panel: HistoricalSeriesPanel,
    train_end_day: int,
    pair_mask: np.ndarray | None = None,
) -> float | None:
    """Compute mean absolute 1-step naive difference over the training period where denominator > 0."""
    dem = panel.demand_tfm[: train_end_day + 1]  # (T_train, F, M)
    if dem.shape[0] < 2:
        return None
    diffs = np.abs(np.diff(dem, axis=0))  # (T_train - 1, F, M)
    if pair_mask is not None:
        diffs = diffs[:, pair_mask]
    per_series_scale = np.mean(diffs, axis=0)
    valid = per_series_scale[per_series_scale > 1e-9]
    if valid.size == 0:
        return None
    return float(np.mean(valid))


def evaluate_predictions_stratified(
    *,
    panel: HistoricalSeriesPanel,
    y_true: np.ndarray,
    preds_by_model: dict[str, np.ndarray],
    q10_pred: np.ndarray,
    q50_pred: np.ndarray,
    q90_pred: np.ndarray,
    horizons: np.ndarray,
    fac_indices: np.ndarray,
    med_indices: np.ndarray,
    train_end_day: int,
) -> dict[str, Any]:
    """Compute overall and stratified scientific metrics for all evaluated models."""
    vital_obs = panel.vital_mask_fm[fac_indices, med_indices]
    inter_obs = panel.intermittent_mask_fm[fac_indices, med_indices]

    scale_all = compute_in_sample_mase_scale(panel, train_end_day)
    scale_vital = compute_in_sample_mase_scale(panel, train_end_day, panel.vital_mask_fm)
    scale_inter = compute_in_sample_mase_scale(panel, train_end_day, panel.intermittent_mask_fm)

    horizon_masks = {
        "horizon_1_7d": (horizons >= 1) & (horizons <= 7),
        "horizon_8_14d": (horizons >= 8) & (horizons <= 14),
        "horizon_15_30d": (horizons >= 15) & (horizons <= 30),
    }

    fac_types = [f["facility_type"] for f in panel.facilities]
    obs_ftypes = np.array([fac_types[fi] for fi in fac_indices])

    model_summaries: dict[str, Any] = {}
    for model_name, y_hat in preds_by_model.items():
        by_horizon = {
            h_label: asdict(compute_point_metrics(y_true[mask], y_hat[mask], mase_scale=scale_all))
            for h_label, mask in horizon_masks.items()
            if np.any(mask)
        }
        by_facility_type = {
            ft: asdict(compute_point_metrics(y_true[obs_ftypes == ft], y_hat[obs_ftypes == ft], mase_scale=scale_all))
            for ft in ("warehouse", "hospital", "chc", "phc")
            if np.any(obs_ftypes == ft)
        }
        per_facility = {
            panel.facility_ids[fi]: asdict(
                compute_point_metrics(y_true[fac_indices == fi], y_hat[fac_indices == fi], mase_scale=scale_all)
            )
            for fi in range(len(panel.facility_ids))
            if np.any(fac_indices == fi)
        }

        model_summaries[model_name] = {
            "overall": asdict(compute_point_metrics(y_true, y_hat, mase_scale=scale_all)),
            "vital_medicines": asdict(compute_point_metrics(y_true[vital_obs], y_hat[vital_obs], mase_scale=scale_vital)),
            "intermittent_demand": asdict(compute_point_metrics(y_true[inter_obs], y_hat[inter_obs], mase_scale=scale_inter)),
            "by_horizon": by_horizon,
            "by_facility_type": by_facility_type,
            "per_facility": per_facility,
        }

    quantile_summary = {
        "overall": asdict(compute_quantile_metrics(y_true, q10_pred, q50_pred, q90_pred)),
        "vital_medicines": asdict(
            compute_quantile_metrics(y_true[vital_obs], q10_pred[vital_obs], q50_pred[vital_obs], q90_pred[vital_obs])
        ),
        "intermittent_demand": asdict(
            compute_quantile_metrics(y_true[inter_obs], q10_pred[inter_obs], q50_pred[inter_obs], q90_pred[inter_obs])
        ),
        "by_horizon": {
            h_label: asdict(compute_quantile_metrics(y_true[mask], q10_pred[mask], q50_pred[mask], q90_pred[mask]))
            for h_label, mask in horizon_masks.items()
            if np.any(mask)
        },
    }

    return {
        "models": model_summaries,
        "quantile_uncertainty": quantile_summary,
    }
