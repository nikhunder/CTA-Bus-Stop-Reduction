"""Compile the original Leaflet widget and route decisions into a static map."""
import argparse
import csv
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def route_order(value):
    return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)', value)]


def decisions(path):
    book = load_workbook(path, read_only=True, data_only=True)
    rows = iter(book['Individual Stops'].values)
    keys = next(rows)
    stops = defaultdict(list)
    if 'PREV_ORIGINAL_FT' not in keys:
        raise ValueError(f'Rebuild {path.name} with the current optimizer before mapping.')
    locations = defaultdict(list)
    for values in rows:
        r = dict(zip(keys, values))
        if r['CTASTOPID'] is None or r['LAT'] is None or r['LON'] is None:
            raise ValueError(f"Missing stop ID or coordinates on {r['ROUTE']}")
        removed = r['STOP_DECISION'] == 'REMOVED'
        status = 'removed' if removed else ('protected' if r['LOCATION_DECISION']=='PROTECTED' else 'kept')
        reason = r['REMOVAL_REASON'] if removed else r['LOCATION_REASON']
        if not removed and reason == 'REMOVED_ASYMMETRIC':
            reason = 'KEPT_OPPOSITE_SIDE'
        stops[str(r['CTASTOPID'])].append(dict(
            route=str(r['ROUTE']), direction=r['DIRECTION'], name=r['STOP_NAME'],
            lat=r['LAT'], lon=r['LON'], status=status, reason=reason or '',
            rail=r.get('RAIL_MATCH') or '',
            flags=r['REVIEW_FLAGS'] or '', walk=r['ADDED_WALK_FT'],
            board=r['AVG_BOARDINGS'], alight=r['AVG_ALIGHTINGS'], total=r['AVG_TOTAL'],
            rank=r['RANK_IN_ROUTE'], count=r['LOCATIONS_ON_ROUTE'], combined=r['LOCATION_TOTAL'],
            mode=r['RIDERSHIP_COMPARISON_MODE'], eligible=r['ORIGINAL_RIDERSHIP_ELIGIBLE'],
            trigger=r['TRIGGER_FT'], cap=r['CAP_FT'],
            atRemoval=r['GAP_AT_REMOVAL_FT'],
            neighbors=[[r[t+'_NAME'],r[t+'_RIDERS'],r[t+'_ORIGINAL_FT']] for t in ('PREV','NEXT')],
            gaps=[[r[t+'_KEPT_NAME'],r[t+'_FT']] for t in ('PREV','NEXT')]))
        key = (r['ROUTE'], r['LOCATION'], r['RANK_IN_ROUTE'], r['LOCATION_TOTAL'])
        locations[key].append((str(r['CTASTOPID']),stops[str(r['CTASTOPID'])][-1]))
    for group in locations.values():
        if len(group) < 2:
            continue
        for _, row in group:
            row['peers'] = [[sid, other['direction'], *[v for _,v in other['gaps']], other['walk'], other['atRemoval']]
                            for sid,other in group if other is not row]
    book.close()
    return stops


def classify(rows):
    states = {r['status'] for r in rows}
    if 'removed' in states:
        return 'removed' if len(states)==1 else 'reduced'
    return 'protected' if 'protected' in states else 'kept'


def compile_data(stops, labels, config, full):
    # Seasonal routes missing from the comparison layer list.
    names = {'10':'Museum of Science & Industry', '130':'Museum Campus'}
    for label in labels:
        match = re.fullmatch(r'(\S+) (.+) - (Kept|Removed)',label)
        if match:
            names[match[1]] = match[2]
    routes = sorted({r['route'] for rows in stops.values() for r in rows},key=route_order)
    if full:
        with (ROOT/config['ridership']).open(encoding='utf-8-sig') as stream:
            expected = {r['ROUTEA'].strip() for r in csv.DictReader(stream) if r['DAYTYPE'].strip().lower()=='weekday'}
        if expected != set(routes):
            raise ValueError(f"Network workbook route mismatch {expected ^ set(routes)}")
    places = []
    for key,rows in stops.items():
        rows.sort(key=lambda r: route_order(r['route']))
        places.append(dict(id=key, status=classify(rows), rows=rows))
    actual = []
    if config.get('cta_removals'):
        with (ROOT/'analysis/outputs/reconciled_inventory.csv').open() as f:
            for r in csv.DictReader(f):
                if r['stop_id']=='8901' and r['direction']=='North':
                    continue
                dropped = r['stop_id'] in config['cta_removals'].get(r['direction'],[])
                actual.append(dict(id=r['stop_id'], name=r['name'],direction=r['direction'],
                                   lat=float(r['lat']),lon=float(r['lon']),
                                   status='removed' if dropped else 'kept',
                                   board=float(r['boardings']), alight=float(r['alightings']),
                                   total=float(r['boardings'])+float(r['alightings'])))
    return dict(places=places,actual=actual,hunder=labels,full=full,
                routes=[[v,names.get(v,'')] for v in routes])


def hunder_inventory(calls):
    """Use the stop IDs printed in the archived layer popups, not Leaflet marker IDs."""
    from html import unescape
    names = ('All Kept Stops','All Removed Stops','Reduced Service Stops')
    records, raw = {}, {}
    for call in calls:
        a = call['args']
        if call['method'] != 'addCircleMarkers' or a[4] not in names:
            continue
        layer = a[4]
        ids = set()
        for lat,lon,html in zip(a[0],a[1],a[8],strict=True):
            sid = re.search(r'Stop ID: (\d+)<',html)[1]
            ids.add(sid)
            name = unescape(re.search(r'<b>(.*?)</b>',html)[1])
            rec = records.setdefault(sid,dict(id=sid,name=name,lat=lat,lon=lon,
                kept=set(),removed=set(),explicit=False))
            if layer==names[2]:
                rec['explicit']=True
                continue
            field = 'kept' if layer==names[0] else 'removed'
            routes=html.rsplit(': ',1)[1].split(',')
            rec[field].update(r.strip() for r in routes if r.strip())
        raw[layer]=dict(ids=len(ids),markers=len(a[8]))
    if set(raw)!=set(names):
        raise ValueError('Hunder summary layers missing')
    for r in records.values():
        k,m=r['kept'],r['removed']
        if not (k or m):
            raise ValueError('Stop missing from Hunder route lists')
        r['status']='review' if k & m else 'reduced' if k and m else 'kept' if k else 'removed'
        for field in ('kept','removed'):
            r[field]=sorted(r[field],key=route_order)
    return dict(stops=list(records.values()),raw=raw)


def build(book, dest, config, full=True, override=None):
    html = gzip.open(HERE/'base.html.gz','rt',encoding='utf8').read()
    tag = re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',html,re.S)
    widget = json.loads(tag[1])
    calls = widget['x']['calls']
    labels = next(c['args'][1] for c in calls if c['method']=='addLayersControl')
    labels = labels[labels.index('All Kept Stops'):]
    records = decisions(book)
    if override:
        for key in list(records):
            records[key] = [r for r in records[key] if r['route']!='50']
            if not records[key]:
                del records[key]
        for key,rows in decisions(override).items():
            records[key].extend(rows)
    data = compile_data(records,labels,config,full)
    data['comparison'] = hunder_inventory(calls)
    retained = []
    for call in calls:
        method, args = call['method'],call['args']
        if method in ('addLayersControl','addLegend'):
            continue
        if method=='addCircleMarkers' and args[4] not in labels:
            continue
        if method in ('hideGroup','addSearchFeatures'):
            args[0] = [g for g in args[0] if g in labels]
        if method=='addEasyButton':
            args[0]['onClick'] = 'function(btn,map){map.fire("clearcomparisons");}'
            widget['evals'] = [f'calls.{len(retained)}.args.0.onClick']
        retained.append(call)
    widget['x']['calls'] = retained
    widget['jsHooks']['render'] = [dict(code=(HERE/'panel.js').read_text(),data=data)]
    payload = json.dumps(widget,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('</',r'<\/')
    html = html[:tag.start(1)] + payload + html[tag.end(1):]
    css = (HERE/'panel.css').read_text()
    dest.write_text(html.replace('</head>',f'<style>{css}</style></head>',1),encoding='utf8')
    print(f"Mapped {len(data['routes'])} routes, {len(data['places'])} stop IDs, {len(data['actual'])} CTA comparison stops")
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('book',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--single',action='store_true')
    args=parser.parse_args()
    build(args.book,args.output,json.loads((ROOT/'config.json').read_text()),not args.single)
