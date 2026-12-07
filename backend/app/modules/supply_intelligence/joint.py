"""Conservative shared-capacity allocation of independent medicine proposals."""
from collections import defaultdict
import math
from app.db.connection import db_session
from app.modules.supply_intelligence.engine import analyze_medicine


def allocate_sequential(ids, horizon, budget):
    ids = list(dict.fromkeys(ids))
    if not 1 <= len(ids) <= 10 or not math.isfinite(budget) or budget < 0:
        raise ValueError('Select 1 to 10 medicines and a finite nonnegative budget.')
    with db_session(read_only=True) as conn:
        meds = {r['medicine_id']: dict(r) for r in conn.execute('SELECT * FROM medicines')}
        routes = {r['route_id']: int(r['max_daily_capacity_units']) for r in conn.execute('SELECT * FROM transportation_routes WHERE is_available=1')}
        suppliers = {r['supplier_id']: dict(r) for r in conn.execute('SELECT * FROM suppliers')}
    if any(m not in meds for m in ids):
        raise ValueError('Unknown medicine.')
    priority = {'vital': 0, 'essential': 1, 'necessary': 2}
    ids.sort(key=lambda m: (priority[meds[m]['criticality_level']], m))
    headroom = {}
    spent = 0.0
    transfers, orders, deferred = [], [], []
    for mid in ids:
        plan = analyze_medicine(mid, horizon)
        for f in plan['facilities']:
            headroom.setdefault(f['facility_id'], int(f['storage_headroom']))
        cold = meds[mid]['storage_requirement'] == 'refrigerated_2_8c'
        facilities = {f['facility_id']: f for f in plan['facilities']}
        for t in plan['transfers']:
            dst, rid = t['destination_facility_id'], t['route_id']
            q = int(t['quantity'])
            if q <= routes.get(rid, 0) and q <= headroom[dst]:
                routes[rid] -= q
                headroom[dst] -= q
                transfers.append(t)
            else:
                deferred.append({'medicine_id': mid, 'kind': 'transfer', 'quantity': q, 'reason': 'Shared route or storage capacity'})
        for p in sorted(plan['procurement'], key=lambda p: (not p['requires_urgent_review'], p['facility_id'])):
            fid = p['facility_id']
            q = int(p['recommended_order_units'])
            cost = float(p['estimated_cost_inr'])
            if cold and (not suppliers[p['supplier_id']]['cold_chain_certified'] or not facilities[fid]['cold_chain_capable']):
                reason = 'Cold-chain compatibility'
            elif q > headroom[fid]:
                reason = 'Shared storage capacity'
            elif spent + cost > budget:
                reason = 'Procurement budget'
            else:
                headroom[fid] -= q
                spent += cost
                orders.append(p)
                continue
            deferred.append({'medicine_id': mid, 'kind': 'procurement', 'quantity': q, 'reason': reason})
    return {'medicine_ids': ids, 'horizon_days': horizon, 'budget_inr': budget, 'procurement_cost_inr': round(spent, 2), 'transfers': transfers, 'procurement': orders, 'deferred': deferred, 'remaining_storage': headroom, 'remaining_route_capacity': routes, 'is_simulated': True, 'limitations': 'Priority-ordered conservative allocation, not a globally optimal joint MILP. Whole proposals accepted or deferred; no reoptimization or freed storage credited. Procurement budget excludes transport. Human review required.'}


def allocate(ids, horizon, budget):
    """Simultaneously allocate independent feasible supply proposals."""
    import numpy as np
    from scipy.optimize import milp, Bounds, LinearConstraint
    from scipy.sparse import lil_matrix

    ids = list(dict.fromkeys(ids))

    if not 1 <= len(ids) <= 10:
        raise ValueError("Select 1 to 10 medicines.")

    if not math.isfinite(budget) or budget < 0:
        raise ValueError("Budget must be finite and nonnegative.")

    if not 7 <= horizon <= 30:
        raise ValueError("Horizon must be between 7 and 30 days.")

    with db_session(read_only=True) as conn:
        meds = {
            r["medicine_id"]: dict(r)
            for r in conn.execute("SELECT * FROM medicines")
        }
        suppliers = {
            r["supplier_id"]: dict(r)
            for r in conn.execute("SELECT * FROM suppliers")
        }
        routes = {
            r["route_id"]: dict(r)
            for r in conn.execute(
                "SELECT * FROM transportation_routes WHERE is_available=1"
            )
        }

    if any(mid not in meds for mid in ids):
        raise ValueError("Unknown medicine.")

    weights = {"vital": 3, "essential": 2, "necessary": 1}
    headroom = {}
    candidates = []
    deferred = []

    for mid in ids:
        plan = analyze_medicine(mid, horizon)
        med = meds[mid]
        priority = weights[med["criticality_level"]]
        cold = med["storage_requirement"] == "refrigerated_2_8c"

        facilities = {
            f["facility_id"]: f for f in plan["facilities"]
        }

        for fid, f in facilities.items():
            headroom[fid] = min(
                headroom.get(fid, int(f["storage_headroom"])),
                int(f["storage_headroom"])
            )

        for t in plan["transfers"]:
            q = int(t["quantity"])
            if q <= 0:
                continue

            rid = t["route_id"]
            dst = t["destination_facility_id"]

            if rid not in routes:
                continue

            if cold and (
                not routes[rid]["cold_chain_compatible"]
                or not facilities[dst]["cold_chain_capable"]
            ):
                continue

            candidates.append({
                "kind": "transfer",
                "medicine_id": mid,
                "facility": dst,
                "route": rid,
                "cap": q,
                "cost": 0,
                "weight": priority * 2,
                "original": t,
            })

        for order in plan["procurement"]:
            q = int(order["recommended_order_units"])
            fid = order["facility_id"]

            if q <= 0:
                continue

            supplier = suppliers[order["supplier_id"]]

            if cold and (
                not supplier["cold_chain_certified"]
                or not facilities[fid]["cold_chain_capable"]
            ):
                deferred.append({
                    "medicine_id": mid,
                    "kind": "procurement",
                    "quantity": q,
                    "reason": "Cold-chain compatibility",
                })
                continue

            unit_cost = float(order["estimated_cost_inr"]) / q

            cost_cents = math.ceil(unit_cost * 100)

            candidates.append({
                "kind": "procurement",
                "medicine_id": mid,
                "facility": fid,
                "route": None,
                "cap": q,
                "cost": cost_cents,
                "weight": priority * (
                    1.5 if order["requires_urgent_review"] else 1
                ),
                "original": order,
            })

    remaining_routes = {
        rid: int(r["max_daily_capacity_units"])
        for rid, r in routes.items()
    }

    n = len(candidates)
    quantities = np.zeros(n, dtype=int)
    status = "No feasible proposals"

    if n:
        constraints = []

        for fid, cap in headroom.items():
            terms = {
                i: 1 for i, c in enumerate(candidates)
                if c["facility"] == fid
            }
            if terms:
                constraints.append((terms, cap))

        for rid, cap in remaining_routes.items():
            terms = {
                i: 1 for i, c in enumerate(candidates)
                if c["route"] == rid
            }
            if terms:
                constraints.append((terms, cap))

        budget_cents = math.floor(budget * 100)

        constraints.append((
            {i: c["cost"] for i, c in enumerate(candidates)},
            budget_cents
        ))

        matrix = lil_matrix((len(constraints), n))
        limits = []

        for row, (terms, cap) in enumerate(constraints):
            for col, coefficient in terms.items():
                matrix[row, col] = coefficient
            limits.append(cap)

        upper = np.array(
            [c["cap"] for c in candidates], dtype=float
        )

        objective = -np.array(
            [c["weight"] for c in candidates], dtype=float
        )

        result = milp(
            c=objective,
            integrality=np.ones(n),
            bounds=Bounds(np.zeros(n), upper),
            constraints=LinearConstraint(
                matrix.tocsr(),
                -np.inf,
                np.array(limits)
            ),
            options={"time_limit": 12.0}
        )

        status = str(result.message)

        if result.x is None:
            fallback = allocate_sequential(ids, horizon, budget)
            fallback["solver_status"] = "Sequential fallback: " + status
            return fallback

        quantities = np.rint(result.x).astype(int)

        feasible = (
            np.all(quantities >= 0)
            and np.all(quantities <= upper)
            and np.all(
                matrix.tocsr() @ quantities
                <= np.array(limits) + 1e-6
            )
        )

        if not feasible:
            fallback = allocate_sequential(ids, horizon, budget)
            fallback["solver_status"] = "Sequential fallback: validation failed"
            return fallback

    transfers = []
    orders = []
    spent_cents = 0
    charged_routes = set()

    for c, quantity in zip(candidates, quantities):
        q = int(quantity)

        if q:
            item = dict(c["original"])
            headroom[c["facility"]] -= q

            if c["kind"] == "transfer":
                rid = c["route"]
                route = routes[rid]
                remaining_routes[rid] -= q

                fixed = (
                    0 if rid in charged_routes
                    else route.get("fixed_dispatch_cost", 0)
                )

                charged_routes.add(rid)

                item["quantity"] = q
                item["transport_cost_inr"] = round(
                    q * route.get("transport_cost_per_unit", 0) + fixed, 2
                )
                transfers.append(item)

            else:
                item["recommended_order_units"] = q
                item["estimated_cost_inr"] = q * c["cost"] / 100
                spent_cents += q * c["cost"]
                orders.append(item)

        if q < c["cap"]:
            deferred.append({
                "medicine_id": c["medicine_id"],
                "kind": c["kind"],
                "quantity": c["cap"] - q,
                "reason": "Joint budget or shared capacity constraint",
            })

    return {
        "medicine_ids": ids,
        "horizon_days": horizon,
        "budget_inr": budget,
        "procurement_cost_inr": spent_cents / 100,
        "remaining_budget_inr": round(
            budget - spent_cents / 100, 2
        ),
        "transfers": transfers,
        "procurement": orders,
        "deferred": deferred,
        "remaining_storage": headroom,
        "remaining_route_capacity": remaining_routes,
        "solver_status": status,
        "optimization_method": "Simultaneous integer allocation",
        "is_simulated": True,
        "limitations": (
            "Joint MILP over independently generated proposals. "
            "Maximizes weighted allocated units, not measured patient outcomes. "
            "Partial allocations supported. "
            "Procurement budget excludes transport. "
            "Procurement targets are not recomputed after allocation. "
            "No new transfer candidates are generated. "
            "Human review required."
        ),
    }
