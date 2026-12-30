"""Properties the renter can't live in: age-restricted, or every unit income-restricted.

Driven only by data/sources/restrictions.json, so it survives a listing refresh and is reversed by editing that file.
Source data, check logs and price_history.csv keep these properties; lists, map and work packets leave them out.
income "some" and student housing are not excluded.
"""
import json
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "data/sources/restrictions.json"


def load():
    """{id: entry} from restrictions.json (the "_about" text is skipped)."""
    data = json.loads(FILE.read_text()) if FILE.exists() else {}
    return {k: v for k, v in data.items() if isinstance(v, dict)}


def excluded_ids():
    return {k for k, v in load().items() if "age" in v or v.get("income") == "all"}


def mixed_income_ids():
    """Kept properties with some restricted units, whose restricted rents must not become the price."""
    return {k for k, v in load().items() if v.get("income") == "some"} - excluded_ids()


def apply(props):
    """The properties (dicts with an 'id') that are not excluded."""
    out = excluded_ids()
    return [p for p in props if p["id"] not in out]
