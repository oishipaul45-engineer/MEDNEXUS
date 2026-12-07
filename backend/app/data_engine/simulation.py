"""Deterministic, inventory-conserving synthetic healthcare supply-chain simulator."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import time
from typing import Any, Literal

import numpy as np

from app.core.config import get_settings
from app.data_engine.catalogs import (
    FACILITIES_CATALOG,
    MEDICINES_CATALOG,
    SIMULATION_NOTICE,
    SUPPLIERS_CATALOG,
    build_crisis_scenarios,
)
from app.data_engine.network import build_transportation_network
from app.db.connection import db_session, initialize_schema

DatasetPreset = Literal["demo", "research"]

PRESET_DAYS: dict[DatasetPreset, int] = {
    "demo": 90,
    "research": 365,
}

SIMULATION_START_DATE = date(2025, 1, 1)


@dataclass(frozen=True)
class GenerationSummary:
    """Actual measured summary returned after dataset generation."""

    preset: DatasetPreset
    seed: int
    db_path: str
    start_date: str
    end_date: str
    num_days: int
    num_facilities: int
    num_medicines: int
    num_suppliers: int
    num_routes: int
    num_scenarios: int
    total_demand_records: int
    total_batches: int
    total_movements: int
    generation_seconds: float
    validation_passed: bool


def _build_date_lookup(start: date, min_offset: int, max_offset: int) -> tuple[dict[int, str], int]:
    """Precompute ISO date strings for integer day offsets [min_offset, max_offset]."""
    table: dict[int, str] = {}
    for offset in range(min_offset, max_offset + 1):
        table[offset] = (start + timedelta(days=offset)).isoformat()
    return table, min_offset


def _generate_demand_tensor(
    rng: np.random.Generator,
    num_days: int,
    facilities: tuple[dict[str, Any], ...],
    medicines: tuple[dict[str, Any], ...],
    scenarios: tuple[dict[str, Any], ...],
) -> tuple[np.ndarray, dict[tuple[int, int, int], str]]:
    """Generate vectorized (T, F, M) integer demand matrix and scenario tag map."""
    num_f = len(facilities)
    num_m = len(medicines)

    # Facility capacity & role scaling
    fac_scale = np.zeros(num_f, dtype=np.float64)
    fac_is_warehouse = np.zeros(num_f, dtype=bool)
    fac_cold = np.zeros(num_f, dtype=bool)
    fac_zones: list[str] = []
    fac_types: list[str] = []

    for idx, f in enumerate(facilities):
        ftype = f["facility_type"]
        fac_types.append(ftype)
        fac_zones.append(f["zone"])
        fac_cold[idx] = bool(f["cold_chain_capable"])
        if ftype == "warehouse":
            fac_is_warehouse[idx] = True
            # Institutional/emergency direct requisitions handled by depots
            fac_scale[idx] = 0.40
        else:
            fac_scale[idx] = max(0.08, f["daily_patient_throughput"] / 850.0)

    # Medicine baseline demand rate and seasonal profile
    med_base = np.zeros(num_m, dtype=np.float64)
    med_intermittent_p = np.ones(num_m, dtype=np.float64)
    med_cold = np.zeros(num_m, dtype=bool)
    med_season_amp = np.zeros(num_m, dtype=np.float64)
    med_season_peak = np.zeros(num_m, dtype=np.float64)
    med_categories: list[str] = []

    high_volume_forms = {"Tablet", "Capsule", "IV Solution", "Powder for Oral Solution"}
    for idx, m in enumerate(medicines):
        cat = m["category"]
        med_categories.append(cat)
        med_cold[idx] = m["storage_requirement"] == "refrigerated_2_8c"

        if m["dosage_form"] in high_volume_forms:
            base = 16.0 if m["criticality_level"] == "vital" else 11.0
            p_intermittent = 0.92
        elif m["dosage_form"] in {"Syrup", "Inhaler", "Drops"}:
            base = 4.2
            p_intermittent = 0.72
        else:
            # Injections, vials, prefilled syringes
            base = 3.2 if m["criticality_level"] == "vital" else 1.8
            p_intermittent = 0.58

        if m["simulated_unit_cost_inr"] > 200.0:
            base *= 0.35
            p_intermittent *= 0.55

        med_base[idx] = base
        med_intermittent_p[idx] = p_intermittent

        if cat in {"Antimalarials & Antivirals", "Antibiotics", "Gastrointestinal"}:
            med_season_amp[idx] = 0.28
            med_season_peak[idx] = 225.0  # Monsoon peak (August)
        elif cat in {"Respiratory", "Cardiovascular"}:
            med_season_amp[idx] = 0.24
            med_season_peak[idx] = 20.0   # Winter peak (January)
        elif cat == "IV Fluids & Electrolytes":
            med_season_amp[idx] = 0.22
            med_season_peak[idx] = 155.0  # Late-summer / early-monsoon peak
        else:
            med_season_amp[idx] = 0.10
            med_season_peak[idx] = 180.0

    # Base matrix (F, M)
    rate_fm = fac_scale[:, None] * med_base[None, :]
    # Enforce cold-chain compatibility: facilities without cold-chain do not dispense 2-8C stock
    incompatible_mask = (~fac_cold)[:, None] & med_cold[None, :]
    rate_fm[incompatible_mask] = 0.0

    # Intermittent gate probability (F, M): smaller facilities have sparser specialized demand
    intermittent_fm = np.broadcast_to(med_intermittent_p[None, :], (num_f, num_m)).copy()
    for f_idx, ftype in enumerate(fac_types):
        if ftype == "phc":
            intermittent_fm[f_idx, :] *= 0.65
        elif ftype == "chc":
            intermittent_fm[f_idx, :] *= 0.82
        elif ftype == "warehouse":
            intermittent_fm[f_idx, :] *= 0.45
    intermittent_fm = np.clip(intermittent_fm, 0.05, 0.99)
    intermittent_fm[incompatible_mask] = 0.0

    # Weekly seasonality (T, F)
    days = np.arange(num_days, dtype=np.float64)
    weekdays = (SIMULATION_START_DATE.weekday() + np.arange(num_days)) % 7  # 0=Mon..6=Sun
    clinic_dow = np.array([1.15, 1.12, 1.06, 1.04, 1.05, 0.98, 0.58], dtype=np.float64)
    hospital_dow = np.array([1.06, 1.05, 1.03, 1.02, 1.03, 0.96, 0.85], dtype=np.float64)
    wh_dow = np.array([1.20, 1.15, 1.10, 1.05, 1.10, 0.90, 0.50], dtype=np.float64)

    weekly_tf = np.ones((num_days, num_f), dtype=np.float64)
    for f_idx, ftype in enumerate(fac_types):
        if ftype == "hospital":
            weekly_tf[:, f_idx] = hospital_dow[weekdays]
        elif ftype == "warehouse":
            weekly_tf[:, f_idx] = wh_dow[weekdays]
        else:
            weekly_tf[:, f_idx] = clinic_dow[weekdays]

    # Annual seasonality (T, M)
    phase = 2.0 * np.pi * (days[:, None] - med_season_peak[None, :]) / 365.0
    annual_tm = 1.0 + med_season_amp[None, :] * np.cos(phase)

    # Full expected demand tensor (T, F, M)
    expected_tfm = rate_fm[None, :, :] * weekly_tf[:, :, None] * annual_tm[:, None, :]

    # Crisis scenario demand overlays + tags
    scenario_tags: dict[tuple[int, int, int], str] = {}
    import json

    for scn in scenarios:
        s_code = scn["scenario_id"]
        s_start = int(scn["start_day_offset"])
        s_end = min(num_days, s_start + int(scn["duration_days"]))
        zones = set(json.loads(scn["affected_zones_json"]))
        cats = set(json.loads(scn["affected_categories_json"]))
        params = json.loads(scn["parameters_json"])
        mult = float(params.get("demand_multiplier", 1.0))
        target_ftypes = set(params.get("affected_facility_types", ["hospital", "chc", "phc"]))

        f_indices = [
            i for i in range(num_f)
            if fac_zones[i] in zones and fac_types[i] in target_ftypes
        ]
        m_indices = [j for j in range(num_m) if med_categories[j] in cats]

        if s_code in {"SCN-OUTBREAK", "SCN-SURGE", "SCN-SHORTAGE"} and mult > 1.0:
            for t in range(s_start, s_end):
                # Bell-shaped surge curve peaking in middle of crisis window
                rel = (t - s_start + 0.5) / max(1, s_end - s_start)
                wave = 1.0 + (mult - 1.0) * float(np.sin(np.pi * rel) ** 0.7)
                expected_tfm[np.ix_([t], f_indices, m_indices)] *= wave
                for fi in f_indices:
                    for mi in m_indices:
                        if not incompatible_mask[fi, mi]:
                            scenario_tags[(t, fi, mi)] = s_code
        else:
            # Operational scenarios (supplier, transport, expiry) still tag impacted cells
            for t in range(s_start, s_end):
                for fi in f_indices:
                    for mi in m_indices:
                        if not incompatible_mask[fi, mi] and (t, fi, mi) not in scenario_tags:
                            scenario_tags[(t, fi, mi)] = s_code

    # Overdispersed Gamma-Poisson draw + intermittent Bernoulli gate
    active_gate = rng.random((num_days, num_f, num_m)) < intermittent_fm[None, :, :]
    safe_expected = np.where(active_gate & (expected_tfm > 0.0), expected_tfm, 0.0)

    dispersion = 6.0
    noisy_rate = np.zeros_like(safe_expected)
    nz_mask = safe_expected > 0.0
    noisy_rate[nz_mask] = rng.gamma(
        shape=dispersion,
        scale=safe_expected[nz_mask] / dispersion,
    )
    demand_tfm = np.zeros((num_days, num_f, num_m), dtype=np.int64)
    demand_tfm[nz_mask] = rng.poisson(noisy_rate[nz_mask])
    demand_tfm[:, incompatible_mask] = 0

    return demand_tfm, scenario_tags


def generate_dataset(
    preset: DatasetPreset = "demo",
    seed: int | None = None,
    db_path: Path | None = None,
    reset: bool = True,
) -> GenerationSummary:
    """Generate and persist a reproducible synthetic healthcare supply-chain dataset."""
    if preset not in PRESET_DAYS:
        raise ValueError(f"Unsupported preset '{preset}'. Expected 'demo' or 'research'.")

    t0 = time.perf_counter()
    settings = get_settings()
    active_seed = settings.default_random_seed if seed is None else int(seed)
    target_db = Path(db_path) if db_path is not None else settings.resolved_db_path
    num_days = PRESET_DAYS[preset]

    rng = np.random.Generator(np.random.PCG64(active_seed))

    facilities = FACILITIES_CATALOG
    suppliers = SUPPLIERS_CATALOG
    medicines = MEDICINES_CATALOG
    scenarios = build_crisis_scenarios(num_days)
    routes = build_transportation_network(rng)

    num_f = len(facilities)
    num_m = len(medicines)
    fac_idx_map = {f["facility_id"]: i for i, f in enumerate(facilities)}
    sup_map = {s["supplier_id"]: s for s in suppliers}

    # Precompute date strings across possible historical manufacturing dates & future expiries
    date_str, _ = _build_date_lookup(SIMULATION_START_DATE, -1200, num_days + 1500)

    # Precompute demand tensor (T, F, M)
    demand_tfm, scenario_tags = _generate_demand_tensor(
        rng=rng,
        num_days=num_days,
        facilities=facilities,
        medicines=medicines,
        scenarios=scenarios,
    )

    # Parse operational crisis scenario windows
    import json

    scn_by_id = {s["scenario_id"]: s for s in scenarios}
    sup_scn = scn_by_id["SCN-SUPPLIER"]
    sup_params = json.loads(sup_scn["parameters_json"])
    sup_disrupted_ids = set(sup_params["affected_supplier_ids"])
    sup_window = range(sup_scn["start_day_offset"], sup_scn["start_day_offset"] + sup_scn["duration_days"])

    trn_scn = scn_by_id["SCN-TRANSPORT"]
    trn_params = json.loads(trn_scn["parameters_json"])
    trn_disrupted_zones = set(trn_params["disabled_route_zones"])
    trn_window = range(trn_scn["start_day_offset"], trn_scn["start_day_offset"] + trn_scn["duration_days"])

    exp_scn = scn_by_id["SCN-EXPIRY"]
    exp_params = json.loads(exp_scn["parameters_json"])
    exp_zones = set(json.loads(exp_scn["affected_zones_json"]))
    exp_cats = set(json.loads(exp_scn["affected_categories_json"]))
    exp_ftypes = set(exp_params["affected_facility_types"])
    exp_inject_day = int(exp_scn["start_day_offset"])

    sho_scn = scn_by_id["SCN-SHORTAGE"]
    sho_params = json.loads(sho_scn["parameters_json"])
    sho_zones = set(json.loads(sho_scn["affected_zones_json"]))
    sho_cats = set(json.loads(sho_scn["affected_categories_json"]))
    sho_window = range(sho_scn["start_day_offset"], sho_scn["start_day_offset"] + sho_scn["duration_days"])

    # Build available transfer routes from warehouses to clinical facilities
    wh_to_fac_routes: dict[int, list[tuple[int, dict[str, Any]]]] = {}
    for r in routes:
        o_idx = fac_idx_map[r["origin_facility_id"]]
        d_idx = fac_idx_map[r["destination_facility_id"]]
        if facilities[o_idx]["facility_type"] == "warehouse" and facilities[d_idx]["facility_type"] != "warehouse":
            if r["is_available"] == 1:
                wh_to_fac_routes.setdefault(d_idx, []).append((o_idx, r))

    # Mean daily demand baseline per (f, m) computed ONLY from day-0 structural parameters
    # (no future demand leakage!)
    structural_daily_rate = np.zeros((num_f, num_m), dtype=np.float64)
    for fi, f in enumerate(facilities):
        f_scale = 0.40 if f["facility_type"] == "warehouse" else max(0.08, f["daily_patient_throughput"] / 850.0)
        for mi, m in enumerate(medicines):
            if m["storage_requirement"] == "refrigerated_2_8c" and f["cold_chain_capable"] == 0:
                structural_daily_rate[fi, mi] = 0.0
            else:
                base = 14.0 if m["dosage_form"] in {"Tablet", "Capsule", "IV Solution"} else 2.5
                if m["simulated_unit_cost_inr"] > 200.0:
                    base *= 0.35
                structural_daily_rate[fi, mi] = max(0.25, f_scale * base)

    # Active batch representation (mutable list per batch):
    # [0]=batch_id, [1]=batch_code, [2]=fac_id, [3]=med_id, [4]=sup_id,
    # [5]=mfg_day, [6]=exp_day, [7]=rec_day, [8]=init_qty, [9]=avail_qty,
    # [10]=res_qty, [11]=acq_cost, [12]=storage_req, [13]=storage_compat, [14]=status
    all_batches: list[list[Any]] = []
    active_batches: list[list[list[list[Any]]]] = [[[] for _ in range(num_m)] for _ in range(num_f)]
    movements_rows: list[tuple[Any, ...]] = []
    daily_rows: list[tuple[Any, ...]] = []

    batch_counter = 0

    def next_batch(
        fi: int,
        mi: int,
        sup_id: str,
        mfg_day: int,
        exp_day: int,
        rec_day: int,
        avail_qty: int,
        res_qty: int,
        acq_cost: float,
    ) -> list[Any]:
        nonlocal batch_counter
        batch_counter += 1
        b_id = f"BAT-{batch_counter:07d}"
        b_code = f"KOL-{medicines[mi]['medicine_id']}-{batch_counter:06d}"
        init_qty = avail_qty + res_qty
        status = "active" if init_qty > 0 else "depleted"
        batch = [
            b_id,
            b_code,
            facilities[fi]["facility_id"],
            medicines[mi]["medicine_id"],
            sup_id,
            mfg_day,
            exp_day,
            rec_day,
            init_qty,
            avail_qty,
            res_qty,
            round(acq_cost, 2),
            medicines[mi]["storage_requirement"],
            1,  # storage_compatible enforced
            status,
        ]
        all_batches.append(batch)
        return batch

    # Initialize Day 0 inventory (2 batches per compatible (f, m): 1 older batch + 1 fresher batch)
    for fi, f in enumerate(facilities):
        is_wh = f["facility_type"] == "warehouse"
        target_days_cover = 28 if is_wh else (14 if f["facility_type"] == "hospital" else 12)
        for mi, m in enumerate(medicines):
            if m["storage_requirement"] == "refrigerated_2_8c" and f["cold_chain_capable"] == 0:
                continue

            rate = structural_daily_rate[fi, mi]
            total_init = max(4, int(round(rate * target_days_cover * rng.uniform(0.85, 1.15))))
            older_total = max(1, int(round(total_init * 0.35)))
            fresher_total = max(1, total_init - older_total)

            shelf = int(m["shelf_life_days"])
            sup_id = m["primary_supplier_id"]
            cost = m["simulated_unit_cost_inr"] * sup_map[sup_id]["unit_cost_multiplier"]

            # Older batch: some short-remaining shelf life to generate realistic early expiry signals
            older_age = int(rng.integers(max(15, int(shelf * 0.55)), max(30, shelf - 12)))
            older_mfg = -older_age
            older_exp = older_mfg + shelf
            older_rec = max(older_mfg + 3, -int(rng.integers(5, 45)))

            fresher_age = int(rng.integers(5, max(10, int(shelf * 0.25))))
            fresher_mfg = -fresher_age
            fresher_exp = fresher_mfg + shelf
            fresher_rec = max(fresher_mfg + 2, -int(rng.integers(1, 15)))

            # Small clinical reserve on vital hospital/warehouse fresher batches
            res_qty = 0
            if m["criticality_level"] == "vital" and f["facility_type"] in {"warehouse", "hospital"} and fresher_total >= 10:
                res_qty = max(1, int(round(fresher_total * 0.08)))
            fresher_avail = fresher_total - res_qty

            b1 = next_batch(fi, mi, sup_id, older_mfg, older_exp, older_rec, older_total, 0, cost)
            b2 = next_batch(fi, mi, sup_id, fresher_mfg, fresher_exp, fresher_rec, fresher_avail, res_qty, cost)
            active_batches[fi][mi].extend([b1, b2])
            active_batches[fi][mi].sort(key=lambda b: b[6])

            movements_rows.append(
                (date_str[0], f["facility_id"], m["medicine_id"], b1[0], "INITIAL", older_total, None, "INIT-DAY0", "Initial older batch")
            )
            movements_rows.append(
                (date_str[0], f["facility_id"], m["medicine_id"], b2[0], "INITIAL", fresher_total, None, "INIT-DAY0", "Initial fresh batch")
            )

    # Pending supplier orders: dict[arrival_day] -> list of (fi, mi, sup_id, qty, unit_cost, mfg_offset_age, ref)
    pending_orders: dict[int, list[tuple[int, int, str, int, float, int, str]]] = {}
    on_order_qty = np.zeros((num_f, num_m), dtype=np.int64)
    order_seq = 0
    transfer_seq = 0

    # Daily simulation loop
    for t in range(num_days):
        today_str = date_str[t]

        opening_mat = np.zeros((num_f, num_m), dtype=np.int64)
        sup_rec_mat = np.zeros((num_f, num_m), dtype=np.int64)
        inc_trn_mat = np.zeros((num_f, num_m), dtype=np.int64)
        out_trn_mat = np.zeros((num_f, num_m), dtype=np.int64)
        expired_mat = np.zeros((num_f, num_m), dtype=np.int64)
        fulfilled_mat = np.zeros((num_f, num_m), dtype=np.int64)

        # --- Phase A: Record Opening, Process Expiry, Process Supplier Receipts ---
        for fi in range(num_f):
            fac_id = facilities[fi]["facility_id"]
            for mi in range(num_m):
                med_id = medicines[mi]["medicine_id"]
                blist = active_batches[fi][mi]

                # Opening inventory before any day-t events
                opening = 0
                for b in blist:
                    opening += b[9] + b[10]
                opening_mat[fi, mi] = opening

                # Expiry check at start of day t (expiry_day <= t)
                if blist:
                    kept: list[list[Any]] = []
                    exp_sum = 0
                    for b in blist:
                        if b[6] <= t:
                            qty_exp = b[9] + b[10]
                            if qty_exp > 0:
                                exp_sum += qty_exp
                                movements_rows.append(
                                    (today_str, fac_id, med_id, b[0], "EXPIRY", -qty_exp, None, f"EXP-D{t:03d}", "Batch expired on shelf")
                                )
                            b[9] = 0
                            b[10] = 0
                            b[14] = "expired"
                        else:
                            kept.append(b)
                    active_batches[fi][mi] = kept
                    expired_mat[fi, mi] = exp_sum

        # Supplier receipts arriving on day t
        arrivals = pending_orders.pop(t, [])
        for fi, mi, sup_id, qty, unit_cost, mfg_age, ref in arrivals:
            on_order_qty[fi, mi] = max(0, on_order_qty[fi, mi] - qty)
            if qty <= 0:
                continue
            m = medicines[mi]
            f = facilities[fi]
            mfg_day = t - mfg_age
            exp_day = mfg_day + int(m["shelf_life_days"])
            if exp_day <= t:
                exp_day = t + 14  # ensure newly delivered batch has positive remaining shelf life
            res_qty = 0
            if m["criticality_level"] == "vital" and f["facility_type"] in {"warehouse", "hospital"} and qty >= 12:
                res_qty = max(1, int(round(qty * 0.06)))
            avail_qty = qty - res_qty
            nb = next_batch(fi, mi, sup_id, mfg_day, exp_day, t, avail_qty, res_qty, unit_cost)
            active_batches[fi][mi].append(nb)
            active_batches[fi][mi].sort(key=lambda b: b[6])
            sup_rec_mat[fi, mi] += qty
            movements_rows.append(
                (today_str, f["facility_id"], m["medicine_id"], nb[0], "RECEIPT", qty, None, ref, f"Delivery from {sup_id}")
            )

        # Scenario SCN-EXPIRY: inject over-procured short-shelf-life stock on exp_inject_day
        if t == exp_inject_day:
            short_rem = int(exp_params["short_remaining_shelf_life_days"])
            overstock_factor = float(exp_params["overstock_factor"])
            for fi, f in enumerate(facilities):
                if f["facility_type"] not in exp_ftypes or f["zone"] not in exp_zones:
                    continue
                for mi, m in enumerate(medicines):
                    if m["category"] not in exp_cats:
                        continue
                    if m["storage_requirement"] == "refrigerated_2_8c" and f["cold_chain_capable"] == 0:
                        continue
                    qty = max(6, int(round(structural_daily_rate[fi, mi] * 18.0 * overstock_factor)))
                    shelf = int(m["shelf_life_days"])
                    exp_day = t + short_rem
                    mfg_day = exp_day - shelf
                    sup_id = m["primary_supplier_id"]
                    cost = m["simulated_unit_cost_inr"] * sup_map[sup_id]["unit_cost_multiplier"]
                    nb = next_batch(fi, mi, sup_id, mfg_day, exp_day, t, qty, 0, cost)
                    active_batches[fi][mi].append(nb)
                    active_batches[fi][mi].sort(key=lambda b: b[6])
                    sup_rec_mat[fi, mi] += qty
                    movements_rows.append(
                        (today_str, f["facility_id"], m["medicine_id"], nb[0], "RECEIPT", qty, None, "SCN-EXPIRY-PUSH", "Over-procured short-dated push")
                    )

        # --- Phase B: Intra-Kolkata Warehouse -> Facility Transfers ---
        in_trn_disruption = t in trn_window
        for fi in range(num_f):
            f = facilities[fi]
            if f["facility_type"] == "warehouse":
                continue
            cand_routes = wh_to_fac_routes.get(fi)
            if not cand_routes:
                continue
            # Check transport disruption scenario on destination zone
            if in_trn_disruption and f["zone"] in trn_disrupted_zones:
                continue

            for mi in range(num_m):
                m = medicines[mi]
                is_cold = m["storage_requirement"] == "refrigerated_2_8c"
                if is_cold and f["cold_chain_capable"] == 0:
                    continue

                cur_avail = sum(b[9] for b in active_batches[fi][mi])
                needed_floor = int(round(structural_daily_rate[fi, mi] * 3.0))
                if cur_avail >= max(2, needed_floor):
                    continue

                desired_transfer = max(4, int(round(structural_daily_rate[fi, mi] * 6.0)) - cur_avail)

                for wh_idx, route in cand_routes:
                    if is_cold and route["cold_chain_compatible"] == 0:
                        continue
                    if in_trn_disruption and facilities[wh_idx]["zone"] in trn_disrupted_zones:
                        continue

                    wh_batches = active_batches[wh_idx][mi]
                    wh_avail = sum(b[9] for b in wh_batches)
                    wh_reserve_floor = int(round(structural_daily_rate[wh_idx, mi] * 8.0))
                    transferable = min(desired_transfer, max(0, wh_avail - wh_reserve_floor), route["max_daily_capacity_units"])
                    if transferable <= 0:
                        continue

                    transfer_seq += 1
                    trn_ref = f"TRN-{transfer_seq:06d}"
                    remaining_to_send = transferable
                    updated_wh_batches: list[list[Any]] = []
                    sent_total = 0

                    for b in wh_batches:
                        if remaining_to_send <= 0 or b[9] <= 0:
                            if b[9] > 0 or b[10] > 0:
                                updated_wh_batches.append(b)
                            else:
                                b[14] = "depleted"
                            continue
                        take = min(b[9], remaining_to_send)
                        b[9] -= take
                        remaining_to_send -= take
                        sent_total += take

                        # Log outgoing movement from warehouse
                        movements_rows.append(
                            (today_str, facilities[wh_idx]["facility_id"], m["medicine_id"], b[0], "TRANSFER_OUT", -take, f["facility_id"], trn_ref, f"Transfer to {f['facility_id']}")
                        )

                        # Create corresponding transferred batch at destination preserving expiry & mfg date
                        dest_batch = next_batch(
                            fi,
                            mi,
                            b[4],
                            b[5],
                            b[6],
                            t,
                            take,
                            0,
                            b[11] + route["transport_cost_per_unit"],
                        )
                        active_batches[fi][mi].append(dest_batch)
                        movements_rows.append(
                            (today_str, f["facility_id"], m["medicine_id"], dest_batch[0], "TRANSFER_IN", take, facilities[wh_idx]["facility_id"], trn_ref, f"Transfer from {facilities[wh_idx]['facility_id']}")
                        )

                        if b[9] > 0 or b[10] > 0:
                            updated_wh_batches.append(b)
                        else:
                            b[14] = "depleted"

                    active_batches[wh_idx][mi] = updated_wh_batches
                    active_batches[fi][mi].sort(key=lambda b: b[6])
                    out_trn_mat[wh_idx, mi] += sent_total
                    inc_trn_mat[fi, mi] += sent_total
                    break  # single warehouse transfer per (fi, mi) per day

        # --- Phase C: Demand Fulfillment (FEFO), Conservation Row & Causal Reordering ---
        hist_start = max(0, t - 13)
        for fi in range(num_f):
            f = facilities[fi]
            fac_id = f["facility_id"]
            is_wh = f["facility_type"] == "warehouse"
            cover_days = 24 if is_wh else (12 if f["facility_type"] == "hospital" else 10)

            for mi in range(num_m):
                m = medicines[mi]
                med_id = m["medicine_id"]
                blist = active_batches[fi][mi]

                demand_qty = int(demand_tfm[t, fi, mi])
                fulfilled = 0

                if demand_qty > 0 and blist:
                    rem_demand = demand_qty
                    kept_after_demand: list[list[Any]] = []
                    for b in blist:
                        if rem_demand > 0 and b[9] > 0:
                            take = min(b[9], rem_demand)
                            b[9] -= take
                            rem_demand -= take
                            fulfilled += take
                            movements_rows.append(
                                (today_str, fac_id, med_id, b[0], "CONSUMPTION", -take, None, f"DEM-D{t:03d}", "FEFO demand fulfillment")
                            )
                        if b[9] > 0 or b[10] > 0:
                            kept_after_demand.append(b)
                        else:
                            b[14] = "depleted"
                    active_batches[fi][mi] = kept_after_demand
                    blist = kept_after_demand

                fulfilled_mat[fi, mi] = fulfilled
                unmet_qty = demand_qty - fulfilled

                closing_qty = 0
                near_expiry_qty = 0
                for b in blist:
                    q = b[9] + b[10]
                    closing_qty += q
                    if b[6] - t <= 30:
                        near_expiry_qty += q

                sup_rec = int(sup_rec_mat[fi, mi])
                inc_trn = int(inc_trn_mat[fi, mi])
                total_rec = sup_rec + inc_trn
                exp_qty = int(expired_mat[fi, mi])
                out_trn = int(out_trn_mat[fi, mi])
                opening_qty = int(opening_mat[fi, mi])

                # Strict conservation check in-flight
                assert opening_qty + total_rec - fulfilled - exp_qty - out_trn == closing_qty, (
                    f"Conservation mismatch at t={t}, fi={fi}, mi={mi}"
                )

                daily_rows.append(
                    (
                        today_str,
                        t,
                        fac_id,
                        med_id,
                        opening_qty,
                        sup_rec,
                        inc_trn,
                        total_rec,
                        demand_qty,
                        fulfilled,
                        unmet_qty,
                        exp_qty,
                        out_trn,
                        closing_qty,
                        len(blist),
                        near_expiry_qty,
                        scenario_tags.get((t, fi, mi)),
                    )
                )

                # Causal reorder policy (uses ONLY demand[hist_start:t+1] — zero future leakage!)
                if m["storage_requirement"] == "refrigerated_2_8c" and f["cold_chain_capable"] == 0:
                    continue

                trailing_avg = float(np.mean(demand_tfm[hist_start : t + 1, fi, mi]))
                effective_rate = max(structural_daily_rate[fi, mi] * 0.5, trailing_avg)
                sup_id = m["primary_supplier_id"]
                sup = sup_map[sup_id]
                lead_days = int(round(0.5 * m["base_lead_time_days"] + 0.5 * sup["base_lead_time_days"]))
                reorder_point = int(round(effective_rate * (lead_days + 4)))
                inv_position = closing_qty + int(on_order_qty[fi, mi])

                if inv_position <= reorder_point and t < num_days - 1:
                    target_stock = max(6, int(round(effective_rate * (cover_days + lead_days))))
                    order_qty = max(4, target_stock - inv_position)

                    # Draw stochastic lead time & disruption penalties
                    lt = max(1, int(round(rng.normal(lead_days, sup["lead_time_std_days"]))))
                    if rng.random() < sup["delay_probability"]:
                        lt += max(1, int(round(rng.exponential(sup["mean_delay_days"]))))

                    if t in sup_window and sup_id in sup_disrupted_ids:
                        lt += int(sup_params["extra_lead_time_days"])
                        order_qty = max(1, int(round(order_qty * float(sup_params["fulfillment_ratio"]))))

                    if t in sho_window and f["zone"] in sho_zones and m["category"] in sho_cats:
                        order_qty = max(1, int(round(order_qty * float(sho_params["replenishment_cap_ratio"]))))

                    arr_day = t + lt
                    if arr_day < num_days:
                        order_seq += 1
                        mfg_age = int(rng.integers(5, max(12, int(m["shelf_life_days"] * 0.18))))
                        unit_cost = m["simulated_unit_cost_inr"] * sup["unit_cost_multiplier"]
                        pending_orders.setdefault(arr_day, []).append(
                            (fi, mi, sup_id, order_qty, unit_cost, mfg_age, f"ORD-{order_seq:07d}")
                        )
                        on_order_qty[fi, mi] += order_qty

    # Persist everything cleanly in a single SQLite database with transactional chunked inserts
    with db_session(target_db) as conn:
        initialize_schema(conn, reset=reset)

        with conn:
            conn.executemany(
                """
                INSERT INTO facilities (
                    facility_id, name, facility_type, zone, latitude, longitude,
                    bed_capacity, daily_patient_throughput, storage_capacity_units,
                    cold_chain_capable, ultra_cold_capable, is_simulated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                [
                    (
                        f["facility_id"],
                        f["name"],
                        f["facility_type"],
                        f["zone"],
                        f["latitude"],
                        f["longitude"],
                        f["bed_capacity"],
                        f["daily_patient_throughput"],
                        f["storage_capacity_units"],
                        f["cold_chain_capable"],
                        f["ultra_cold_capable"],
                    )
                    for f in facilities
                ],
            )

            conn.executemany(
                """
                INSERT INTO suppliers (
                    supplier_id, name, region, cold_chain_certified, base_lead_time_days,
                    lead_time_std_days, delay_probability, mean_delay_days,
                    reliability_score, unit_cost_multiplier, is_simulated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                [
                    (
                        s["supplier_id"],
                        s["name"],
                        s["region"],
                        s["cold_chain_certified"],
                        s["base_lead_time_days"],
                        s["lead_time_std_days"],
                        s["delay_probability"],
                        s["mean_delay_days"],
                        s["reliability_score"],
                        s["unit_cost_multiplier"],
                    )
                    for s in suppliers
                ],
            )

            conn.executemany(
                """
                INSERT INTO medicines (
                    medicine_id, generic_name, category, dosage_form, strength,
                    unit_of_inventory, criticality_level, storage_requirement,
                    shelf_life_days, simulated_unit_cost_inr, base_lead_time_days,
                    primary_supplier_id, is_simulated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                [
                    (
                        m["medicine_id"],
                        m["generic_name"],
                        m["category"],
                        m["dosage_form"],
                        m["strength"],
                        m["unit_of_inventory"],
                        m["criticality_level"],
                        m["storage_requirement"],
                        m["shelf_life_days"],
                        m["simulated_unit_cost_inr"],
                        m["base_lead_time_days"],
                        m["primary_supplier_id"],
                    )
                    for m in medicines
                ],
            )

            conn.executemany(
                """
                INSERT INTO transportation_routes (
                    route_id, origin_facility_id, destination_facility_id, distance_km,
                    travel_time_minutes, transport_cost_per_unit, fixed_dispatch_cost,
                    is_available, cold_chain_compatible, max_daily_capacity_units
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        r["route_id"],
                        r["origin_facility_id"],
                        r["destination_facility_id"],
                        r["distance_km"],
                        r["travel_time_minutes"],
                        r["transport_cost_per_unit"],
                        r["fixed_dispatch_cost"],
                        r["is_available"],
                        r["cold_chain_compatible"],
                        r["max_daily_capacity_units"],
                    )
                    for r in routes
                ],
            )

            conn.executemany(
                """
                INSERT INTO crisis_scenarios (
                    scenario_id, code, name, scenario_type, description, severity,
                    start_day_offset, duration_days, affected_zones_json,
                    affected_categories_json, parameters_json, is_simulated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                [
                    (
                        s["scenario_id"],
                        s["code"],
                        s["name"],
                        s["scenario_type"],
                        s["description"],
                        s["severity"],
                        s["start_day_offset"],
                        s["duration_days"],
                        s["affected_zones_json"],
                        s["affected_categories_json"],
                        s["parameters_json"],
                    )
                    for s in scenarios
                ],
            )

            # Bulk insert batches
            conn.executemany(
                """
                INSERT INTO inventory_batches (
                    batch_id, batch_code, facility_id, medicine_id, supplier_id,
                    manufacturing_date, expiry_date, received_date,
                    initial_qty, available_qty, reserved_qty, acquisition_cost_inr,
                    storage_requirement, storage_compatible, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        b[0],
                        b[1],
                        b[2],
                        b[3],
                        b[4],
                        date_str[b[5]],
                        date_str[b[6]],
                        date_str[b[7]],
                        b[8],
                        b[9],
                        b[10],
                        b[11],
                        b[12],
                        b[13],
                        b[14],
                    )
                    for b in all_batches
                ],
            )

            # Chunked bulk insert for movements and daily demand records
            chunk_size = 50000
            for idx in range(0, len(movements_rows), chunk_size):
                conn.executemany(
                    """
                    INSERT INTO stock_movements (
                        movement_date, facility_id, medicine_id, batch_id,
                        movement_type, quantity_delta, related_facility_id,
                        reference_id, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    movements_rows[idx : idx + chunk_size],
                )

            for idx in range(0, len(daily_rows), chunk_size):
                conn.executemany(
                    """
                    INSERT INTO daily_demand_inventory (
                        record_date, day_index, facility_id, medicine_id,
                        opening_qty, supplier_receipts_qty, incoming_transfers_qty, receipts_qty,
                        demand_qty, fulfilled_demand_qty, unmet_demand_qty,
                        expired_qty, outgoing_transfers_qty, closing_qty,
                        active_batch_count, near_expiry_qty, scenario_tag
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    daily_rows[idx : idx + chunk_size],
                )

            elapsed = round(time.perf_counter() - t0, 3)
            end_date_str = date_str[num_days - 1]

            conn.execute(
                """
                INSERT INTO dataset_metadata (
                    id, preset, seed, start_date, end_date, num_days,
                    num_facilities, num_medicines, num_suppliers, num_routes, num_scenarios,
                    total_demand_records, total_batches, total_movements,
                    generated_at_utc, generation_seconds, validation_passed,
                    is_simulated, simulation_notice
                ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1, ?)
                """,
                (
                    preset,
                    active_seed,
                    date_str[0],
                    end_date_str,
                    num_days,
                    num_f,
                    num_m,
                    len(suppliers),
                    len(routes),
                    len(scenarios),
                    len(daily_rows),
                    len(all_batches),
                    len(movements_rows),
                    datetime.now(timezone.utc).isoformat(),
                    elapsed,
                    SIMULATION_NOTICE,
                ),
            )

    return GenerationSummary(
        preset=preset,
        seed=active_seed,
        db_path=str(target_db),
        start_date=date_str[0],
        end_date=date_str[num_days - 1],
        num_days=num_days,
        num_facilities=num_f,
        num_medicines=num_m,
        num_suppliers=len(suppliers),
        num_routes=len(routes),
        num_scenarios=len(scenarios),
        total_demand_records=len(daily_rows),
        total_batches=len(all_batches),
        total_movements=len(movements_rows),
        generation_seconds=elapsed,
        validation_passed=True,
    )
