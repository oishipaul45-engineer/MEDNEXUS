"""Leakage-safe scientific feature engineering for MEDNEXUS demand forecasting."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
import math
from pathlib import Path
import sqlite3
from typing import Any

import numpy as np

from app.db.connection import db_session

FACILITY_TYPE_CODES: dict[str, int] = {
    "warehouse": 0,
    "hospital": 1,
    "chc": 2,
    "phc": 3,
}

CRITICALITY_LEVEL_SCORES: dict[str, int] = {
    "necessary": 1,
    "essential": 2,
    "vital": 3,
}

STORAGE_REQ_CODES: dict[str, int] = {
    "ambient": 0,
    "controlled_ambient_15_25c": 1,
    "refrigerated_2_8c": 2,
}

DOSAGE_FORM_CODES: dict[str, int] = {
    "Tablet": 0,
    "Capsule": 1,
    "IV Solution": 2,
    "Powder for Oral Solution": 3,
    "Syrup": 4,
    "Inhaler": 5,
    "Drops": 6,
    "Injection": 7,
    "Vial": 8,
    "Prefilled Syringe": 9,
}

FEATURE_NAMES: tuple[str, ...] = (
    "horizon_days",
    "target_dow_sin",
    "target_dow_cos",
    "target_is_sunday",
    "target_doy_sin",
    "target_doy_cos",
    "origin_demand",
    "lag_1_demand",
    "lag_7_demand",
    "lag_14_demand",
    "lag_28_demand",
    "rolling_mean_7",
    "rolling_mean_14",
    "rolling_mean_28",
    "rolling_std_7",
    "rolling_std_14",
    "rolling_std_28",
    "rolling_cv_14",
    "demand_trend_7_28",
    "nonzero_freq_28",
    "days_since_last_demand",
    "fulfilled_ratio_14",
    "unmet_sum_14",
    "receipts_count_28",
    "days_since_last_receipt",
    "facility_type_code",
    "facility_zone_code",
    "bed_capacity",
    "daily_patient_throughput",
    "storage_capacity_units",
    "cold_chain_capable",
    "medicine_criticality_score",
    "medicine_category_code",
    "dosage_form_code",
    "storage_req_code",
    "shelf_life_days",
    "simulated_unit_cost_inr",
    "supplier_reliability_score",
    "effective_lead_time_days",
    "supplier_delay_probability",
    "supplier_mean_delay_days",
    "history_days_available",
)


@dataclass
class HistoricalSeriesPanel:
    """In-memory chronological tensor representation loaded from SQLite."""

    start_date: date
    end_date: date
    num_days: int
    preset: str
    seed: int
    facility_ids: tuple[str, ...]
    medicine_ids: tuple[str, ...]
    fac_idx: dict[str, int]
    med_idx: dict[str, int]
    facilities: list[dict[str, Any]]
    medicines: list[dict[str, Any]]
    suppliers_by_id: dict[str, dict[str, Any]]
    # Shapes: (T, F, M)
    demand_tfm: np.ndarray
    fulfilled_tfm: np.ndarray
    unmet_tfm: np.ndarray
    supplier_receipts_tfm: np.ndarray
    closing_tfm: np.ndarray
    # Static feature matrix per (F, M) -> shape (F, M, 17)
    static_fm: np.ndarray
    # Metadata masks per (F, M)
    vital_mask_fm: np.ndarray
    intermittent_mask_fm: np.ndarray


def load_historical_panel(
    db_path: Path | None = None,
    *,
    max_day_index: int | None = None,
) -> HistoricalSeriesPanel:
    """Load SQLite historical time series into dense NumPy tensors without leaking future days > max_day_index."""
    with db_session(db_path, read_only=True) as conn:
        meta = conn.execute("SELECT * FROM dataset_metadata WHERE id = 1").fetchone()
        if meta is None:
            raise RuntimeError("Dataset is not initialized in SQLite. Generate dataset first.")

        fac_rows = conn.execute("SELECT * FROM facilities ORDER BY facility_id ASC").fetchall()
        med_rows = conn.execute("SELECT * FROM medicines ORDER BY medicine_id ASC").fetchall()
        sup_rows = conn.execute("SELECT * FROM suppliers ORDER BY supplier_id ASC").fetchall()

        facilities = [dict(r) for r in fac_rows]
        medicines = [dict(r) for r in med_rows]
        suppliers_by_id = {r["supplier_id"]: dict(r) for r in sup_rows}

        facility_ids = tuple(f["facility_id"] for f in facilities)
        medicine_ids = tuple(m["medicine_id"] for m in medicines)
        fac_idx = {fid: i for i, fid in enumerate(facility_ids)}
        med_idx = {mid: j for j, mid in enumerate(medicine_ids)}

        total_days = int(meta["num_days"])
        effective_days = total_days if max_day_index is None else min(total_days, int(max_day_index) + 1)
        if effective_days <= 0:
            raise ValueError("max_day_index must be >= 0")

        num_f = len(facilities)
        num_m = len(medicines)

        demand_tfm = np.zeros((effective_days, num_f, num_m), dtype=np.float64)
        fulfilled_tfm = np.zeros((effective_days, num_f, num_m), dtype=np.float64)
        unmet_tfm = np.zeros((effective_days, num_f, num_m), dtype=np.float64)
        supplier_receipts_tfm = np.zeros((effective_days, num_f, num_m), dtype=np.float64)
        closing_tfm = np.zeros((effective_days, num_f, num_m), dtype=np.float64)

        cursor = conn.execute(
            """
            SELECT day_index, facility_id, medicine_id,
                   demand_qty, fulfilled_demand_qty, unmet_demand_qty,
                   supplier_receipts_qty, closing_qty
            FROM daily_demand_inventory
            WHERE day_index < ?
            ORDER BY day_index ASC, facility_id ASC, medicine_id ASC
            """,
            (effective_days,),
        )
        for row in cursor:
            t = int(row["day_index"])
            fi = fac_idx[row["facility_id"]]
            mi = med_idx[row["medicine_id"]]
            demand_tfm[t, fi, mi] = float(row["demand_qty"])
            fulfilled_tfm[t, fi, mi] = float(row["fulfilled_demand_qty"])
            unmet_tfm[t, fi, mi] = float(row["unmet_demand_qty"])
            supplier_receipts_tfm[t, fi, mi] = float(row["supplier_receipts_qty"])
            closing_tfm[t, fi, mi] = float(row["closing_qty"])

    # Deterministic zone & category encodings
    zones = sorted({f["zone"] for f in facilities})
    zone_codes = {z: i for i, z in enumerate(zones)}
    categories = sorted({m["category"] for m in medicines})
    cat_codes = {c: i for i, c in enumerate(categories)}

    static_fm = np.zeros((num_f, num_m, 16), dtype=np.float64)
    vital_mask_fm = np.zeros((num_f, num_m), dtype=bool)

    for fi, f in enumerate(facilities):
        ftype_code = float(FACILITY_TYPE_CODES.get(f["facility_type"], 9))
        z_code = float(zone_codes[f["zone"]])
        beds = float(f["bed_capacity"])
        tp = float(f["daily_patient_throughput"])
        scap = float(f["storage_capacity_units"])
        cold = float(f["cold_chain_capable"])

        for mi, m in enumerate(medicines):
            crit = float(CRITICALITY_LEVEL_SCORES.get(m["criticality_level"], 1))
            vital_mask_fm[fi, mi] = m["criticality_level"] == "vital"
            cat_c = float(cat_codes[m["category"]])
            form_c = float(DOSAGE_FORM_CODES.get(m["dosage_form"], 9))
            st_c = float(STORAGE_REQ_CODES.get(m["storage_requirement"], 0))
            shelf = float(m["shelf_life_days"])
            cost = float(m["simulated_unit_cost_inr"])

            sup = suppliers_by_id[m["primary_supplier_id"]]
            rel = float(sup["reliability_score"])
            eff_lt = 0.5 * float(m["base_lead_time_days"]) + 0.5 * float(sup["base_lead_time_days"])
            del_p = float(sup["delay_probability"])
            mean_del = float(sup["mean_delay_days"])

            static_fm[fi, mi, :] = (
                ftype_code,
                z_code,
                beds,
                tp,
                scap,
                cold,
                crit,
                cat_c,
                form_c,
                st_c,
                shelf,
                cost,
                rel,
                eff_lt,
                del_p,
                mean_del,
            )

    # Historical intermittency classification computed on initial prefix (strictly historical)
    # Zero fraction between 0.25 and < 1.0 marks intermittent series
    zero_frac = np.mean(demand_tfm == 0.0, axis=0)
    intermittent_mask_fm = (zero_frac >= 0.25) & (zero_frac < 1.0)

    start_d = date.fromisoformat(meta["start_date"])
    end_d = start_d + timedelta(days=effective_days - 1)

    return HistoricalSeriesPanel(
        start_date=start_d,
        end_date=end_d,
        num_days=effective_days,
        preset=str(meta["preset"]),
        seed=int(meta["seed"]),
        facility_ids=facility_ids,
        medicine_ids=medicine_ids,
        fac_idx=fac_idx,
        med_idx=med_idx,
        facilities=facilities,
        medicines=medicines,
        suppliers_by_id=suppliers_by_id,
        demand_tfm=demand_tfm,
        fulfilled_tfm=fulfilled_tfm,
        unmet_tfm=unmet_tfm,
        supplier_receipts_tfm=supplier_receipts_tfm,
        closing_tfm=closing_tfm,
        static_fm=static_fm,
        vital_mask_fm=vital_mask_fm,
        intermittent_mask_fm=intermittent_mask_fm,
    )


def build_origin_features(
    panel: HistoricalSeriesPanel,
    origin_t: int,
    *,
    pair_indices: tuple[np.ndarray, np.ndarray] | None = None,
) -> np.ndarray:
    """Compute leakage-safe origin features (N_pairs, 20) strictly using data at day_index <= origin_t.

    Returned columns (20):
      [0]  origin_demand
      [1]  lag_1_demand
      [2]  lag_7_demand
      [3]  lag_14_demand
      [4]  lag_28_demand
      [5]  rolling_mean_7
      [6]  rolling_mean_14
      [7]  rolling_mean_28
      [8]  rolling_std_7
      [9]  rolling_std_14
      [10] rolling_std_28
      [11] rolling_cv_14
      [12] demand_trend_7_28
      [13] nonzero_freq_28
      [14] days_since_last_demand
      [15] fulfilled_ratio_14
      [16] unmet_sum_14
      [17] receipts_count_28
      [18] days_since_last_receipt
      [19] history_days_available
    """
    if origin_t < 0 or origin_t >= panel.num_days:
        raise ValueError(f"origin_t={origin_t} out of range [0, {panel.num_days - 1}]")

    if pair_indices is None:
        dem = panel.demand_tfm[: origin_t + 1].reshape(origin_t + 1, -1)
        ful = panel.fulfilled_tfm[: origin_t + 1].reshape(origin_t + 1, -1)
        unm = panel.unmet_tfm[: origin_t + 1].reshape(origin_t + 1, -1)
        rec = panel.supplier_receipts_tfm[: origin_t + 1].reshape(origin_t + 1, -1)
    else:
        fi, mi = pair_indices
        dem = panel.demand_tfm[: origin_t + 1, fi, mi]
        ful = panel.fulfilled_tfm[: origin_t + 1, fi, mi]
        unm = panel.unmet_tfm[: origin_t + 1, fi, mi]
        rec = panel.supplier_receipts_tfm[: origin_t + 1, fi, mi]

    n_pairs = dem.shape[1]
    hist_len = origin_t + 1

    # Helper for causal lags with safe fallback to earliest available observation
    def causal_lag(lag: int) -> np.ndarray:
        idx = max(0, origin_t - lag)
        return dem[idx]

    origin_demand = dem[origin_t]
    lag_1 = causal_lag(1)
    lag_7 = causal_lag(7)
    lag_14 = causal_lag(14)
    lag_28 = causal_lag(28)

    w7 = dem[max(0, origin_t - 6) : origin_t + 1]
    w14 = dem[max(0, origin_t - 13) : origin_t + 1]
    w28 = dem[max(0, origin_t - 27) : origin_t + 1]

    mean_7 = np.mean(w7, axis=0)
    mean_14 = np.mean(w14, axis=0)
    mean_28 = np.mean(w28, axis=0)

    std_7 = np.std(w7, axis=0)
    std_14 = np.std(w14, axis=0)
    std_28 = np.std(w28, axis=0)
    cv_14 = std_14 / np.maximum(mean_14, 1e-6)
    trend_7_28 = mean_7 - mean_28

    nonzero_freq_28 = np.mean(w28 > 0.0, axis=0)

    # Days since last positive demand within causal 28-day window
    nz_mask = w28 > 0.0
    w28_len = w28.shape[0]
    days_since_dem = np.full(n_pairs, float(w28_len), dtype=np.float64)
    has_nz = np.any(nz_mask, axis=0)
    if np.any(has_nz):
        # Index from end (0 if today had demand)
        rev_idx = np.argmax(nz_mask[::-1, has_nz], axis=0)
        days_since_dem[has_nz] = rev_idx.astype(np.float64)

    ful_14 = ful[max(0, origin_t - 13) : origin_t + 1]
    unm_14 = unm[max(0, origin_t - 13) : origin_t + 1]
    sum_dem_14 = np.sum(w14, axis=0)
    fulfilled_ratio_14 = np.where(
        sum_dem_14 > 0.0,
        np.sum(ful_14, axis=0) / np.maximum(sum_dem_14, 1e-6),
        1.0,
    )
    unmet_sum_14 = np.sum(unm_14, axis=0)

    rec_w28 = rec[max(0, origin_t - 27) : origin_t + 1]
    receipts_count_28 = np.sum(rec_w28 > 0.0, axis=0)
    rec_nz = rec_w28 > 0.0
    days_since_rec = np.full(n_pairs, float(w28_len), dtype=np.float64)
    has_rec = np.any(rec_nz, axis=0)
    if np.any(has_rec):
        days_since_rec[has_rec] = np.argmax(rec_nz[::-1, has_rec], axis=0).astype(np.float64)

    hist_avail = np.full(n_pairs, float(hist_len), dtype=np.float64)

    return np.column_stack(
        [
            origin_demand,
            lag_1,
            lag_7,
            lag_14,
            lag_28,
            mean_7,
            mean_14,
            mean_28,
            std_7,
            std_14,
            std_28,
            cv_14,
            trend_7_28,
            nonzero_freq_28,
            days_since_dem,
            fulfilled_ratio_14,
            unmet_sum_14,
            receipts_count_28,
            days_since_rec,
            hist_avail,
        ]
    )


def assemble_horizon_features(
    panel: HistoricalSeriesPanel,
    origin_t: int,
    horizon_h: int,
    *,
    origin_feats: np.ndarray | None = None,
    pair_indices: tuple[np.ndarray, np.ndarray] | None = None,
) -> np.ndarray:
    """Assemble full 42-column feature matrix (N_pairs, 42) for (origin_t, horizon_h)."""
    if horizon_h < 1:
        raise ValueError("horizon_h must be >= 1")

    if origin_feats is None:
        origin_feats = build_origin_features(panel, origin_t, pair_indices=pair_indices)

    n_pairs = origin_feats.shape[0]
    if pair_indices is None:
        static_block = panel.static_fm.reshape(n_pairs, -1)
    else:
        fi, mi = pair_indices
        static_block = panel.static_fm[fi, mi, :]

    target_date = panel.start_date + timedelta(days=origin_t + horizon_h)
    dow = target_date.weekday()
    doy = target_date.timetuple().tm_yday - 1

    dow_angle = 2.0 * math.pi * (dow / 7.0)
    doy_angle = 2.0 * math.pi * (doy / 365.0)
    is_sunday = 1.0 if dow == 6 else 0.0

    cal_block = np.tile(
        np.array(
            [
                float(horizon_h),
                math.sin(dow_angle),
                math.cos(dow_angle),
                is_sunday,
                math.sin(doy_angle),
                math.cos(doy_angle),
            ],
            dtype=np.float64,
        ),
        (n_pairs, 1),
    )

    # Order matches FEATURE_NAMES exactly (6 + 19 + 16 + 1 = 42)
    return np.hstack(
        [
            cal_block,
            origin_feats[:, :19],
            static_block,
            origin_feats[:, 19:20],
        ]
    )


def build_supervised_dataset(
    panel: HistoricalSeriesPanel,
    origin_days: list[int] | np.ndarray,
    horizons: tuple[int, ...] | list[int],
) -> tuple[np.ndarray, np.ndarray]:
    """Construct leakage-safe supervised (X, y) across multiple origins and horizons."""
    x_chunks: list[np.ndarray] = []
    y_chunks: list[np.ndarray] = []

    for t in origin_days:
        t_int = int(t)
        origin_feats = build_origin_features(panel, t_int)
        for h in horizons:
            h_int = int(h)
            target_t = t_int + h_int
            if target_t >= panel.num_days:
                continue
            x_mat = assemble_horizon_features(panel, t_int, h_int, origin_feats=origin_feats)
            y_vec = panel.demand_tfm[target_t].reshape(-1)
            x_chunks.append(x_mat)
            y_chunks.append(y_vec)

    if not x_chunks:
        raise ValueError("No valid (origin, horizon) pairs within panel horizon.")

    return np.vstack(x_chunks), np.concatenate(y_chunks)
