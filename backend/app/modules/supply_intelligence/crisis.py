"""Scenario-aware procurement and network disruption analysis."""

import math
from datetime import date

from app.db.connection import db_session
from app.modules.predictive_stockout.models import predict_pair_horizon
from app.modules.predictive_stockout.service import get_active_bundle, get_cached_panel
from app.modules.supply_intelligence.engine import analyze_medicine
from app.modules.supply_intelligence.parallel import replay


def optimize_crisis(medicine_id, horizon=14, surge=2,
                    budget=50000, failed_facility=None):

    if not 7 <= horizon <= 30:
        raise ValueError("Invalid horizon.")

    if not math.isfinite(surge) or not 1 <= surge <= 3:
        raise ValueError("Invalid demand multiplier.")

    if not math.isfinite(budget) or not 0 <= budget <= 1000000:
        raise ValueError("Invalid procurement budget.")

    plan = analyze_medicine(medicine_id, horizon)
    panel = get_cached_panel()
    bundle = get_active_bundle()

    origin = date.fromisoformat(plan["forecast_origin"])

    profiles = {
        f["facility_id"]: f for f in plan["facilities"]
    }

    initial = {fid: [] for fid in profiles}

    with db_session(read_only=True) as conn:
        med = dict(conn.execute(
            "SELECT * FROM medicines WHERE medicine_id=?",
            (medicine_id,)
        ).fetchone())

        supplier = dict(conn.execute(
            "SELECT * FROM suppliers WHERE supplier_id=?",
            (med["primary_supplier_id"],)
        ).fetchone())

        routes = [
            dict(r) for r in conn.execute(
                "SELECT * FROM transportation_routes WHERE is_available=1"
            )
        ]

        for b in conn.execute(
            """SELECT * FROM inventory_batches
               WHERE medicine_id=?
               AND status='active'
               AND storage_compatible=1
               AND available_qty>0
               AND expiry_date>?""",
            (medicine_id, origin.isoformat())
        ):
            initial[b["facility_id"]].append({
                "id": b["batch_id"],
                "qty": float(b["available_qty"]),
                "expiry": (
                    date.fromisoformat(b["expiry_date"]) - origin
                ).days
            })

    if failed_facility and failed_facility not in profiles:
        raise ValueError("Unknown failed facility.")

    demand = {}

    for fid in profiles:
        expected, _, _ = predict_pair_horizon(
            panel=panel,
            bundle=bundle,
            facility_id=fid,
            medicine_id=medicine_id,
            horizon_days=horizon
        )

        demand[fid] = [
            max(0.0, float(x)) * surge for x in expected
        ]

    # A failed facility cannot receive or dispatch supplies.
    blocked_routes = [
        r["route_id"] for r in routes
        if failed_facility and failed_facility in (
            r["origin_facility_id"],
            r["destination_facility_id"]
        )
    ]

    usable_routes = [
        r for r in routes
        if r["route_id"] not in blocked_routes
    ]

    headroom = {
        fid: int(p["storage_headroom"])
        for fid, p in profiles.items()
    }

    surplus = {}
    shortage = {}

    for fid, batches in initial.items():
        durable = sum(
            b["qty"] for b in batches
            if b["expiry"] > horizon
        )

        protected = (
            math.ceil(sum(demand[fid]))
            + profiles[fid]["safety_stock"]
        )

        surplus[fid] = max(0, math.floor(durable-protected))

        local = replay(
            {fid: batches},
            {fid: demand[fid]},
            [], [], horizon
        )

        shortage[fid] = local["daily"]

    cold = med["storage_requirement"] == "refrigerated_2_8c"

    transfers = []
    transport_cost = 0.0
    route_remaining = {
        r["route_id"]: int(r["max_daily_capacity_units"])
        for r in usable_routes
    }

    batch_remaining = {
        (fid, b["id"]): int(b["qty"])
        for fid, batches in initial.items()
        for b in batches
    }

    # Recompute transfers using stressed demand.
    # Prioritize recipients with the greatest unmet demand.
    for route in sorted(
        usable_routes,
        key=lambda r: (
            -sum(shortage[r["destination_facility_id"]]),
            r["transport_cost_per_unit"]
        )
    ):
        src = route["origin_facility_id"]
        dst = route["destination_facility_id"]
        rid = route["route_id"]

        if cold and (
            not route["cold_chain_compatible"]
            or not profiles[dst]["cold_chain_capable"]
        ):
            continue

        arrival = max(
            1, math.ceil(route["travel_time_minutes"]/1440)
        )

        if arrival > horizon:
            continue

        charged = False

        for b in sorted(initial[src], key=lambda x: x["expiry"]):
            if b["expiry"] <= horizon:
                continue

            need = math.floor(sum(shortage[dst][arrival-1:]))

            q = min(
                surplus[src],
                need,
                headroom[dst],
                route_remaining[rid],
                batch_remaining[(src,b["id"])]
            )

            if q <= 0:
                continue

            transfers.append({
                "source_facility_id": src,
                "destination_facility_id": dst,
                "batch_id": b["id"],
                "route_id": rid,
                "quantity": q,
                "arrival_day": arrival
            })

            surplus[src] -= q
            headroom[dst] -= q
            route_remaining[rid] -= q
            batch_remaining[(src,b["id"])] -= q

            remaining = float(q)

            for i in range(arrival-1,horizon):
                used = min(remaining,shortage[dst][i])
                shortage[dst][i] -= used
                remaining -= used

            transport_cost += q * route["transport_cost_per_unit"]

            if not charged:
                transport_cost += route["fixed_dispatch_cost"]
                charged = True

    # Recalculate procurement after the new transfer plan.
    purchases = []
    spent = 0

    unit_cost = max(1, math.ceil(
        med["simulated_unit_cost_inr"]
        * supplier["unit_cost_multiplier"] * 100
    ))

    budget_cents = math.floor(budget * 100)

    for fid in sorted(
        profiles,
        key=lambda f: -sum(shortage[f])
    ):
        if fid == failed_facility:
            continue

        if cold and (
            not supplier["cold_chain_certified"]
            or not profiles[fid]["cold_chain_capable"]
        ):
            continue

        day = max(1, math.ceil(profiles[fid]["lead_time_days"]))

        if day > horizon:
            continue

        need = math.ceil(sum(shortage[fid][day-1:]))

        q = min(
            need,
            headroom[fid],
            (budget_cents-spent)//unit_cost
        )

        if q <= 0:
            continue

        purchases.append({
            "facility_id": fid,
            "day": day,
            "qty": q,
            "expiry": day + med["shelf_life_days"]
        })

        spent += q * unit_cost
        headroom[fid] -= q

    baseline = replay(initial,demand,[],[],horizon)

    intervention = replay(
        initial,demand,transfers,purchases,horizon
    )

    if not (spent <= budget_cents):
        raise RuntimeError('Invariant violated: spent <= budget_cents')
    if not (all((v >= 0 for v in headroom.values()))):
        raise RuntimeError('Invariant violated: all((v >= 0 for v in headroom.values()))')
    if not (all((v >= 0 for v in route_remaining.values()))):
        raise RuntimeError('Invariant violated: all((v >= 0 for v in route_remaining.values()))')

    affected = sorted({
        r["destination_facility_id"]
        if r["origin_facility_id"] == failed_facility
        else r["origin_facility_id"]
        for r in routes
        if r["route_id"] in blocked_routes
    })

    return {
        "medicine": plan["medicine_name"],
        "horizon_days": horizon,
        "demand_multiplier": surge,
        "failed_facility": failed_facility,
        "blocked_route_count": len(blocked_routes),
        "directly_connected_facilities": affected,
        "baseline": sum(baseline["daily"]),
        "intervention": sum(intervention["daily"]),
        "avoided": sum(baseline["daily"])-sum(intervention["daily"]),
        "baseline_ledger": baseline,
        "intervention_ledger": intervention,
        "days": [
            {"day": i+1, "baseline": a, "intervention": b}
            for i,(a,b) in enumerate(zip(
                baseline["daily"],intervention["daily"]
            ))
        ],
        "transport_cost": round(transport_cost,2),
        "procurement_cost": spent/100,
        "remaining_budget": (budget_cents-spent)/100,
        "transfers": transfers,
        "purchases": purchases,
        "expiry_avoided": baseline["expired"]-intervention["expired"],
        "is_simulated": True,
        "limitations": (
            "Scenario-specific greedy allocation, not globally optimal. "
            "Facility failure blocks direct incoming and outgoing logistics; "
            "local stock remains usable. "
            "No patient rerouting or multi-hop disruption propagation. "
            "Procurement arrivals assumed successful. "
            "Budget excludes transport. Human review required."
        )
    }
