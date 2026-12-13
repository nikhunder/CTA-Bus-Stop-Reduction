"""CTA consolidation workflow. Run from any directory."""
import argparse
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'consolidation/outputs'


def run(script, *args):
    subprocess.run([sys.executable, str(ROOT / script), *map(str, args)], check=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def optimize(cfg, route):
    OUT.mkdir(parents=True, exist_ok=True)
    options = [] if route == 'all' else ['--routes', route]
    for key, value in cfg['optimizer'].items():
        if isinstance(value, bool):
            if value:
                options.append('--' + key)
        else:
            options.extend(['--' + key, *(value if isinstance(value, list) else [value])])
    with TemporaryDirectory(dir=OUT) as tmp:
        book = Path(tmp) / f'route{route}.xlsx'
        run('consolidation/cta_stop_optimization.py', ROOT / cfg['ridership'], '-o', book, *options)
        for file in Path(tmp).iterdir():
            file.replace(OUT / file.name)


def signature(cfg, book, scope):
    return dict(config=cfg, workbook=digest(book), scope=scope,
                inputs={k:digest(ROOT / cfg[k]) for k in ('gtfs','observations','ridership')})


def analyze(cfg, book, scope, costs):
    # Isolate the legacy scripts so a failed calculation leaves published files intact.
    with TemporaryDirectory(dir=ROOT) as folder:
        work = Path(folder)
        for pattern in ('*.py','results_template.xlsx'):
            for file in (ROOT/'analysis').glob(pattern):
                shutil.copy(file, work)
        for doc in (ROOT/"docs").glob("*.md"):
            shutil.copy(doc, work)
        raw = work/'data/raw'
        raw.mkdir(parents=True)
        shutil.copy(book, raw/'optimized.xlsx')
        shutil.copy(ROOT/cfg['gtfs'], raw/'03_GTFS.zip')
        shutil.copy(ROOT/cfg['observations'], raw/'02_Field_Observations.xlsx')
        (work/'config.json').write_text(json.dumps(cfg))
        extra = ['--cost-inputs', costs.resolve()] if costs else []
        run(work/'run_analysis.py', '--scope', scope, *extra)
        results = work/'outputs'
        (results/'manifest.json').write_text(json.dumps(signature(cfg,book,scope),indent=2))
        dest = ROOT/'analysis/outputs'
        dest.mkdir(exist_ok=True)
        for file in results.iterdir():
            file.replace(dest/file.name)
        if not costs:
            (dest/'my_cost_results.json').unlink(missing_ok=True)


def build_map(cfg, book, scope):
    outputs = ROOT/'analysis/outputs'
    if json.loads((outputs/'manifest.json').read_text()) != signature(cfg,book,scope):
        raise SystemExit('Inputs changed. Run the analysis stage again before mapping.')
    with TemporaryDirectory(dir=ROOT) as folder:
        page = Path(folder)/'index.html'
        page.write_bytes(gzip.decompress((ROOT/'mapping/base.html.gz').read_bytes()))
        geo = outputs/'distributional_impacts.geojson'
        shutil.copy(geo, page.parent)
        run('mapping/build_integration.py','--map',page,'--workbook',book)
        run('mapping/build_impacts.py','--map',page,'--geojson',geo)
        for file in page.parent.iterdir():
            file.replace(ROOT/'map'/file.name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    target = p.add_mutually_exclusive_group()
    target.add_argument('--route')
    target.add_argument('--all-routes',action='store_true')
    p.add_argument('--stage',choices=['all','optimize','analysis','map','gtfs'])
    p.add_argument('--feed',type=Path,help='Extracted full GTFS directory for the gtfs stage')
    p.add_argument('--no-cta',action='store_true')
    p.add_argument('--scope',choices=['permanent','scheduled'],default='permanent')
    p.add_argument('--cost-inputs',type=Path)
    a = p.parse_args()
    cfg = json.loads((ROOT/'config.json').read_text())
    route = 'all' if a.all_routes else (a.route or cfg['route']).upper()
    if not re.fullmatch('[A-Za-z0-9_-]+',route):
        p.error('Invalid route identifier')
    stage = a.stage or ('all' if route == '50' else 'optimize')
    if stage == 'gtfs':
        if not a.feed or a.all_routes:
            p.error('Specify --feed and one route')
        run('tools/filter_gtfs_route.py',a.feed.resolve(),'--routes',route,'-o',ROOT/f'data/gtfs/filtered_{route}')
        return
    if stage != 'optimize' and (route != '50' or cfg['route'] != '50'):
        p.error('Analysis and mapping require the Damen profile. Use --stage optimize.')
    if a.no_cta:
        cfg['cta_removals'] = None
    if stage in ('optimize','all'):
        optimize(cfg,route)
    book = OUT / f'route{route}.xlsx'
    if stage in ('analysis','all'):
        analyze(cfg,book,a.scope,a.cost_inputs)
    if stage in ('map','all'):
        build_map(cfg,book,a.scope)


if __name__ == '__main__':
    main()
