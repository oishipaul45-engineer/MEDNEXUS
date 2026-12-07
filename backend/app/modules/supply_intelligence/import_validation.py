"""Read-only validation of external aggregate daily inventory records."""
import csv
import datetime
from pathlib import Path

FIELDS = ('record_date','facility_id','medicine_id','opening_qty','receipts_qty','demand_qty','fulfilled_demand_qty','expired_qty','outgoing_transfers_qty','closing_qty')

def validate(path):
    errors, seen, count = [], set(), 0
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            return {'valid':False,'rows':0,'errors':['Missing required columns']}
        for line, row in enumerate(reader, 2):
            count += 1
            try:
                day = datetime.date.fromisoformat(row['record_date'])
                key = (day,row['facility_id'].strip(),row['medicine_id'].strip())
                if not all(key[1:]) or key in seen: raise ValueError('Missing or duplicate identifier')
                seen.add(key)
                a,b,d,u,e,t,c = (int(row[k]) for k in FIELDS[3:])
                if min(a,b,d,u,e,t,c)<0 or u>d or a+b-u-e-t!=c: raise ValueError('Invalid quantity or inventory balance')
            except (ValueError,TypeError,AttributeError) as exc:
                errors.append(f'Line {line}: {exc}')
    return {'valid':bool(count) and not errors,'rows':count,'errors':errors}

if __name__ == '__main__':
    import json
    import sys
    result=validate(sys.argv[1]); print(json.dumps(result,indent=2)); sys.exit(0 if result['valid'] else 1)