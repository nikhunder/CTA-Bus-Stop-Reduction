"""Compare the default Route 50 run with the uploaded fork's analysis."""
import csv
import io
import json
import math
from pathlib import Path
import re
import zipfile
import openpyxl

root = Path(__file__).resolve().parents[1]
out = root/'analysis/outputs'


def close(x,y):
    if x == y:
        return True
    try:
        return math.isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-7)
    except ValueError:
        return False


with zipfile.ZipFile(root/'tests/baseline.zip') as archive:
    for name in archive.namelist():
        expected = list(csv.reader(io.StringIO(archive.read(name).decode())))
        with (out/name).open() as stream:
            actual = list(csv.reader(stream))
        assert len(actual) == len(expected), name
        for i,(a,b) in enumerate(zip(actual,expected),1):
            assert len(a)==len(b) and all(close(x,y) for x,y in zip(a,b)), (name,i)
    print(len(archive.namelist()),'baseline CSVs passed')

with (out/'stops.csv').open() as f:
    stops = {(r['direction'], r['stop_id']):r['decision'] for r in csv.DictReader(f)}
assert len(stops)==171 and list(stops.values()).count('REMOVED')==55
book=openpyxl.load_workbook(root/'consolidation/outputs/route50.xlsx',read_only=True)
rows=iter(book['Individual Stops'].values)
headers=next(rows)
assert stops=={(r['DIRECTION'],str(r['CTASTOPID'])):r['STOP_DECISION'] for r in (dict(zip(headers,row)) for row in rows)}
markers=json.loads((root/'map/new_consolidation_route50.json').read_text())
assert len(markers)==171 and stops=={(r['direction'],r['stop_id']):r['stop_decision'] for r in markers}
page=(root/'map/index.html').read_text()
widget=json.loads(re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',page,re.S)[1])
calls=widget['x']['calls']
layers=[c['args'] for c in calls if c['method']=='addCircleMarkers' and 'Route 50' in str(c['args'][4])]
assert sorted(len(x[0]) for x in layers)==[12,12,12,55,55,55,171]
assert len(set(x[4] for x in layers))==7
assert (root/'map/distributional_impacts.geojson').read_bytes()==(out/'distributional_impacts.geojson').read_bytes()
assert json.loads((out/'run_status.json').read_text())['status']=='complete'
print('Workbook, stop decisions, map overlays and GeoJSON passed')
