import math
from collections import defaultdict
from datetime import date

from app.db.connection import db_session
from app.modules.predictive_stockout.models import predict_pair_horizon
from app.modules.predictive_stockout.service import get_active_bundle, get_cached_panel
from app.modules.supply_intelligence.engine import analyze_medicine


def replay(initial, demand, transfers, purchases, horizon):
    stock = {fid: [dict(b) for b in batches] for fid, batches in initial.items()}
    arrivals = defaultdict(list)
    opening = sum(b['qty'] for batches in stock.values() for b in batches)
    for t in transfers:
        src, dst = t['source_facility_id'], t['destination_facility_id']
        batch = next(b for b in stock[src] if b['id'] == t['batch_id'])
        q = t['quantity']
        if q < 0 or q > batch['qty'] + 1e-8:
            raise RuntimeError('Transfer exceeds available batch stock')
        batch['qty'] -= q
        arrivals[t['arrival_day']].append((dst, dict(batch, qty=q), False))
    for p in purchases:
        arrivals[p['day']].append((p['facility_id'], dict(id='purchase', qty=p['qty'], expiry=p['expiry']), True))
    daily = []
    expired = fulfilled = received = 0.0
    for day in range(1, horizon + 1):
        for fid, b, external in arrivals.pop(day, []):
            stock[fid].append(b)
            if external:
                received += b['qty']
        unmet = 0.0
        for fid, batches in stock.items():
            for b in batches:
                if b['expiry'] <= day:
                    expired += b['qty']
                    b['qty'] = 0.0
            remaining = demand[fid][day-1]
            for b in sorted(batches, key=lambda b: b['expiry']):
                take = min(b['qty'], remaining)
                b['qty'] -= take
                remaining -= take
                fulfilled += take
            unmet += remaining
        daily.append(unmet)
    closing = sum(b['qty'] for batches in stock.values() for b in batches)
    transit = sum(b['qty'] for events in arrivals.values() for _, b, external in events if not external)
    residual = opening + received - fulfilled - expired - closing - transit
    if abs(residual) > 1e-6 * max(1, opening + received):
        raise RuntimeError('Inventory conservation failed')
    return dict(daily=daily, opening=opening, received=received, fulfilled=fulfilled, expired=expired, closing=closing, in_transit=transit, conservation_residual=residual)


def compare(medicine_id, horizon, surge):
    plan = analyze_medicine(medicine_id, horizon)
    panel, bundle = get_cached_panel(), get_active_bundle()
    origin = date.fromisoformat(plan['forecast_origin'])
    initial = {f['facility_id']: [] for f in plan['facilities']}
    with db_session(read_only=True) as conn:
        med = dict(conn.execute('SELECT * FROM medicines WHERE medicine_id=?', (medicine_id,)).fetchone())
        for b in conn.execute("SELECT * FROM inventory_batches WHERE medicine_id=? AND status='active' AND storage_compatible=1 AND available_qty>0 AND expiry_date>?", (medicine_id, origin.isoformat())):
            initial[b['facility_id']].append(dict(id=b['batch_id'], qty=float(b['available_qty']), expiry=(date.fromisoformat(b['expiry_date'])-origin).days))
    demand = {}
    for fid in initial:
        expected, _, _ = predict_pair_horizon(panel=panel, bundle=bundle, facility_id=fid, medicine_id=medicine_id, horizon_days=horizon)
        demand[fid] = [max(0.0, float(x))*surge for x in expected]
    purchases = []
    for p in plan['procurement']:
        day = max(1, math.ceil(p['lead_time_days']))
        purchases.append(dict(facility_id=p['facility_id'], day=day, qty=p['recommended_order_units'], expiry=day+med['shelf_life_days']))
    a = replay(initial, demand, [], [], horizon)
    b = replay(initial, demand, plan['transfers'], purchases, horizon)
    return dict(medicine=plan['medicine_name'], baseline=sum(a['daily']), intervention=sum(b['daily']), avoided=sum(a['daily'])-sum(b['daily']), days=[dict(day=i+1, baseline=x, intervention=y) for i,(x,y) in enumerate(zip(a['daily'],b['daily']))], transport_cost=plan['summary']['transport_cost_inr'], procurement_cost=sum(p['estimated_cost_inr'] for p in plan['procurement']), baseline_ledger=a, intervention_ledger=b, expiry_avoided=a['expired']-b['expired'], limitations='Deterministic batch-level FEFO replay with conserved available inventory and identical stressed demand. No confirmed future receipts. Original plan is not reoptimized for surge. Proposed orders assume successful arrival at estimated lead time and fresh shelf life; storage capacity and supplier certification are not revalidated in replay. Synthetic scenario, not validated real-world impact.')
