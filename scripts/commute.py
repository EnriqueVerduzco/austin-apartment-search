#!/usr/bin/env python3
"""Estimate weekday driving commutes between every property and the destination in data/commute_config.json.

  python3 scripts/commute.py --address "123 Main St, Austin, TX 78701"   # first run: set YOUR destination (kept local)
  python3 scripts/commute.py            # route any property that has no commute yet (or all if the destination moved)
  python3 scripts/commute.py --all      # re-route everything
  python3 scripts/commute.py --rescale  # no network: just re-apply the rush-hour factors from the config

How: the destination is geocoded once with OpenStreetMap Nominatim, and the coordinates are cached in the config.
Drive time and distance come from Valhalla's matrix API with toll roads avoided (config avoidTolls), one batched
request set per direction (home->work mornings, work->home afternoons). Live traffic is NOT included, so each window multiplies the free-flow time by
the factors in the config. Results go to data/sources/commute.json; build.py turns them into map/commute.local.js.

PRIVACY: your destination lives in data/commute_config.json and the results in data/sources/commute.json and
map/commute.local.js. All three are git-ignored and never appear in the shared data files. data/commute_config.example.json
is the committed template. No API keys are needed.
"""
import argparse, json, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "data/commute_config.json"            # private, git-ignored
EXAMPLE = ROOT / "data/commute_config.example.json"  # committed template
OUT = ROOT / "data/sources/commute.json"
UA = "apartment-search-commute/1.0 (personal, low-volume)"
VALHALLA = "https://valhalla1.openstreetmap.de/"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def geocode(address):
    q = urllib.parse.urlencode({"q": address, "format": "json", "limit": 1, "countrycodes": "us"})
    res = get("https://nominatim.openstreetmap.org/search?" + q)
    if not res:
        sys.exit(f"Could not geocode {address!r}; set destination lat/lng in {CFG.name} by hand.")
    return float(res[0]["lat"]), float(res[0]["lon"]), res[0].get("display_name", "")


def table(dest, homes, direction, avoid_tolls=True):
    """Drive seconds/metres for each home in the given direction, via Valhalla's matrix API (tolls avoided)."""
    out = {}
    d = {"lat": dest[0], "lon": dest[1]}
    for i in range(0, len(homes), 40):
        batch = homes[i:i + 40]
        locs = [{"lat": h["lat"], "lon": h["lng"]} for h in batch]
        body = {"sources": locs, "targets": [d]} if direction == "to_destination" else {"sources": [d], "targets": locs}
        body.update(costing="auto", units="kilometers",
                    costing_options={"auto": {"use_tolls": 0.0 if avoid_tolls else 0.5}})
        req = urllib.request.Request(VALHALLA + "sources_to_targets", data=json.dumps(body).encode(),
                                     headers={"User-Agent": UA, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            res = json.load(r)
        m = res["sources_to_targets"]
        for k, h in enumerate(batch):
            cell = m[k][0] if direction == "to_destination" else m[0][k]
            out[h["id"]] = (cell.get("time"), (cell.get("distance") or 0) * 1000)
        time.sleep(1.5)  # be polite to the public demo server
    return out


def apply_factors(rows, cfg):
    for r in rows.values():
        for key, w in cfg["windows"].items():
            base = r.get(f"{key}FreeFlowSec")
            if base is None:
                continue
            r[key] = {"min": round(base * w["factor"] / 60), "low": round(base * w["low"] / 60),
                      "high": round(base * w["high"] / 60), "label": w["label"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--rescale", action="store_true")
    ap.add_argument("--ids", help="comma-separated property ids to re-route (for example after a location correction)")
    ap.add_argument("--address", help="set your destination (work) address; saved to the private data/commute_config.json")
    ap.add_argument("--label", help="name shown on the map for the destination (default: Work)")
    a = ap.parse_args()
    if not CFG.exists():
        if not a.address:
            sys.exit(f"No {CFG.relative_to(ROOT)} yet. Set your destination first:\n"
                     f'  python3 scripts/commute.py --address "123 Main St, Austin, TX 78701"\n'
                     f"(it is saved locally and never published; template: {EXAMPLE.relative_to(ROOT)})")
        CFG.write_text(EXAMPLE.read_text())
    cfg = json.loads(CFG.read_text())
    if a.address and a.address != cfg["destination"].get("address"):
        cfg["destination"].update(address=a.address, lat=None, lng=None)  # forces a fresh geocode + re-route
        CFG.write_text(json.dumps(cfg, indent=1))
    if a.label:
        cfg["destination"]["label"] = a.label
        CFG.write_text(json.dumps(cfg, indent=1))
    data = json.loads(OUT.read_text()) if OUT.exists() else {"destination": None, "properties": {}}
    rows = data["properties"]

    if not a.rescale:
        d = cfg["destination"]
        if d.get("lat") is None:
            d["lat"], d["lng"], name = geocode(d["address"])
            print(f"geocoded destination -> {d['lat']:.5f},{d['lng']:.5f} ({name[:80]})")
            CFG.write_text(json.dumps(cfg, indent=1))
        dest = (d["lat"], d["lng"])
        if data.get("destination") != [round(dest[0], 5), round(dest[1], 5)]:
            rows = {}  # destination changed: everything must be re-routed
        props = json.loads((ROOT / "data/sources/apartmentratings.json").read_text())["properties"]
        import overrides
        overrides.apply(props)  # use corrected coordinates where the scraped ones are wrong
        again = set((a.ids or "").split(","))
        homes = [p for p in props if a.all or p["id"] not in rows or p["id"] in again]
        if homes:
            print(f"routing {len(homes)} properties...")
            am = table(dest, homes, cfg["windows"]["am"]["direction"], cfg.get("avoidTolls", True))
            pm = table(dest, homes, cfg["windows"]["pm"]["direction"], cfg.get("avoidTolls", True))
            for h in homes:
                rows[h["id"]] = {"amFreeFlowSec": am[h["id"]][0], "amMeters": am[h["id"]][1],
                                 "pmFreeFlowSec": pm[h["id"]][0], "pmMeters": pm[h["id"]][1],
                                 "miles": round((am[h["id"]][1] or 0) / 1609.34, 1),
                                 "routedAt": time.strftime("%Y-%m-%d")}
        data["destination"] = [round(dest[0], 5), round(dest[1], 5)]

    apply_factors(rows, cfg)
    data.update(properties=rows, label=cfg["destination"]["label"], address=cfg["destination"]["address"],
                windows={k: w["label"] for k, w in cfg["windows"].items()})
    OUT.write_text(json.dumps(data, indent=1))
    ams = sorted(r["am"]["min"] for r in rows.values() if "am" in r)
    print(f"{len(rows)} properties with commutes; AM estimate median {ams[len(ams)//2]} min, range {ams[0]}-{ams[-1]} min")


if __name__ == "__main__":
    main()
