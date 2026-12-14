"""Compare the default Route 50 run with the group trigger snapshot."""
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


with zipfile.ZipFile(root/'tests/baseline.zip') as original:
    for file in ['canonical_sequence.csv','trips.csv','full_trips.csv','full_stop_events.csv',
                 'stop_events.csv','field_observations.csv','schedule_summary.csv','full_schedule_summary.csv']:
        assert original.read(file).splitlines()==(out/file).read_bytes().splitlines(),file

with zipfile.ZipFile(root/'tests/group_trigger_results.zip') as archive:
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
assert len(stops)==171 and list(stops.values()).count('REMOVED')==63
book=openpyxl.load_workbook(root/'consolidation/outputs/route50.xlsx',read_only=True)
rows=iter(book['Individual Stops'].values)
headers=next(rows)
assert stops=={(r['DIRECTION'],str(r['CTASTOPID'])):r['STOP_DECISION'] for r in (dict(zip(headers,row)) for row in rows)}
page=(root/'map/index.html').read_text()
widget=json.loads(re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',page,re.S)[1])
data=widget['jsHooks']['render'][0]['data']
mapped={(r['direction'],place['id']):'REMOVED' if r['status']=='removed' else 'KEPT'
        for place in data['places'] for r in place['rows'] if r['route']=='50'}
assert mapped==stops
assert json.loads((out/'run_status.json').read_text())['status']=='complete'
print('Workbook, stop decisions and Route 50 map passed')
