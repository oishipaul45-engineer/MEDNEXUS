"""MEDNEXUS constrained supply intelligence."""

from datetime import date
import math

import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint

from app.db.connection import db_session
from app.modules.predictive_stockout.service import (
    get_cached_panel,
    get_active_bundle,
)
from app.modules.predictive_stockout.models import predict_pair_horizon


from app.core.computation_cache import ttl_cache

@ttl_cache(seconds=60, maxsize=32)
def analyze_medicine(medicine_id: str, horizon: int = 14):
    if not 7 <= horizon <= 30:
        raise ValueError("Horizon must be between 7 and 30 days.")

    panel = get_cached_panel()
    bundle = get_active_bundle()

    if bundle is None:
        raise RuntimeError("Train a forecasting model first.")

    if medicine_id not in panel.med_idx:
        raise ValueError("Unknown medicine.")

    origin = panel.end_date

    with db_session(read_only=True) as conn:
        medicine = dict(conn.execute(
            "SELECT * FROM medicines WHERE medicine_id = ?",
            (medicine_id,),
        ).fetchone())

        facilities = [
            dict(r) for r in conn.execute(
                "SELECT * FROM facilities ORDER BY facility_id"
            )
        ]

        batches = [
            dict(r) for r in conn.execute(
                """SELECT * FROM inventory_batches
                   WHERE medicine_id = ?
                   AND status = 'active'
                   AND storage_compatible = 1
                   AND available_qty > 0
                   AND expiry_date > ?
                   ORDER BY expiry_date, batch_id""",
                (medicine_id, origin.isoformat()),
            )
        ]

        routes = [
            dict(r) for r in conn.execute(
                """SELECT * FROM transportation_routes
                   WHERE is_available = 1"""
            )
        ]

        supplier = dict(conn.execute(
            "SELECT * FROM suppliers WHERE supplier_id = ?",
            (medicine["primary_supplier_id"],),
        ).fetchone())

        occupancy = {
            r["facility_id"]: int(r["qty"])
            for r in conn.execute(
                """SELECT facility_id,
                          SUM(available_qty + reserved_qty) AS qty
                   FROM inventory_batches
                   WHERE status = 'active'
                   GROUP BY facility_id"""
            )
        }

    profiles = {}
    expiry_alerts = []

    lead_time = max(1, math.ceil(
        0.5 * medicine["base_lead_time_days"]
        + 0.5 * supplier["base_lead_time_days"]
        + supplier["delay_probability"]
        * supplier["mean_delay_days"]
    ))

    criticality = medicine["criticality_level"]
    priority = {
        "vital": 3.0,
        "essential": 2.0,
        "necessary": 1.0,
    }[criticality]

    cold = medicine["storage_requirement"] == "refrigerated_2_8c"

    for facility in facilities:
        fid = facility["facility_id"]

        expected, lower, upper = predict_pair_horizon(
            panel=panel,
            bundle=bundle,
            facility_id=fid,
            medicine_id=medicine_id,
            horizon_days=horizon,
        )

        expected = np.maximum(0, np.asarray(expected))
        upper = np.maximum(expected, np.asarray(upper))

        local = [
            b.copy() for b in batches
            if b["facility_id"] == fid
        ]

        for b in local:
            b["remaining"] = int(b["available_qty"])
            b["expiry_day"] = (
                date.fromisoformat(b["expiry_date"]) - origin
            ).days

        stock = sum(b["remaining"] for b in local)

        durable_stock = sum(
            b["remaining"] for b in local
            if b["expiry_day"] > horizon
        )

        mean_daily = float(np.mean(expected))

        sigma = float(np.mean(
            np.maximum(0, upper - expected)
        )) / 1.28155

        safety_stock = math.ceil(
            priority * sigma * math.sqrt(lead_time)
        )

        protected_stock = (
            math.ceil(float(np.sum(upper))) + safety_stock
        )

        surplus = max(0, durable_stock - protected_stock)

        unmet = 0.0
        unmet_by_day = []
        expired = 0.0

        # Deterministic FEFO projection without new receipts.
        for day, demand in enumerate(expected, start=1):
            for b in local:
                if b["expiry_day"] <= day and b["remaining"] > 0:
                    waste = b["remaining"]
                    expired += waste

                    expiry_alerts.append({
                        "batch_id": b["batch_id"],
                        "facility_id": fid,
                        "expiry_date": b["expiry_date"],
                        "expected_unused_units": round(waste, 2),
                        "financial_exposure_inr": round(
                            waste * b["acquisition_cost_inr"], 2
                        ),
                    })

                    b["remaining"] = 0

            remaining_demand = float(demand)

            for b in local:
                take = min(b["remaining"], remaining_demand)
                b["remaining"] -= take
                remaining_demand -= take

                if remaining_demand <= 0:
                    break

            unmet += remaining_demand
            unmet_by_day.append(remaining_demand)

        profiles[fid] = {
            "facility_id": fid,
            "facility_name": facility["name"],
            "facility_type": facility["facility_type"],
            "available_units": stock,
            "expected_demand": round(float(np.sum(expected)), 3),
            "expected_daily_demand": round(mean_daily, 3),
            "expected_unmet_without_receipts": round(unmet, 3),
            "expected_expiry_units": round(expired, 3),
            "safety_stock": safety_stock,
            "protected_stock": protected_stock,
            "transferable_surplus": surplus,
            "lead_time_days": lead_time,
            "storage_headroom": max(
                0,
                facility["storage_capacity_units"]
                - occupancy.get(fid, 0)
            ),
            "cold_chain_capable": bool(
                facility["cold_chain_capable"]
            ),
            "unmet_by_day": unmet_by_day,
        }

    candidates = []

    for route in routes:
        src = route["origin_facility_id"]
        dst = route["destination_facility_id"]

        donor = profiles[src]
        recipient = profiles[dst]

        if donor["transferable_surplus"] <= 0:
            continue

        if cold and (
            not route["cold_chain_compatible"]
            or not recipient["cold_chain_capable"]
        ):
            continue

        arrival = max(
            1, math.ceil(route["travel_time_minutes"] / 1440)
        )

        if arrival > horizon:
            continue

        shortage = math.floor(sum(
            recipient["unmet_by_day"][arrival - 1:]
        ))

        if shortage <= 0:
            continue

        for b in batches:
            if b["facility_id"] != src:
                continue

            expiry_day = (
                date.fromisoformat(b["expiry_date"]) - origin
            ).days

            # Conservative policy: transfer only durable batches.
            if expiry_day <= horizon:
                continue

            capacity = min(
                int(b["available_qty"]),
                donor["transferable_surplus"],
                shortage,
                recipient["storage_headroom"],
                route["max_daily_capacity_units"],
            )

            if capacity <= 0:
                continue

            candidates.append({
                "batch_id": b["batch_id"],
                "route_id": route["route_id"],
                "source_facility_id": src,
                "destination_facility_id": dst,
                "capacity": capacity,
                "batch_available": int(b["available_qty"]),
                "route_capacity": route["max_daily_capacity_units"],
                "arrival_day": arrival,
                "expiry_date": b["expiry_date"],
                "unit_transport_cost": route["transport_cost_per_unit"],
                "fixed_dispatch_cost": route["fixed_dispatch_cost"],
            })

    transfers = []
    solver_status = "no_feasible_candidates"

    if candidates:
        n = len(candidates)

        route_ids = sorted({
            c["route_id"] for c in candidates
        })

        route_index = {
            rid: n + i for i, rid in enumerate(route_ids)
        }

        size = n + len(route_ids)

        objective = np.zeros(size)
        upper_bounds = np.ones(size)

        # Weighted shortage reduction versus transportation cost.
        unit_value = (
            medicine["simulated_unit_cost_inr"] * priority * 5
        )

        for i, c in enumerate(candidates):
            objective[i] = c["unit_transport_cost"] - unit_value
            upper_bounds[i] = c["capacity"]
            objective[route_index[c["route_id"]]] = (
                c["fixed_dispatch_cost"]
            )

        rows = []
        limits = []

        def add_constraint(indices, limit):
            row = np.zeros(size)
            row[indices] = 1
            rows.append(row)
            limits.append(limit)

        for fid, p in profiles.items():
            outgoing = [
                i for i, c in enumerate(candidates)
                if c["source_facility_id"] == fid
            ]

            incoming = [
                i for i, c in enumerate(candidates)
                if c["destination_facility_id"] == fid
            ]

            if outgoing:
                add_constraint(
                    outgoing, p["transferable_surplus"]
                )

            if incoming:
                add_constraint(incoming, min(
                    math.floor(
                        p["expected_unmet_without_receipts"]
                    ),
                    p["storage_headroom"],
                ))

                # Later arrivals cannot cover earlier unmet demand.
                for day in range(1, horizon + 1):
                    late = [
                        i for i in incoming
                        if candidates[i]["arrival_day"] >= day
                    ]
                    if late:
                        add_constraint(late, math.floor(sum(
                            p["unmet_by_day"][day - 1:]
                        )))

        for batch_id in {
            c["batch_id"] for c in candidates
        }:
            indices = [
                i for i, c in enumerate(candidates)
                if c["batch_id"] == batch_id
            ]

            add_constraint(
                indices,
                candidates[indices[0]]["batch_available"]
            )

        for rid in route_ids:
            indices = [
                i for i, c in enumerate(candidates)
                if c["route_id"] == rid
            ]

            cap = candidates[indices[0]]["route_capacity"]

            # Shared route capacity and fixed dispatch activation.
            row = np.zeros(size)
            row[indices] = 1
            row[route_index[rid]] = -cap
            rows.append(row)
            limits.append(0)

        result = milp(
            c=objective,
            integrality=np.ones(size),
            bounds=Bounds(np.zeros(size), upper_bounds),
            constraints=LinearConstraint(
                np.asarray(rows),
                -np.inf,
                np.asarray(limits),
            ),
            options={"time_limit": 15.0},
        )

        solver_status = str(result.message)

        if result.success and result.x is not None:
            charged_routes = set()

            for i, c in enumerate(candidates):
                quantity = int(round(result.x[i]))

                if quantity <= 0:
                    continue

                rid = c["route_id"]

                fixed = (
                    0 if rid in charged_routes
                    else c["fixed_dispatch_cost"]
                )

                charged_routes.add(rid)

                transfers.append({
                    **c,
                    "medicine_id": medicine_id,
                    "quantity": quantity,
                    "transport_cost_inr": round(
                        quantity * c["unit_transport_cost"] + fixed,
                        2
                    ),
                    "status": "proposed",
                    "reason": (
                        "Forecast shortage matched with protected "
                        "donor surplus and feasible transport."
                    ),
                })

    procurement = []

    for fid, p in profiles.items():
        incoming = sum(
            t["quantity"] for t in transfers
            if t["destination_facility_id"] == fid
        )

        outgoing = sum(
            t["quantity"] for t in transfers
            if t["source_facility_id"] == fid
        )

        usable_stock = max(
            0,
            p["available_units"]
            - p["expected_expiry_units"]
            + incoming - outgoing,
        )

        target = (
            p["expected_daily_demand"]
            * (lead_time + 7)
            + p["safety_stock"]
        )

        quantity = max(0, math.ceil(target - usable_stock))

        if quantity > 0:
            procurement.append({
                "facility_id": fid,
                "medicine_id": medicine_id,
                "supplier_id": supplier["supplier_id"],
                "recommended_order_units": quantity,
                "lead_time_days": lead_time,
                "supplier_reliability": supplier["reliability_score"],
                "estimated_cost_inr": round(
                    quantity
                    * medicine["simulated_unit_cost_inr"]
                    * supplier["unit_cost_multiplier"], 2
                ),
                "status": "proposed",
                "requires_urgent_review": (
                    p["expected_unmet_without_receipts"] > incoming
                ),
            })

    return {
        "medicine_id": medicine_id,
        "medicine_name": medicine["generic_name"],
        "forecast_origin": origin.isoformat(),
        "model": bundle.selected_model_name,
        "horizon_days": horizon,
        "is_simulated": True,
        "solver_status": solver_status,
        "facilities": list(profiles.values()),
        "transfers": transfers,
        "expiry_alerts": expiry_alerts,
        "procurement": procurement,
        "summary": {
            "proposed_transfer_units": sum(
                t["quantity"] for t in transfers
            ),
            "transport_cost_inr": round(sum(
                t["transport_cost_inr"] for t in transfers
            ), 2),
            "expected_expiry_units": round(sum(
                e["expected_unused_units"] for e in expiry_alerts
            ), 2),
            "recommended_procurement_units": sum(
                p["recommended_order_units"] for p in procurement
            ),
        },
        "limitations": [
            "Synthetic research prototype.",
            "Single-medicine optimization.",
            "No confirmed future purchase orders assumed.",
            "Expiry projection uses expected demand without new receipts.",
            "Only batches surviving the entire horizon are transferable.",
            "Independent proposals require joint capacity validation.",
            "Human approval required before any operational action.",
        ],
    }
