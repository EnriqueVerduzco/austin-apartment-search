"""Hand-checked location corrections for properties whose scraped coordinates are wrong.

data/sources/location_overrides.json:  {"<property id>": {"lat": 30.1, "lng": -97.7, "note": "why"}}

The listing source sometimes gives a placeholder point (for example downtown Austin) instead of the real address, and a
fresh scrape would bring the bad value back, so corrections live here instead of in apartmentratings.json. Both build.py
and commute.py call apply() right after loading the scraped properties.
"""
import json
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "data/sources/location_overrides.json"


def load():
    return json.loads(FILE.read_text()) if FILE.exists() else {}


def apply(props):
    """Replace lat/lng on matching properties (a list of dicts with an 'id'); returns how many were changed."""
    ov, n = load(), 0
    for p in props:
        o = ov.get(p["id"])
        if o and "lat" in o and "lng" in o:
            p["lat"], p["lng"] = o["lat"], o["lng"]
            n += 1
    return n
