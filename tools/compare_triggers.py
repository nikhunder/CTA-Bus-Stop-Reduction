"""Compare two Individual Stops workbooks on the same input. Uses final same-direction gaps."""
import argparse
import csv
import collections
from pathlib import Path
import openpyxl


def load(path):
    w=openpyxl.load_workbook(path,read_only=True,data_only=True)
    rows=iter(w['Individual Stops'].values)
    h=next(rows)
    data={}
    for values in rows:
        r=dict(zip(h,values))
        key=(r['ROUTE'],r['DIRECTION'],str(r['CTASTOPID']))
        assert key not in data,key
        data[key]=r
    w.close()
    return data


def removed(r):
    return r['STOP_DECISION']=='REMOVED'


def distance(r):
    if not removed(r):
        return 0
    return min(v for v in [r['PREV_FT'],r['NEXT_FT']] if v is not None)


def metrics(rows):
    stops=collections.defaultdict(list)
    for r in rows:
        stops[str(r['CTASTOPID'])].append(r)
    lost=[r for r in rows if removed(r)]
    activity=sum(r['AVG_TOTAL'] for r in lost)
    weighted=sum(distance(r)*r['AVG_TOTAL'] for r in lost)
    return dict(removed_records=len(lost),
                fully_removed_ids=sum(all(map(removed,g)) for g in stops.values()),
                mixed_ids=sum(any(map(removed,g)) and not all(map(removed,g)) for g in stops.values()),
                affected_weekday_activity=round(activity,2),
                weighted_nearest_ft=round(weighted/activity,2) if activity else 0,
                weekday_activity_ft=round(weighted))


def write(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('before',type=Path)
    p.add_argument('after',type=Path)
    p.add_argument('dest',type=Path)
    args=p.parse_args()
    args.dest.mkdir(parents=True,exist_ok=True)
    a,b=load(args.before),load(args.after)
    assert a.keys()==b.keys()
    changes=[]
    for k,x in a.items():
        y=b[k]
        assert x['AVG_TOTAL']==y['AVG_TOTAL']
        assert (x['LOCATION_DECISION']=='PROTECTED')==(y['LOCATION_DECISION']=='PROTECTED')
        if x['LOCATION_DECISION']=='PROTECTED':
            assert not removed(y) and x['LOCATION_REASON']==y['LOCATION_REASON']
        assert x['ORIGINAL_RIDERSHIP_ELIGIBLE']==y['ORIGINAL_RIDERSHIP_ELIGIBLE']
        if removed(x)!=removed(y):
            changes.append(dict(route=k[0],direction=k[1],stop_id=k[2],name=x['STOP_NAME'],
                before=x['STOP_DECISION'],after=y['STOP_DECISION'],old_reason=x['LOCATION_REASON'],
                new_reason=y['LOCATION_REASON'],activity=round(x['AVG_TOTAL'],2),
                old_nearest_ft=round(distance(x),2),new_nearest_ft=round(distance(y),2)))
    summary=[]
    for route in ['Network',*dict.fromkeys(k[0] for k in a)]:
        keys=[k for k in a if route=='Network' or k[0]==route]
        first,last=[metrics([v[k] for k in keys]) for v in (a,b)]
        summary.append(dict(route=route,changed_records=sum(removed(a[k])!=removed(b[k]) for k in keys),
                     **{f'{phase}_{key}':d[key] for key in first for phase,d in [('old',first),('new',last)]}))
    write(args.dest/'routes.csv',summary)
    write(args.dest/'changed_stops.csv',changes)
    print(summary[0],collections.Counter(r['after'] for r in changes),sum(r['changed_records']>0 for r in summary[1:]))


if __name__=='__main__':
    main()
