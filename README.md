# CTA Bus Consolidation

This project screens CTA weekday routes, runs Jordan Sherman's Route 50 Damen analysis and adds the results to Nik Hunder's CTA Bus Stop Reduction Leaflet map. It uses CTA stop/pick data for calendar year 2025, averaged over weekdays. It is a planning study. CTA has not endorsed these recommendations.

## Network map

Run `python -m http.server 8000 --directory map` and open [the map](http://localhost:8000). The included map covers all 123 routes in the 2025 weekday stop/pick input. See [network notes](docs/NETWORK.md) for counts, assumptions and checks.

## Run on macOS

Extract the ZIP into its own folder. In Terminal, change to the folder containing this README. Python 3.12 was used for verification.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run_project.py --route 50
python tests/check_route50.py
python -m http.server 8000 --directory map
```

Open [the map](http://localhost:8000). The package includes the default results and local tiles, so you can run the server alone to preview them. Stop the server with Control-C. Run from a writable directory and avoid simultaneous runs.

## Commands

| Command | Effect |
| --- | --- |
| `python run_project.py` | Optimize Damen, run ten analysis steps and rebuild the map |
| `python run_project.py --stage optimize --route 50` | Refresh the optimization workbook and removed-stop CSV |
| `python run_project.py --stage analysis` | Use the existing Route 50 workbook and rebuild analysis outputs |
| `python run_project.py --stage map` | Refresh Route 50 in the map using route50.xlsx and the existing network workbook |
| `python run_project.py --route 49` | Optimize another route in the ridership data |
| `python run_project.py --all-routes` | Optimize the entire weekday input with four workers and rebuild the network map |
| `python run_project.py --all-routes --stage map` | Rebuild from the existing routeall.xlsx without repeating optimization |
| `python run_project.py --stage gtfs --route 49 --feed /path/to/feed` | Filter a separate extracted GTFS feed into data/gtfs/filtered_49 |
| `python run_project.py --no-cta` | Compare Original with New Consolidation only |
| `python run_project.py --scope scheduled` | Use scheduled inventory for distributional outputs only |

Outputs are replaced on rerun. Save a copy before switching configurations if you want both. Use the same scope and comparison flags when running stages separately. Run the default workflow to restore the reference results. Use the regression test with default inputs only.

## Data flow

- `config.json` holds route, input paths, optimizer options, analysis assumptions and the directional CTA removal list. Local spacing is in miles. The 5% trigger adjustment applies to 660 ft and the cap stays at 1,500 ft. Other optimizer flags retain their native defaults.
- `data/ridership/raw_data.csv` feeds the optimizer, which calls cleanup internally. `consolidation/outputs/route50.xlsx` supplies Individual Stops to both the analysis and map. The older reduction script remains available for comparison.
- `data/gtfs/03_GTFS.zip` and `data/field_observations/` supply the archived Damen schedule and observations. The GTFS utility is independent. Its output does not change the study feed. To substitute a compatible feed, point the gtfs setting to a ZIP with one copy of each required table and update service_date.
- `analysis/` contains the models and workbook template. The runner stages scripts, selected inputs and documentation in a temporary directory. Use the root runner to provide those dependencies. Results include `analysis/outputs/CTA_Results.xlsx`, CSVs, GeoJSON and an input manifest.
- `mapping/base.html.gz` preserves the fork's starting widget. The network builder replaces generated layers on each run. Old companion JSON and GeoJSON exports are unused by this page. Edit the template for durable base map changes. The Pages workflow uploads only `map/`. Files tracked elsewhere in a public Git repository would still be public.
- `docs/` contains methodology, sources, the audit and a file inventory. Historical instructions in docs/history apply to the previous repositories.

## Scope

The network map supports all weekday routes. Route 50 is the only supported transportation analysis profile. Direction names, historical stop aliases, inactive stops, field observations, and chart layout depend on Damen. The optimizer can select other routes. The network optimization was checked on the supplied data.

With --no-cta or a missing/null cta_removals setting, the model assumes the original inventory for field calibration and the stopping check. That is a modeling assumption for observations collected under other service patterns. The two-scenario workbook uses data tables without the three-scenario charts. All walking impact overlays are currently hidden. The no-CTA option disables the CTA section. The underlying historical map is preserved.

## Migration

Use the fork as the integration home to keep its history. Create a branch, extract this project at repository root and compare the results before retiring the old directories. Extracting over an existing checkout leaves old files in place. Keep the standalone repository and original archives until you have reviewed the branch. No remote changes are required for local use.
