# Network map update

Extract the update over the existing unified repository on your refactor branch. Keep the existing map/index_files, map/jawg_tiles and mapping/base.html.gz. The included map/index.html is ready to serve. No new Python packages are required. Hard-refresh the browser after replacing the files.

## Run and verify

```bash
python tests/check_route50.py
python tests/check_network.py
python -m http.server 8000 --directory map
```

The optional command `node tests/check_panel.cjs` checks the control callbacks with simulated layers. It does not test browser rendering. For a visual check, select Reduced Service Stops and inspect Foster & Ravenswood (4788). Its popup should list Route 50 northbound as removed and Route 92 eastbound as kept. Clear the panel, search for Damen and select Route 50. Both Belle Plaine stops should be red. Check the original Hunder layers and CTA's 12 removals independently.

## Reading the map

Sherman uses the primary STOP_DECISION, with LOCATION_DECISION identifying protected stops. One checkbox shows each route. A single selected route shows that route's own stop decisions. With multiple routes selected, yellow indicates a mix of removed and continuing service among the selections. The popup includes all routes at the ID regardless of filters.

The three network checkboxes partition physical stop IDs. If a network category and individual routes are selected together, the category color takes priority for matching IDs. Each stop ID is drawn once. Nearby stops and opposite sides of an intersection with different IDs remain separate. No change in service frequency is inferred.

| Category | Unique CTA stop IDs |
| --- | ---: |
| All kept, including protected | 7,602 |
| All removed | 2,792 |
| Reduced service | 361 |
| Total | 10,755 |

Of the 7,602 retained IDs, 3,307 have at least one protected decision and appear blue. The other 4,295 are green. The workbook has 14,639 route-direction rows, including 3,740 removals. Route 50 has 171 rows and 169 unique IDs because each terminal occurs twice.

Hunder retains the original 243 layer labels and order. Sherman borrows those route names and uses supplemental labels for [10](https://www.transitchicago.com/assets/1/6/bus-tt_10.pdf) and [130](https://www.transitchicago.com/bus/130/). The CTA section uses the permanent Damen inventory and configured removal IDs. It contains 159 retained and 12 removed records. Walking impacts stay in the analysis outputs for future use.

## Updating the results

- `python run_project.py --all-routes` regenerates routeall.xlsx, its removal CSV and the map. It skips transportation analysis. Four workers run independent route searches against the same full ridership inventory. Set workers in config.json under optimizer to tune concurrency. The runner defaults to four workers for network runs.
- `python run_project.py --all-routes --stage map` rebuilds just the map from routeall.xlsx. Use this after editing mapping/panel.js or mapping/panel.css. The builder embeds both into the static widget.
- `python run_project.py --route 50` still runs the full Damen pipeline. The resulting map substitutes this new Route 50 calculation into the last network workbook in memory. Rerun the full network after any input or global setting change to avoid mixing vintages. If the network workbook is absent this command builds a Route 50 view only.
- A single non-Damen route command produces a separate workbook. Rebuild the network to refresh the combined map. The supplied regression tests target the bundled default configuration.
- The older mapping/build_integration.py and mapping/build_impacts.py are retained for reference. Running them separately on this map is unsupported. Rebuild from mapping/base.html.gz with the runner instead.

## Readiness

All 123 route codes in the supplied weekday file completed. This is a 2025 screening scenario. Routes absent from weekday observations are outside its coverage. The optimization ranks configurations per route with a bounded search. It sees other routes when evaluating transfers but does not jointly choose their retained stops. Audit transfer continuity after combining decisions. Review unusual route patterns, branch and loop sequencing, pairing mismatches, high-ridership flags, and the 775 gap records labeled PRE_EXISTING_BARRIER_GAP before adoption. No gap was labeled OVER_LIMIT. Archived calculations can treat a pre-existing gap as an exception.

The current analytical models still use a Damen-only GTFS extract, north/south assumptions, specific stop aliases and exceptions, field observations and a route-specific chart template. Extending them requires a network feed, direction and pattern profiles, ID reconciliation, a documented calibration fallback for unobserved routes and generalized reports. No network travel-time or passenger-benefit estimates are implied by this map.
