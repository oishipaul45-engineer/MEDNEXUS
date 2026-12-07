"""Global demand forecasting models, intermittent baselines, quantile models, and training pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import time
from typing import Any, Literal

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance

from app.core.config import get_settings
from app.modules.predictive_stockout.evaluation import evaluate_predictions_stratified
from app.modules.predictive_stockout.features import (
    FEATURE_NAMES,
    HistoricalSeriesPanel,
    assemble_horizon_features,
    build_origin_features,
    load_historical_panel,
)

TrainingMode = Literal["demo", "research"]


def predict_seasonal_naive(
    panel: HistoricalSeriesPanel,
    origin_t: int,
    horizon_h: int,
) -> np.ndarray:
    """Strictly causal weekly seasonal naive forecast for all (F * M) pairs."""
    weeks_back = ((horizon_h - 1) // 7) + 1
    src_t = origin_t + horizon_h - 7 * weeks_back
    if src_t < 0:
        return np.mean(panel.demand_tfm[: origin_t + 1], axis=0).reshape(-1)
    return panel.demand_tfm[src_t].reshape(-1).copy()


def predict_croston_sba(
    panel: HistoricalSeriesPanel,
    origin_t: int,
    alpha: float = 0.15,
) -> np.ndarray:
    """Causal Syntetos-Boylan Approximation (Croston-SBA) for intermittent demand up to origin_t."""
    dem = panel.demand_tfm[: origin_t + 1].reshape(origin_t + 1, -1)  # (T_hist, N_pairs)
    n_pairs = dem.shape[1]

    # Initialize z and p from first positive demand per series; 0 if never demanded
    z = np.zeros(n_pairs, dtype=np.float64)
    p = np.ones(n_pairs, dtype=np.float64)
    initialized = np.zeros(n_pairs, dtype=bool)
    q_interval = np.ones(n_pairs, dtype=np.float64)

    for t in range(origin_t + 1):
        y_t = dem[t]
        pos = y_t > 0.0

        first_pos = pos & (~initialized)
        if np.any(first_pos):
            z[first_pos] = y_t[first_pos]
            p[first_pos] = np.maximum(1.0, q_interval[first_pos])
            initialized[first_pos] = True
            q_interval[first_pos] = 1.0

        repeat_pos = pos & initialized & (~first_pos)
        if np.any(repeat_pos):
            z[repeat_pos] = z[repeat_pos] + alpha * (y_t[repeat_pos] - z[repeat_pos])
            p[repeat_pos] = p[repeat_pos] + alpha * (q_interval[repeat_pos] - p[repeat_pos])
            q_interval[repeat_pos] = 1.0

        zero_step = ~pos
        if np.any(zero_step):
            q_interval[zero_step] += 1.0

    sba_factor = 1.0 - (alpha / 2.0)
    forecast = np.where(initialized, sba_factor * (z / np.maximum(p, 1.0)), 0.0)
    return np.maximum(0.0, forecast)


@dataclass
class TrainedModelBundle:
    """Serialized global forecasting artifact bundle."""

    bundle_version: str
    mode: TrainingMode
    dataset_preset: str
    seed: int
    trained_at_utc: str
    training_duration_seconds: float
    evaluation_duration_seconds: float
    feature_names: tuple[str, ...]
    selected_model_name: str
    selection_criterion: str
    point_models: dict[str, Any]
    quantile_models: dict[str, Any]
    feature_importances: dict[str, float]
    split_metadata: dict[str, Any]
    validation_report: dict[str, Any]
    test_report: dict[str, Any]


def _build_split_schedule(num_days: int, mode: TrainingMode) -> dict[str, Any]:
    """Construct strict non-overlapping chronological train/val/test rolling-origin splits."""
    if num_days >= 300 and mode == "research":
        val_start = 245
        test_start = 305
        train_origins = list(range(28, 215, 12))
        train_horizons = (1, 7, 14, 21, 30)
        val_origins = [244, 260, 274]
        val_horizons = tuple(range(1, 31))
        test_origins = [304, 320, 334]
        test_horizons = tuple(range(1, 31))
    else:
        # Lightweight demo schedule (90 days)
        val_start = max(40, int(round(num_days * 0.50)))
        test_start = max(val_start + 15, int(round(num_days * 0.66)))
        train_origins = list(range(28, val_start - 1, 2))
        train_horizons = (1, 3, 7, 14)
        val_origins = [val_start - 1, min(test_start - 8, val_start + 4)]
        val_horizons = tuple(range(1, min(15, test_start - val_start + 1)))
        test_origins = [test_start - 1]
        test_horizons = tuple(range(1, min(31, num_days - test_start + 1)))

    return {
        "val_start": val_start,
        "test_start": test_start,
        "train_end_day": val_start - 1,
        "train_origins": train_origins,
        "train_horizons": train_horizons,
        "val_origins": val_origins,
        "val_horizons": val_horizons,
        "test_origins": test_origins,
        "test_horizons": test_horizons,
    }


def _collect_supervised_strict(
    panel: HistoricalSeriesPanel,
    origins: list[int],
    horizons: tuple[int, ...],
    *,
    max_target_day: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Assemble (X, y, h_vec, fac_idx_vec, med_idx_vec) strictly enforcing target_day <= max_target_day."""
    num_f = len(panel.facility_ids)
    num_m = len(panel.medicine_ids)
    base_fi = np.repeat(np.arange(num_f, dtype=np.int64), num_m)
    base_mi = np.tile(np.arange(num_m, dtype=np.int64), num_f)

    x_list: list[np.ndarray] = []
    y_list: list[np.ndarray] = []
    h_list: list[np.ndarray] = []
    fi_list: list[np.ndarray] = []
    mi_list: list[np.ndarray] = []

    for origin_t in origins:
        origin_feats = build_origin_features(panel, origin_t)
        for h in horizons:
            target_t = origin_t + h
            if target_t > max_target_day:
                continue
            x_mat = assemble_horizon_features(panel, origin_t, h, origin_feats=origin_feats)
            y_vec = panel.demand_tfm[target_t].reshape(-1)
            x_list.append(x_mat)
            y_list.append(y_vec)
            h_list.append(np.full(y_vec.size, h, dtype=np.int64))
            fi_list.append(base_fi)
            mi_list.append(base_mi)

    return (
        np.vstack(x_list),
        np.concatenate(y_list),
        np.concatenate(h_list),
        np.concatenate(fi_list),
        np.concatenate(mi_list),
    )


def _evaluate_rolling_origins(
    *,
    panel: HistoricalSeriesPanel,
    origins: list[int],
    horizons: tuple[int, ...],
    max_target_day: int,
    train_end_day: int,
    point_models: dict[str, Any],
    quantile_models: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate all 5 forecasting approaches across rolling origins without target leakage."""
    num_f = len(panel.facility_ids)
    num_m = len(panel.medicine_ids)
    base_fi = np.repeat(np.arange(num_f, dtype=np.int64), num_m)
    base_mi = np.tile(np.arange(num_m, dtype=np.int64), num_f)

    y_all: list[np.ndarray] = []
    h_all: list[np.ndarray] = []
    fi_all: list[np.ndarray] = []
    mi_all: list[np.ndarray] = []
    preds: dict[str, list[np.ndarray]] = {
        "seasonal_naive": [],
        "croston_sba": [],
        "random_forest": [],
        "hist_gradient_boosting": [],
        "quantile_median_q50": [],
    }
    q10_list: list[np.ndarray] = []
    q90_list: list[np.ndarray] = []

    for origin_t in origins:
        origin_feats = build_origin_features(panel, origin_t)
        croston_vec = predict_croston_sba(panel, origin_t)
        for h in horizons:
            target_t = origin_t + h
            if target_t > max_target_day:
                continue
            x_mat = assemble_horizon_features(panel, origin_t, h, origin_feats=origin_feats)
            y_vec = panel.demand_tfm[target_t].reshape(-1)
            y_all.append(y_vec)
            h_all.append(np.full(y_vec.size, h, dtype=np.int64))
            fi_all.append(base_fi)
            mi_all.append(base_mi)

            preds["seasonal_naive"].append(np.maximum(0.0, predict_seasonal_naive(panel, origin_t, h)))
            preds["croston_sba"].append(np.maximum(0.0, croston_vec))
            preds["random_forest"].append(np.maximum(0.0, point_models["random_forest"].predict(x_mat)))
            preds["hist_gradient_boosting"].append(np.maximum(0.0, point_models["hist_gradient_boosting"].predict(x_mat)))

            q10_raw = np.maximum(0.0, quantile_models["q10"].predict(x_mat))
            q50_raw = np.maximum(0.0, quantile_models["q50"].predict(x_mat))
            q90_raw = np.maximum(0.0, quantile_models["q90"].predict(x_mat))
            stacked = np.maximum.accumulate(np.vstack([q10_raw, q50_raw, q90_raw]), axis=0)
            q10_list.append(stacked[0])
            preds["quantile_median_q50"].append(stacked[1])
            q90_list.append(stacked[2])

    y_cat = np.concatenate(y_all)
    h_cat = np.concatenate(h_all)
    fi_cat = np.concatenate(fi_all)
    mi_cat = np.concatenate(mi_all)
    preds_cat = {k: np.concatenate(v) for k, v in preds.items()}
    q10_cat = np.concatenate(q10_list)
    q50_cat = preds_cat["quantile_median_q50"]
    q90_cat = np.concatenate(q90_list)

    return evaluate_predictions_stratified(
        panel=panel,
        y_true=y_cat,
        preds_by_model=preds_cat,
        q10_pred=q10_cat,
        q50_pred=q50_cat,
        q90_pred=q90_cat,
        horizons=h_cat,
        fac_indices=fi_cat,
        med_indices=mi_cat,
        train_end_day=train_end_day,
    )


def get_bundle_path(models_dir: Path | None = None, preset: str | None = None) -> Path:
    """Resolve serialized model bundle path under trained_models/."""
    base = Path(models_dir) if models_dir is not None else get_settings().resolved_models_dir
    suffix = f"_{preset}" if preset else ""
    return base / f"stockout_bundle{suffix}.joblib"


def train_and_evaluate_models(
    *,
    db_path: Path | None = None,
    models_dir: Path | None = None,
    mode: TrainingMode = "demo",
    seed: int | None = None,
    save_artifact: bool = True,
) -> tuple[TrainedModelBundle, Path | None]:
    """Train global models + baselines, evaluate chronologically, select best on validation WAPE, and persist."""
    settings = get_settings()
    active_seed = settings.default_random_seed if seed is None else int(seed)
    panel = load_historical_panel(db_path)

    split = _build_split_schedule(panel.num_days, mode)

    t_train_start = time.perf_counter()
    x_train, y_train, _, _, _ = _collect_supervised_strict(
        panel,
        split["train_origins"],
        split["train_horizons"],
        max_target_day=split["train_end_day"],
    )

    if mode == "research":
        rf_cfg = {
            "n_estimators": 40,
            "max_depth": 13,
            "min_samples_leaf": 6,
            "max_samples": 0.45,
            "n_jobs": 1,
            "random_state": active_seed,
        }
        hgb_cfg = {"max_iter": 140, "max_depth": 8, "learning_rate": 0.05, "min_samples_leaf": 20, "random_state": active_seed}
        q_iter = 110
    else:
        rf_cfg = {"n_estimators": 35, "max_depth": 12, "min_samples_leaf": 5, "n_jobs": 1, "random_state": active_seed}
        hgb_cfg = {"max_iter": 100, "max_depth": 8, "learning_rate": 0.06, "min_samples_leaf": 15, "random_state": active_seed}
        q_iter = 90

    x_train = x_train.astype(np.float32, copy=False)

    rf_model = RandomForestRegressor(**rf_cfg)
    rf_model.fit(x_train, y_train)

    hgb_model = HistGradientBoostingRegressor(loss="squared_error", **hgb_cfg)
    hgb_model.fit(x_train, y_train)

    q10_model = HistGradientBoostingRegressor(
        loss="quantile", quantile=0.10, max_iter=q_iter, max_depth=8, learning_rate=0.06, min_samples_leaf=20, random_state=active_seed
    )
    q50_model = HistGradientBoostingRegressor(
        loss="quantile", quantile=0.50, max_iter=q_iter, max_depth=8, learning_rate=0.06, min_samples_leaf=20, random_state=active_seed
    )
    q90_model = HistGradientBoostingRegressor(
        loss="quantile", quantile=0.90, max_iter=q_iter, max_depth=8, learning_rate=0.06, min_samples_leaf=20, random_state=active_seed
    )
    q10_model.fit(x_train, y_train)
    q50_model.fit(x_train, y_train)
    q90_model.fit(x_train, y_train)

    train_duration = round(time.perf_counter() - t_train_start, 3)

    point_models = {
        "random_forest": rf_model,
        "hist_gradient_boosting": hgb_model,
    }
    quantile_models = {
        "q10": q10_model,
        "q50": q50_model,
        "q90": q90_model,
    }

    t_eval_start = time.perf_counter()
    validation_report = _evaluate_rolling_origins(
        panel=panel,
        origins=split["val_origins"],
        horizons=split["val_horizons"],
        max_target_day=split["test_start"] - 1,
        train_end_day=split["train_end_day"],
        point_models=point_models,
        quantile_models=quantile_models,
    )

    # Model selection strictly on VALIDATION WAPE (never held-out test!)
    candidate_names = (
        "seasonal_naive",
        "croston_sba",
        "random_forest",
        "hist_gradient_boosting",
        "quantile_median_q50",
    )
    selected_model_name = min(
        candidate_names,
        key=lambda m: float(validation_report["models"][m]["overall"]["wape"]),
    )

    # Held-out test evaluation (strictly post-selection reporting)
    test_report = _evaluate_rolling_origins(
        panel=panel,
        origins=split["test_origins"],
        horizons=split["test_horizons"],
        max_target_day=panel.num_days - 1,
        train_end_day=split["train_end_day"],
        point_models=point_models,
        quantile_models=quantile_models,
    )

    # Compute actual feature importances for selected ML model on validation slice
    x_val_sub, y_val_sub, _, _, _ = _collect_supervised_strict(
        panel,
        [split["val_origins"][0]],
        (1, 7, min(14, split["val_horizons"][-1])),
        max_target_day=split["test_start"] - 1,
    )
    rng = np.random.Generator(np.random.PCG64(active_seed))
    if x_val_sub.shape[0] > 4000:
        idx_sub = rng.choice(x_val_sub.shape[0], size=4000, replace=False)
        x_imp, y_imp = x_val_sub[idx_sub], y_val_sub[idx_sub]
    else:
        x_imp, y_imp = x_val_sub, y_val_sub

    if selected_model_name == "random_forest":
        raw_imp = np.maximum(0.0, rf_model.feature_importances_)
    else:
        target_est = q50_model if selected_model_name == "quantile_median_q50" else hgb_model
        perm = permutation_importance(
            target_est,
            x_imp,
            y_imp,
            n_repeats=3,
            random_state=active_seed,
            n_jobs=1,
            scoring="neg_mean_absolute_error",
        )
        raw_imp = np.maximum(0.0, perm.importances_mean)

    imp_sum = float(np.sum(raw_imp))
    norm_imp = raw_imp / imp_sum if imp_sum > 1e-12 else np.full(len(FEATURE_NAMES), 1.0 / len(FEATURE_NAMES))
    feature_importances = {
        name: round(float(val), 6)
        for name, val in sorted(zip(FEATURE_NAMES, norm_imp), key=lambda kv: kv[1], reverse=True)
    }

    eval_duration = round(time.perf_counter() - t_eval_start, 3)

    bundle = TrainedModelBundle(
        bundle_version="3.0.0",
        mode=mode,
        dataset_preset=panel.preset,
        seed=active_seed,
        trained_at_utc=datetime.now(timezone.utc).isoformat(),
        training_duration_seconds=train_duration,
        evaluation_duration_seconds=eval_duration,
        feature_names=FEATURE_NAMES,
        selected_model_name=selected_model_name,
        selection_criterion="validation_overall_wape",
        point_models=point_models,
        quantile_models=quantile_models,
        feature_importances=feature_importances,
        split_metadata={
            "train_rows": int(x_train.shape[0]),
            "val_start_day": split["val_start"],
            "test_start_day": split["test_start"],
            "num_days": panel.num_days,
            "train_origins_count": len(split["train_origins"]),
            "val_origins": split["val_origins"],
            "test_origins": split["test_origins"],
        },
        validation_report=validation_report,
        test_report=test_report,
    )

    saved_path: Path | None = None
    if save_artifact:
        target_dir = Path(models_dir) if models_dir is not None else settings.resolved_models_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        # Save both preset-specific artifact and active latest artifact
        preset_path = get_bundle_path(target_dir, panel.preset)
        latest_path = get_bundle_path(target_dir)
        joblib.dump(bundle, preset_path, compress=3)
        joblib.dump(bundle, latest_path, compress=3)
        saved_path = latest_path

    return bundle, saved_path


def load_trained_bundle(models_dir: Path | None = None, preset: str | None = None) -> TrainedModelBundle | None:
    """Load persisted model bundle if trained, else return None (never fabricate)."""
    target_dir = Path(models_dir) if models_dir is not None else get_settings().resolved_models_dir
    path = get_bundle_path(target_dir, preset) if preset else get_bundle_path(target_dir)
    if not path.exists():
        return None
    return joblib.load(path)


def predict_pair_horizon(
    panel: HistoricalSeriesPanel,
    bundle: TrainedModelBundle,
    facility_id: str,
    medicine_id: str,
    horizon_days: int = 30,
    origin_t: int | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Predict daily point, q10, and q90 demand for days 1..horizon_days for one (facility, medicine)."""
    if facility_id not in panel.fac_idx:
        raise KeyError(f"Unknown facility_id '{facility_id}'")
    if medicine_id not in panel.med_idx:
        raise KeyError(f"Unknown medicine_id '{medicine_id}'")

    fi = panel.fac_idx[facility_id]
    mi = panel.med_idx[medicine_id]
    t0 = (panel.num_days - 1) if origin_t is None else int(origin_t)

    # Zero-demand structural guard: if cold-chain incompatible or zero historical demand & 0 rate
    fac = panel.facilities[fi]
    med = panel.medicines[mi]
    if med["storage_requirement"] == "refrigerated_2_8c" and fac["cold_chain_capable"] == 0:
        zeros = np.zeros(horizon_days, dtype=np.float64)
        return zeros, zeros.copy(), zeros.copy()

    pair_idx = (np.array([fi], dtype=np.int64), np.array([mi], dtype=np.int64))
    origin_feats = build_origin_features(panel, t0, pair_indices=pair_idx)
    x_rows = np.vstack(
        [
            assemble_horizon_features(panel, t0, h, origin_feats=origin_feats, pair_indices=pair_idx)
            for h in range(1, horizon_days + 1)
        ]
    )

    model_name = bundle.selected_model_name
    if model_name in bundle.point_models:
        point_raw = np.maximum(0.0, bundle.point_models[model_name].predict(x_rows))
    elif model_name == "seasonal_naive":
        point_raw = np.array(
            [max(0.0, float(predict_seasonal_naive(panel, t0, h)[fi * len(panel.medicine_ids) + mi])) for h in range(1, horizon_days + 1)]
        )
    elif model_name == "croston_sba":
        c_val = max(0.0, float(predict_croston_sba(panel, t0)[fi * len(panel.medicine_ids) + mi]))
        point_raw = np.full(horizon_days, c_val, dtype=np.float64)
    else:
        point_raw = np.maximum(0.0, bundle.quantile_models["q50"].predict(x_rows))

    q10_raw = np.maximum(0.0, bundle.quantile_models["q10"].predict(x_rows))
    q50_raw = np.maximum(0.0, bundle.quantile_models["q50"].predict(x_rows))
    q90_raw = np.maximum(0.0, bundle.quantile_models["q90"].predict(x_rows))
    stacked = np.maximum.accumulate(np.vstack([q10_raw, q50_raw, q90_raw]), axis=0)

    # Zero-demand preservation: if entire historical series is identically zero, keep point & lower at 0
    if float(np.sum(panel.demand_tfm[: t0 + 1, fi, mi])) == 0.0:
        return np.zeros(horizon_days), np.zeros(horizon_days), np.zeros(horizon_days)

    lower = np.minimum(stacked[0], point_raw)
    upper = np.maximum(stacked[2], point_raw)
    return point_raw, lower, upper
