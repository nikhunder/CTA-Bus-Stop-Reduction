"""Check the bundled 2025 network, independent of the analytical pipeline."""
from collections import Counter
from pathlib import Path
import csv
import json
import re
import openpyxl

root=Path(__file__).resolve().parents[1]
page=(root/'map/index.html').read_text()
widget=json.loads(re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',page,re.S)[1])
data=widget['jsHooks']['render'][0]['data']
assert data['full']
assert len(data['hunder'])==243
assert not any('Walking Burden' in str(c['args'][4]) for c in widget['x']['calls'] if c['method']=='addCircleMarkers')
assert len(data['actual'])==171 and sum(r['status']=='removed' for r in data['actual'])==12
with (root/'data/ridership/raw_data.csv').open() as stream:
    routes={r['ROUTEA'] for r in csv.DictReader(stream) if r['DAYTYPE']=='Weekday'}
assert len(routes)==123 and routes=={r[0] for r in data['routes']}
book=openpyxl.load_workbook(root/'consolidation/outputs/routeall.xlsx',read_only=True)
rows=iter(book['Individual Stops'].values)
keys=next(rows)
expected=Counter()
for values in rows:
    r=dict(zip(keys,values))
    status='removed' if r['STOP_DECISION']=='REMOVED' else 'protected' if r['LOCATION_DECISION']=='PROTECTED' else 'kept'
    expected[str(r['CTASTOPID']),str(r['ROUTE']),r['DIRECTION'],status]+=1
actual=Counter()
counts=Counter()
for p in data['places']:
    kept=set()
    removed=set()
    for r in p['rows']:
        actual[p['id'],r['route'],r['direction'],r['status']]+=1
        (removed if r['status']=='removed' else kept).add(r['route'])
        assert 41 < r['lat'] < 43 and -89 < r['lon'] < -87
    if kept and removed:
        assert p['status']=='reduced' and len(kept|removed)>1,p
    elif kept:
        assert p['status'] in ('kept','protected')
    else:
        assert p['status']=='removed'
    counts[p['status']]+=1
assert expected==actual
print(len(routes),'routes,',sum(actual.values()),'decisions,',len(data['places']),'stop IDs',dict(counts))

nik=data['comparison']
assert len({s['id'] for s in nik['stops']})==len(nik['stops'])==10505
assert Counter(s['status'] for s in nik['stops'])==dict(kept=6049,removed=4272,reduced=135,review=49)
assert sum(s['explicit'] for s in nik['stops'])==34
for s in nik['stops']:
    assert bool(set(s['kept']) & set(s['removed']))==(s['status']=='review')
    if s['explicit']: assert s['status']=='reduced'
assert len({r['id'] for r in data['actual']})==169
print('Hunder unique IDs, conflicts and CTA counts passed')

by_id={p['id']:p for p in data['places']}
for sid,route,station in [('8239','49','CTA Western (Blue - Forest Park Branch)'),
                          ('8239','X49','CTA Western (Blue - Forest Park Branch)'),
                          ('3788','81','Metra Ravenswood')]:
    selected=[r for r in by_id[sid]['rows'] if r['route']==route]
    assert selected and all(r['status']=='protected' and station in r['rail'] for r in selected),selected
for place in data['places']:
    for row in place['rows']:
        if row['rail'] or 'PROTECTED_RAIL' in row['reason']:
            assert row['status']=='protected',place['id']
print('Western Blue Line, Ravenswood Metra and network rail protections passed')
