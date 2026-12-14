"""Isolate name and distance checks so one cannot mask a regression in the other."""
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "consolidation"))
from cta_stop_optimization import RAIL_RE, rail_matches

assert RAIL_RE.search("WESTERN & BLUE LINE (FOREST PARK)")
assert not RAIL_RE.search("LAWRENCE & RAVENSWOOD (EAST LEG)")
assert not RAIL_RE.search("WESTERN & BLUE ISLAND")
stops = pd.DataFrame([
    ("81", "West", "3788", 41.96891201, -87.67407702),
    ("81", "West", "2", 41.9694, -87.67407702),
    ("81", "East", "3", 41.9694, -87.67407702),
    ("49", "South", "8239", 41.87555885, -87.68644277),
    ("X49", "South", "8239", 41.87555885, -87.68644277),
], columns=["ROUTEA", "DIRECTION", "CTASTOPID", "LAT", "LON"])
assert not rail_matches(stops, 0)
assert set(rail_matches(stops, 100)) == {0}
assert set(rail_matches(stops, 175)) == {0, 2, 3, 4}
print("Rail names, radius and nearest stop by route and direction passed")
