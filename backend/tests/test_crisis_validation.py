"""Regression tests for adaptive crisis input validation."""

import pytest

from app.modules.supply_intelligence.crisis import optimize_crisis


@pytest.mark.parametrize("horizon", [0, 6, 31, 100])
def test_invalid_crisis_horizon(horizon):
    with pytest.raises(ValueError):
        optimize_crisis("MED-001", horizon=horizon)


@pytest.mark.parametrize(
    "surge",
    [0, 0.5, 3.1, float("nan"), float("inf"), -float("inf")],
)
def test_invalid_demand_multiplier(surge):
    with pytest.raises(ValueError):
        optimize_crisis("MED-001", surge=surge)

@pytest.mark.parametrize("budget", [0, 1000, 50000])
def test_crisis_budget_constraints(budget):
    result = optimize_crisis("MED-001", budget=budget)

    assert result["procurement_cost"] >= 0
    assert result["procurement_cost"] <= budget
    assert result["remaining_budget"] >= 0
    assert result["procurement_cost"] + result["remaining_budget"] == pytest.approx(budget)

    if budget == 0:
        assert result["procurement_cost"] == 0


def test_facility_disruption():
    result = optimize_crisis(
        "MED-001",
        failed_facility="FAC-HSP-01",
    )

    assert result["failed_facility"] == "FAC-HSP-01"
    assert result["blocked_route_count"] > 0
    assert len(result["directly_connected_facilities"]) > 0


@pytest.mark.parametrize("surge", [1, 2, 3])
def test_crisis_scenario_consistency(surge):
    result = optimize_crisis("MED-001", surge=surge)

    assert result["is_simulated"] is True
    assert result["baseline"] >= 0
    assert result["intervention"] >= 0
    assert len(result["days"]) == 14

    assert result["avoided"] == pytest.approx(
        result["baseline"] - result["intervention"]
    )

    assert sum(d["baseline"] for d in result["days"]) == pytest.approx(result["baseline"])
    assert sum(d["intervention"] for d in result["days"]) == pytest.approx(result["intervention"])

    assert result["limitations"]


def test_crisis_zero_budget_no_purchases():
    result = optimize_crisis("MED-001", budget=0)
    assert result["purchases"] == []
    assert result["remaining_budget"] == 0

