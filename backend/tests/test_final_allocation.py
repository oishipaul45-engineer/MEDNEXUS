from app.modules.supply_intelligence import joint
from app.modules.supply_intelligence.import_validation import validate
from contextlib import contextmanager

class DB:
    def execute(self, sql):
        if 'FROM medicines' in sql:
            return [dict(medicine_id=m,criticality_level='vital',storage_requirement='refrigerated_2_8c' if m=='C' else 'ambient') for m in ['A','B','C']]
        if 'FROM transportation_routes' in sql: return [dict(route_id='R',max_daily_capacity_units=5)]
        return [dict(supplier_id='S',cold_chain_certified=False)]

@contextmanager
def db(**kwargs): yield DB()

def plan(mid,horizon):
    return dict(facilities=[dict(facility_id='F',storage_headroom=8,cold_chain_capable=False)],transfers=[dict(destination_facility_id='F',route_id='R',quantity=4)] if mid!='C' else [],procurement=[dict(facility_id='F',supplier_id='S',recommended_order_units=3,estimated_cost_inr=6,requires_urgent_review=True)])

def test_shared_constraints(monkeypatch):
    monkeypatch.setattr(joint,'db_session',db); monkeypatch.setattr(joint,'analyze_medicine',plan)
    r=joint.allocate(['A','B','C'],14,6)
    assert sum(t['quantity'] for t in r['transfers']) == 5 and r['remaining_route_capacity']['R'] == 0
    assert r['remaining_storage']['F'] == 0 and r['procurement_cost_inr'] == 6
    assert any(x['reason']=='Cold-chain compatibility' for x in r['deferred'])
    assert joint.allocate(['A'],14,0)['procurement']==[]

def test_external_csv(tmp_path):
    p=tmp_path/'input.csv'
    from app.modules.supply_intelligence.import_validation import FIELDS
    p.write_text(','.join(FIELDS)+'\n2025-04-01,F,M,10,2,3,3,1,0,8\n')
    assert validate(p)['valid']
    p.write_text(p.read_text().replace(',0,8',',0,9'))
    assert not validate(p)['valid']