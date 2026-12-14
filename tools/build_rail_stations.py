"""Usage: python tools/build_rail_stations.py google_transit.zip schedule.zip"""
import csv, io, sys, zipfile
from pathlib import Path

def extract(agency, path):
    with zipfile.ZipFile(path) as z, z.open("stops.txt") as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"), skipinitialspace=True):
            if agency == "CTA" and r["location_type"] != "1":
                continue
            yield [agency, r["stop_id"], r["stop_name"], float(r["stop_lat"]), float(r["stop_lon"])]

if __name__ == "__main__":
    cta, metra = sys.argv[1:]
    rows = []
    for agency, path in [("CTA", cta), ("Metra", metra)]:
        stations = list(extract(agency, path))
        if not stations:
            raise ValueError(agency)
        print(agency, len(stations))
        rows.extend(stations)
    with Path("data/gtfs/rail_stations.csv").open("w", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["agency","id","station","lat","lon"])
        writer.writerows(sorted(rows))
