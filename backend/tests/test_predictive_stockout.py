"""Automated scientific, probabilistic, and API tests for MEDNEXUS Phase 3."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import shutil
import sqlite3

from fastapi import HTTPException
import numpy as np
import pytest

from app.api.routes.forecasting import (
    get_facility_shortage_risk,
    get_medicine_forecast,
    get_model_evaluation,
    get_model_status,
    get_network_shortage_risk,
    get_prediction_explanation,
    get_prediction_uncertainty,
    trigger_model_training,
)
from app.core.config import get_settings
from app.data_engine.simulation import generate_dataset
from app.main import create_application
from app.modules.predictive_stockout.features import (
    assemble_horizon_features,
    build_origin_features,
    load_historical_panel,
)
from app.modules.predictive_stockout.models import (
    predict_croston_sba,
    predict_pair_horizon,
    train_and_evaluate_models,
)
from app.modules.predictive_stockout.service import invalidate_runtime_caches
from app.modules.predictive_stockout.stockout import (
    run_monte_carlo_stockout,
    simulate_pair_stockout,
)
from app.schemas.forecasting import ModelTrainRequest


@pytest.fixture()
def isolated_phase3_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """Provide isolated SQLite DB and trained_models directory per test."""
    db_file = tmp_path / "p3_demo.db"
    models_dir = tmp_path / "trained_models"
    monkeypatch.setenv("SQLITE_DB_PATH", str(db_file))
    monkeypatch.setenv("MODELS_DIR", str(models_dir))
    get_settings.cache_clear()
    invalidate_runtime_caches()
    yield db_file, models_dir
    invalidate_runtime_caches()
    get_settings.cache_clear()


def test_temporal_leakage_and_missing_history_handling(tmp_path: Path) -> None:
    """Features at origin_t must be bit-identical if days > origin_t are deleted, and short history must not fail."""
    db_full = tmp_path / "full.db"
    db_trunc = tmp_path / "trunc.db"
    generate_dataset(preset="demo", seed=42, db_path=db_full, reset=True)
    shutil.copyfile(db_full, db_trunc)

    origin_t = 45
    with sqlite3.connect(str(db_trunc)) as conn:
        conn.execute("DELETE FROM daily_demand_inventory WHERE day_index > ?", (origin_t,))
        conn.execute("UPDATE dataset_metadata SET num_days = ? WHERE id = 1", (origin_t + 1,))
        conn.commit()

    panel_full = load_historical_panel(db_full)
    panel_trunc = load_historical_panel(db_trunc)

    f_full = build_origin_features(panel_full, origin_t)
    f_trunc = build_origin_features(panel_trunc, origin_t)
    np.testing.assert_array_equal(f_full, f_trunc)

    x_full = assemble_horizon_features(panel_full, origin_t, 7, origin_feats=f_full)
    x_trunc = assemble_horizon_features(panel_trunc, origin_t, 7, origin_feats=f_trunc)
    np.testing.assert_array_equal(x_full, x_trunc)

    # Short / sparse history (< 28 days, e.g., origin_t = 3) must succeed cleanly
    f_short = build_origin_features(panel_full, 3)
    assert f_short.shape == (2500, 20)
    assert np.all(np.isfinite(f_short))


def test_deterministic_training_and_no_fabricated_forecasts(isolated_phase3_env: tuple[Path, Path]) -> None:
    """Untrained state must refuse forecasts (HTTP 409); same seed must train identically."""
    db_file, models_dir = isolated_phase3_env
    generate_dataset(preset="demo", seed=42, db_path=db_file, reset=True)

    # Before training: status reports trained=False and endpoints raise 409 (no fabricated forecasts)
    st0 = get_model_status()
    assert st0.trained is False
    with pytest.raises(HTTPException) as exc_eval:
        get_model_evaluation()
    assert exc_eval.value.status_code == 409
    with pytest.raises(HTTPException) as exc_fc:
        get_medicine_forecast("FAC-HSP-01", "MED-001", horizon_days=14)
    assert exc_fc.value.status_code == 409

    # Train twice with identical seed=42 into separate dirs and verify exact reproducibility
    b1, _ = train_and_evaluate_models(db_path=db_file, models_dir=models_dir / "r1", mode="demo", seed=42)
    b2, _ = train_and_evaluate_models(db_path=db_file, models_dir=models_dir / "r2", mode="demo", seed=42)

    assert b1.selected_model_name == b2.selected_model_name
    assert b1.validation_report["models"] == b2.validation_report["models"]
    assert b1.test_report["models"] == b2.test_report["models"]
    assert b1.feature_importances == b2.feature_importances

    panel = load_historical_panel(db_file)
    p1, l1, u1 = predict_pair_horizon(panel, b1, "FAC-HSP-01", "MED-001", horizon_days=14)
    p2, l2, u2 = predict_pair_horizon(panel, b2, "FAC-HSP-01", "MED-001", horizon_days=14)
    np.testing.assert_allclose(p1, p2)
    np.testing.assert_allclose(l1, l2)
    np.testing.assert_allclose(u1, u2)


def test_stockout_conservation_expiry_reserved_and_zero_demand() -> None:
    """Verify projection conservation, expiry exclusion, reserved exclusion, and zero-demand handling."""
    origin = date(2025, 3, 31)
    horizon = 14
    expected = np.full(horizon, 10.0)
    lower = np.full(horizon, 8.0)
    upper = np.full(horizon, 12.0)

    # Case 1: Batch expires on day 3 -> cannot fulfill day 3+ demand -> stockout occurs!
    rng1 = np.random.Generator(np.random.PCG64(123))
    prob1, unmet1, s_date1, _, _, _, traj1 = run_monte_carlo_stockout(
        rng=rng1,
        batches_init=[(50, 3)],  # 50 units expiring on day 3
        expected=expected,
        lower=lower,
        upper=upper,
        horizon_days=horizon,
        origin_date=origin,
        eff_lead_time=10.0,
        lt_std=1.0,
        delay_prob=0.1,
        mean_delay=2.0,
        reliability=0.95,
        shelf_life_days=365,
        criticality_level="vital",
        n_simulations=200,
    )
    assert 0.0 <= prob1 <= 1.0
    assert prob1 > 0.8  # Expiry on day 3 forces stockout before 10-day lead time arrives
    assert unmet1 > 0.0
    assert s_date1 is not None
    # Day 3 should show expired units > 0
    assert traj1[2]["projected_expired_units_mean"] > 0.0

    # Inventory projection conservation across every day 1..horizon:
    # closing_mean[d] == opening_mean[d] + receipts_mean[d] - fulfilled_mean[d] - expired_mean[d]
    prev_closing = 50.0
    for pt in traj1:
        expected_closing = (
            prev_closing
            + pt["projected_receipts_mean"]
            - pt["projected_fulfilled_demand_mean"]
            - pt["projected_expired_units_mean"]
        )
        assert pt["projected_available_inventory_mean"] == pytest.approx(expected_closing, abs=1e-3)
        assert pt["projected_available_inventory_mean"] >= 0.0
        assert 0.0 <= pt["projected_available_inventory_p10"] <= pt["projected_available_inventory_p50"] <= pt["projected_available_inventory_p90"]
        assert 0.0 <= pt["lower_daily_demand"] <= pt["expected_daily_demand"] <= pt["upper_daily_demand"]
        prev_closing = pt["projected_available_inventory_mean"]

    # Case 2: Zero-demand medicine -> zero unmet demand and zero stockout probability
    rng2 = np.random.Generator(np.random.PCG64(123))
    zeros = np.zeros(horizon)
    prob_z, unmet_z, s_date_z, _, _, _, traj_z = run_monte_carlo_stockout(
        rng=rng2,
        batches_init=[],
        expected=zeros,
        lower=zeros,
        upper=zeros,
        horizon_days=horizon,
        origin_date=origin,
        eff_lead_time=5.0,
        lt_std=1.0,
        delay_prob=0.1,
        mean_delay=2.0,
        reliability=0.95,
        shelf_life_days=365,
        criticality_level="necessary",
        n_simulations=100,
    )
    assert prob_z == 0.0
    assert unmet_z == 0.0
    assert s_date_z is None
    assert all(pt["expected_daily_demand"] == 0.0 for pt in traj_z)


def test_reserved_stock_excluded_from_fulfillment_and_intermittent_baseline(
    isolated_phase3_env: tuple[Path, Path],
) -> None:
    """Verify reserved stock is never treated as available, and Croston-SBA handles intermittent/zero demand."""
    db_file, models_dir = isolated_phase3_env
    generate_dataset(preset="demo", seed=42, db_path=db_file, reset=True)
    bundle, _ = train_and_evaluate_models(db_path=db_file, models_dir=models_dir, mode="demo", seed=42)
    panel = load_historical_panel(db_file)

    # Croston-SBA must return finite non-negative numbers on all 2,500 pairs (including zero & intermittent)
    croston = predict_croston_sba(panel, panel.num_days - 1)
    assert croston.shape == (2500,)
    assert np.all(np.isfinite(croston))
    assert np.all(croston >= 0.0)

    # Zero-demand cold-chain incompatible pair: FAC-CHC-06 (cold_chain_capable=0) + MED-049 (Insulin Regular, 2-8C)
    sim_zero = simulate_pair_stockout(
        panel=panel,
        bundle=bundle,
        facility_id="FAC-CHC-06",
        medicine_id="MED-049",
        horizon_days=14,
        db_path=db_file,
        n_simulations=100,
    )
    assert sim_zero.total_expected_demand == 0.0
    assert sim_zero.probability_of_stockout == 0.0

    # Force a test pair to have 0 available_qty and 500 reserved_qty in SQLite -> stockout prob must remain high!
    with sqlite3.connect(str(db_file)) as conn:
        conn.execute(
            "UPDATE inventory_batches SET available_qty = 0, reserved_qty = 500 "
            "WHERE facility_id = 'FAC-HSP-01' AND medicine_id = 'MED-025' AND status = 'active'"
        )
        conn.commit()

    sim_res = simulate_pair_stockout(
        panel=panel,
        bundle=bundle,
        facility_id="FAC-HSP-01",
        medicine_id="MED-025",
        horizon_days=14,
        db_path=db_file,
        n_simulations=150,
    )
    assert sim_res.current_available_inventory == 0
    assert sim_res.current_reserved_inventory >= 500
    assert sim_res.probability_of_stockout > 0.5


def test_phase3_api_routes_end_to_end(isolated_phase3_env: tuple[Path, Path]) -> None:
    """Verify all Phase 3 FastAPI routes, OpenAPI registration, explainability, and configurable risk weights."""
    db_file, _ = isolated_phase3_env
    generate_dataset(preset="demo", seed=42, db_path=db_file, reset=True)

    app = create_application()
    paths = set(app.openapi()["paths"].keys())
    expected_p3 = {
        "/api/v1/models/status",
        "/api/v1/models/train",
        "/api/v1/models/jobs/{job_id}",
        "/api/v1/models/evaluation",
        "/api/v1/forecasts/medicine/{facility_id}/{medicine_id}",
        "/api/v1/forecasts/uncertainty/{facility_id}/{medicine_id}",
        "/api/v1/forecasts/explain/{facility_id}/{medicine_id}",
        "/api/v1/risk/facility/{facility_id}",
        "/api/v1/risk/network",
    }
    assert expected_p3.issubset(paths)

    # Synchronous call in test (background=False) to verify training + artifact creation
    job = trigger_model_training(ModelTrainRequest(mode="demo", seed=42, background=False))
    assert job.status == "completed"
    assert job.selected_model_name is not None

    st = get_model_status()
    assert st.trained is True
    assert st.feature_count == 42

    ev = get_model_evaluation()
    assert ev.trained is True
    assert set(ev.validation_report["models"].keys()) == {
        "seasonal_naive",
        "croston_sba",
        "random_forest",
        "hist_gradient_boosting",
        "quantile_median_q50",
    }

    for horizon in (7, 14, 30):
        fc = get_medicine_forecast("FAC-HSP-01", "MED-001", horizon_days=horizon)
        assert len(fc.daily_trajectory) == horizon
        assert 0.0 <= fc.probability_of_stockout <= 1.0
        assert fc.total_expected_demand >= 0.0

    unc = get_prediction_uncertainty("FAC-HSP-01", "MED-001", horizon_days=14)
    assert len(unc.daily_uncertainty) == 14
    assert all(u.interval_width >= 0.0 for u in unc.daily_uncertainty)

    exp = get_prediction_explanation("FAC-HSP-01", "MED-001", horizon_days=14)
    assert len(exp.predictive_associations) >= 2
    assert len(exp.causal_mechanisms) >= 2
    assert len(exp.evidence["top_model_feature_importances"]) > 0

    fac_risk = get_facility_shortage_risk(
        "FAC-HSP-01",
        horizon_days=14,
        criticality_level=None,
        risk_tier=None,
        w_stockout_probability=0.5,
        w_criticality=0.2,
        w_expected_unmet_demand=0.1,
        w_time_to_shortage=0.1,
        w_replenishment_delay=0.1,
        limit=10,
        offset=0,
    )
    assert fac_risk.total == 100
    assert len(fac_risk.items) == 10
    assert fac_risk.normalized_weights["stockout_probability"] == pytest.approx(0.5, abs=1e-4)

    net_risk = get_network_shortage_risk(
        horizon_days=14,
        facility_type="hospital",
        zone=None,
        criticality_level="vital",
        risk_tier=None,
        min_stockout_probability=None,
        w_stockout_probability=0.32,
        w_criticality=0.24,
        w_expected_unmet_demand=0.20,
        w_time_to_shortage=0.14,
        w_replenishment_delay=0.10,
        limit=20,
        offset=0,
    )
    assert net_risk.total > 0
    assert all(item.facility_type == "hospital" and item.criticality_level == "vital" for item in net_risk.items)
