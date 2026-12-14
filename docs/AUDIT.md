# Original repository migration audit

> Historical snapshot. The 55-removal result below predates both algorithm revisions. The neighbor update produced 61 removals on Route 50 and the grouped trigger produced 63. See [current methodology](METHODOLOGY.md) and [network results](NETWORK.md).

Both uploads are GitHub source snapshots without commit history. The original repository and the nested copy in the fork contain byte-identical cta_stop_optimization.py, cta_stop_cleanup.py, cta_stop_reduction.py, filter_gtfs_route.py and raw_data.csv. The optimizer embedded in the analysis ZIP also matches. No algorithm merge was needed.

| Source workbook | Removed out of 171 |
| --- | ---: |
| Standalone route50_optimized.xlsx | 55 |
| Nested fork route50_optimized.xlsx | 53 |
| Standalone V2 | 59 |
| Standalone notes | 53 |
| Test workbook in each repository | 61 |
| Default calculation at migration | 55 |

The nested workbook kept Damen & Belle Plaine northbound 8952 and southbound 8825. The fresh run removes both and matches every decision in the fork's analysis stops.csv. The archives do not establish why the older workbook differed. The new workflow uses the primary STOP_DECISION throughout. The map previously read the fixed 5% sensitivity column.

## Verification

Two independent optimizer runs produced identical cell values across all sheets. All 30 default analysis CSVs matched the supplied baseline by row and column with numeric tolerances of 1e-7 absolute or 1e-9 relative. Text must match exactly. The generated map contains 171 decision markers and three impact layers per comparison with 12 CTA and 55 proposed observations per metric. The no-CTA analysis completed separately with three proposed impact layers. Browser interaction, live deployment, other routes, optional cost files and a full system run were not verified. The regression check covers the default data and map structure. It does not independently validate model formulas or chart rendering.

## What moved

The root runner replaces manual ZIP handoffs. The raw schedule and field workbook are copied unchanged from the analysis inputs. The original archived optimizer workbook is replaced by fresh output. The GTFS utility is in tools. Map builders live in mapping. Static dependencies and tiles remain under map with their relative paths. The Pages workflow now targets that folder.

The original uploads retain the superseded combined cleanup script, duplicate workbooks, alternative exports, earlier GTFS extracts, development dependencies and temporary files. See source_inventory.csv for every input file with original path, byte count and ZIP CRC. No repository-wide license file was found. The original map credit and bundled asset notices remain. The package grants no new rights to redistribute data or tiles.
