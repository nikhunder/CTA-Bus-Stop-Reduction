# Rail transfer protection

The optimizer protects an entire grouped location before searching removal combinations if either check succeeds.

* The street or cross street mentions station, terminal, transit center, Metra or a CTA color followed by Line. The original broad keywords remain for compatibility.
* For each station, select the closest bus stop within 175 meters on each route in each direction. Include exact ties. Local and express routes qualify independently. The separate 75 m bus transfer rule and interlining exceptions cannot cancel rail protection.

The 175 m default is a screening choice. Western at the Forest Park branch is about 165 m from its station reference point. Change optimizer.rail-radius-m in config.json or pass --rail-radius-m to the optimizer. Zero disables only coordinate matching. Rerun both the network and any individual route workbooks used for map overrides after changing the settings.

Individual Stops and the map report the station, straight-line distance and source stop ID. A paired member can inherit protection. A blank RAIL_MATCH alongside PROTECTED_RAIL means the name alone qualified. Station points are proxies for entrances. Check barriers, long platforms, multiple entrances and inaccessible crossings before treating a match as a verified pedestrian connection. Separate bus stops serving other entrances may be missed.

## Refreshing station data

The bundled December 2026 snapshot uses CTA parent stations (location_type 1) and Metra commuter rail stops from stops.txt. These 2026 coordinates supplement the 2025 ridership inventory. They do not establish historical service. The schedule analysis still uses the separate project GTFS input.

From the repository root run

```sh
curl -fL https://www.transitchicago.com/downloads/sch_data/google_transit.zip -o google_transit.zip
curl -fL https://schedules.metrarail.com/gtfs/schedule.zip -o schedule.zip
python tools/build_rail_stations.py google_transit.zip schedule.zip
python run_project.py --all-routes --stage optimize
python run_project.py --route 50 --stage optimize
python run_project.py --route 50 --stage analysis
python run_project.py --all-routes --stage map
```

GTFS archive SHA-256 values for this release

```
ddbf306e6a57e419437fe01c4e865372f031c0a9626b93214b418457c21b72b4  google_transit.zip
0a5de21294b4a2d786f1106086e5deedd2bf1f485bde197fc6e710c35ec4f8d1  schedule.zip
```
