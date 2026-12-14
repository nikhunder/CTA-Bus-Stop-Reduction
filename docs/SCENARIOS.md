# Scenario planner · phases 1–4

Start the usual local server with `python -m http.server 8000 --directory map` and open [the planner](http://localhost:8000/scenarios/). The map also opens the planner in a new tab. GitHub Pages can serve the same files from the existing map directory. No account, database or server-side computation is required for editing or optimization.

## 1. Standards

The versioned settings in `map/scenarios/settings.json` supply the Sherman defaults, bounds, units and labels for both Python and the planner. Restore defaults resets just the parameters. Reset clears the draft. The regular project runner still honors local config.json optimizer overrides. Scenario runs use their own saved values. Python converts feet to miles internally for the existing optimizer.

The local trigger is 660 ft with 5% tolerance (693 ft), capped at 1,500 ft after removal. Express routes X* and J14 start at 1,056 ft with a 1,760 ft maximum. The tolerance changes the trigger only. The 400 ft exception applies to one-sided removals near a protected stop. The existing group trigger, same-direction comparisons and barrier rules remain active.

By default the top 15% qualify for protection with at least 10 weekday boardings plus alightings. Neighbor comparisons extend through the top 50%. The multiplier scales the busier original neighbor. Zero disables the low-volume exception. Transfers use 75 m, opposite-direction pairing uses 100 m and [rail matching](RAIL.md) uses 175 m. Zero rail radius disables geographic matching only. The Loop has no special exclusion. The bounds are input checks, not recommended standards.

## 2. Scenario files

Choose one route or all routes. All-route drafts retain edits while the preview shows a single route. Select a directional stop to keep, remove or reset it. Notes are optional. The latest event for each route, direction and stop ID controls the manual decision. Reset removes that override and preserves its history. Explicitly keeping a protected stop is recorded as a manual keep. The original protection remains in the algorithm field.

Download JSON to save a draft before closing the tab. Import JSON to reopen or share it. The file includes all previous notes and decisions, even after resetting one stop. Review before sharing. The site keeps drafts in memory only. The map and other visitors are unaffected.

Schema 1 includes name, route (string or all), settings, dataset, algorithm and history. Each history event has route, direction, id, manual (keep/remove/reset), note and at (UTC ISO time with milliseconds). The file references a versioned baseline instead of copying its results. Incompatible files are rejected.

From the repository root, run a downloaded draft with

```sh
python run_project.py --scenario ~/Downloads/scenario.json
```

To create a default file directly in Python, use a new filename.

```sh
python run_project.py --route 50 --new-scenario damen.json
python run_project.py --scenario damen.json
```

Use --all-routes in place of --route 50 for the full network. Each scenario run creates a separate scenario_runs folder with a timestamped subfolder. The XLSX and removed-stops CSV contain algorithm results before edits. The decisions.csv file lists algorithm, manual, final, note and protected removal warnings. The JSON retains the full history. Manual changes apply after optimization. They can break constraints. Neither workbook metrics nor analytical impacts are recalculated after overrides. Before a run the preview uses the published baseline with manual edits. After a run the preview uses the new algorithm decisions with those same edits.

## 3. Network build

Run `python tools/build_scenarios.py` from the root against the published default rail workbook, then `python tests/check_scenarios.py`. No rebuild is needed for a normal installation. Route files under map/scenarios/network use string stop IDs, original directional sequence, paired group IDs, original spacing in feet, coordinates, activity, rail evidence, interlining and separate algorithm/manual/final fields. The manifest stores versions, counts and SHA-256 input hashes. stations.json contains both agencies. The page fetches route files on demand. The baseline check is intentionally pinned to the published rail run.

Before publishing a different baseline, review the changes, bump dataset or algorithm versions, update expected counts, rebuild and validate. Never publish a custom workbook as the default. The static planner is independent of the comparison map's current layer selection.

## 4. Browser optimization

Select one route or all routes and click **Run optimization**. The worker fetches static files from this site. It sends no notes or standards to a remote solver. Cancel discards an unfinished run. Changing the standards or run scope clears computed results. Switching the inspected route during an all-route run preserves the network scope.

The summary counts distinct stop IDs within the selected scope. Reduced service means a mix of removed and retained records. The route detail counts directional records, which can include multiple records for one ID. Algorithm changes compare the new automatic decisions to the published decisions before edits. The Download results CSV button includes both, plus manual decisions, notes, protection warnings and the final status. Reopen a downloaded scenario JSON and run again to regenerate the results. The comparison map itself still shows the published layers.

The geometry files contain cumulative distance, possible mutual-nearest opposite-direction pairs, rail and transfer distances, name checks and interlined runs. The browser applies the chosen radii, computes groups and protections, ranks locations, checks original neighbors and searches compatible removal combinations with beam width 12. The action ordering is deterministic. The worker uses one canonical traversal and does not produce Python's multi-traversal diagnostics, sensitivity sheets or travel-time model. This is a bounded search with no global optimality guarantee.

After refreshing the baseline in step 3, use these commands from the repository root.

```sh
python tools/build_engine.py
node tests/check_engine.mjs
```

The second command checks every route, direction and stop against the published workbook-derived data and a separate Python run. It withholds published decision fields from the solver. The custom reference uses tests/engine_example.json. Import it to reproduce the benchmark. It changes 12 settings, including both maximum gaps, protection percentage and rail radius. Its values are for testing only. On this release the default run removes 4,265 records and the custom run removes 4,748. Both matched all 14,639 Python decisions. Other combinations have not been exhaustively verified.
