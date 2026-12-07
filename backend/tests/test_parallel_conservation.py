import pytest
from app.modules.supply_intelligence.parallel import replay


def test_transfer_conservation_and_expiry():
    initial = {'a':[dict(id='x',qty=10,expiry=3)], 'b':[]}
    demand = {'a':[2,2,2], 'b':[3,3,3]}
    t = dict(batch_id='x',source_facility_id='a',destination_facility_id='b',quantity=4,arrival_day=2)
    r = replay(initial,demand,[t],[],3)
    assert r['fulfilled'] == 7
    assert r['expired'] == 3
    assert r['conservation_residual'] == pytest.approx(0)
    assert initial['a'][0]['qty'] == 10


def test_purchase_and_transit():
    initial = {'a':[dict(id='x',qty=10,expiry=10)], 'b':[]}
    t = dict(batch_id='x',source_facility_id='a',destination_facility_id='b',quantity=4,arrival_day=4)
    p = dict(facility_id='b',day=1,qty=3,expiry=2)
    r = replay(initial,{'a':[0,0], 'b':[1,1]},[t],[p],2)
    assert r['received'] == 3
    assert r['in_transit'] == 4
    assert r['expired'] == 2
    assert r['conservation_residual'] == pytest.approx(0)


def test_reject_overdraw():
    with pytest.raises(RuntimeError):
        replay({'a':[dict(id='x',qty=1,expiry=5)],'b':[]},{'a':[0],'b':[0]},[dict(batch_id='x',source_facility_id='a',destination_facility_id='b',quantity=2,arrival_day=1)],[],1)
