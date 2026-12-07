"""Conservative shared-capacity allocation of independent medicine proposals."""
from collections import defaultdict
import math
from app.db.connection import db_session
from app.modules.supply_intelligence.engine import analyze_medicine


def allocate(ids, horizon, budget):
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
