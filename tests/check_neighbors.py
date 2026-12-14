"""Check strict maxima independently using the original adjacent location data."""
import sys
from pathlib import Path
from collections import defaultdict
import openpyxl

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'consolidation'))
from cta_stop_optimization import passes_neighbor_test

for value, neighbors, expected in [
    (80,[150,65],True), (150,[150,65],True), (151,[150,65],False),
    (2,[1,0],False), (0,[0,0],True), (80,[65,150],True)
]:
    assert passes_neighbor_test(value,neighbors)==expected

w=openpyxl.load_workbook(root/'consolidation/outputs/routeall.xlsx',read_only=True)
rows=iter(w['Individual Stops'].values)
keys=next(rows)
groups=defaultdict(list)
for values in rows:
    r=dict(zip(keys,values))
    groups[r['ROUTE'],r['LOCATION'],r['LOCATION_TOTAL'],r['RANK_IN_ROUTE']].append(r)
checked=0
for group in groups.values():
    r=group[0]
    if r['LOCATION_DECISION']=='PROTECTED':
        assert all(x['STOP_DECISION']=='KEPT' for x in group)
        continue
    if r['RANK_IN_ROUTE']>r['LOCATIONS_ON_ROUTE']//2:
        assert r['RIDERSHIP_COMPARISON_MODE']=='BOTTOM_50_AUTO_PASS'
        passed=True
    elif r['RIDERSHIP_COMPARISON_MODE']=='PAIRED_COMBINED_STATIC':
        passed=r['LOCATION_TOTAL']<=max(v[side+'_RIDERS'] for v in group for side in ('PREV','NEXT'))
    else:
        passed=all(x['AVG_TOTAL']<=max(x['PREV_RIDERS'],x['NEXT_RIDERS']) for x in group)
    assert all((x['ORIGINAL_RIDERSHIP_ELIGIBLE']=='Yes')==passed for x in group),group
    if not passed:
        assert all(x['STOP_DECISION']=='KEPT' for x in group),group
    checked+=1
pot=next(g for g in groups.values() if g[0]['ROUTE']=='50' and g[0]['LOCATION']=='DAMEN & POTOMAC')
nb,sb=sorted(pot,key=lambda x:x['DIRECTION'])
assert nb['CTASTOPID']=='8925' and sb['CTASTOPID']=='8853'
assert all(r['LOCATION_REASON']=='KEPT_NEEDED_FOR_SPACING' for r in pot)
assert 400<min(nb['PREV_FT'],nb['NEXT_FT'])<=693<min(sb['PREV_FT'],sb['NEXT_FT'])
assert nb['PREV_FT']+nb['NEXT_FT']<1500<sb['PREV_FT']+sb['NEXT_FT']
print(checked,'unprotected locations passed neighbor checks. Potomac spacing passed.')

from cta_stop_optimization import group_spacing
from collections import Counter
assert group_spacing([False,True],True,True)==(True,True)
assert group_spacing([True,False],True,False)==(True,False)
assert group_spacing([True,True],False,False)==(True,False)
assert group_spacing([False,False],True,True)==(False,True)
assert group_spacing([True],True,True)==(True,True)
counts=Counter()
for group in groups.values():
    r=group[0]
    reason=r['LOCATION_REASON']
    counts[reason]+=1
    if all(x['STOP_DECISION']=='REMOVED' for x in group):
        hits=[x['ADDED_WALK_FT']<=x['TRIGGER_FT']+1e-7 for x in group]
        assert any(hits),group
        if not all(hits):
            assert reason=='REMOVED_GROUP_TRIGGER'
            assert all(x['GAP_AT_REMOVAL_FT']<=x['CAP_FT']+1e-7 for x in group)
        else:
            assert reason=='REMOVED_REDUNDANT'
    if reason in ['KEPT_ORIGINAL_SPACING_OK','KEPT_AFTER_NEIGHBOR_REMOVAL','KEPT_NEEDED_FOR_SPACING']:
        def hits_when(suffix):
            return any(x[k+suffix]<=x['TRIGGER_FT']+1e-7 for x in group for k in ['PREV','NEXT'])
        assert hits_when('_ORIGINAL_FT')==(reason!='KEPT_ORIGINAL_SPACING_OK'),group
        assert hits_when('_FT')==(reason=='KEPT_NEEDED_FOR_SPACING'),group
        if reason=='KEPT_NEEDED_FOR_SPACING':
            assert any(x['PREV_FT']+x['NEXT_FT']>x['CAP_FT'] for x in group)
for route,kept in [('50',{'4788','4803'}),('92',{'4787','4804','4788','4803'})]:
    foster=[x for group in groups.values() for x in group if x['ROUTE']==route and x['CTASTOPID'] in {'4787','4788','4789','4802','4803','4804'}]
    assert len(foster)==6
    assert {x['CTASTOPID'] for x in foster if x['STOP_DECISION']=='KEPT'}==kept
gaps=iter(w['Remaining Gaps'].values)
keys=next(gaps)
flags=Counter(dict(zip(keys,row))['FLAG'] for row in gaps)
assert flags['OVER_LIMIT']==0
print('Group spacing passed',counts['REMOVED_GROUP_TRIGGER'],'single-trigger groups',flags)
