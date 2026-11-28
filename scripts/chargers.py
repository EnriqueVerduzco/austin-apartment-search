#!/usr/bin/env python3
"""ChargePoint EV chargers for the map -> data/sources/chargers.json (merged by scripts/pois.py as brand "ChargePoint").

  python3 scripts/chargers.py                 # OpenStreetMap (retries across Overpass mirrors)
  python3 scripts/chargers.py --afdc FILE     # import a DOE AFDC alt-fuel-stations JSON (most complete; has port counts)

AFDC query (needs network access to developer.nrel.gov, DEMO_KEY is fine):
  https://developer.nrel.gov/api/alt-fuel-stations/v1.json?api_key=DEMO_KEY&fuel_type=ELEC&state=TX&ev_network=ChargePoint%20Network&status=E&limit=all
"""
import argparse, json, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/sources/chargers.json"
S, W, N, E = 30.064, -98.074, 30.544, -97.527
UA = "apartment-search-pois/1.0 (personal, low-volume)"
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter"]


def from_osm(tries=10, wait=60):
    q = f'[out:json][timeout:120];nwr["amenity"="charging_station"]({S},{W},{N},{E});out center tags;'
    for t in range(tries):
        for host in MIRRORS:
            try:
                req = urllib.request.Request(host, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": UA})
                els = json.load(urllib.request.urlopen(req, timeout=150))["elements"]
                print(f"ok via {host} (attempt {t + 1})")
                break
            except Exception as e:
                print(f"attempt {t + 1} {host}: {e}", flush=True)
        else:
            time.sleep(wait)
            continue
        break
    else:
        sys.exit("Overpass unavailable; try again later")
    rows = []
    for el in els:
        tg = el["tags"]
        if "chargepoint" not in " ".join(tg.get(k, "") for k in ("network", "operator", "brand", "name")).lower():
            continue
        lat = el.get("lat") or el.get("center", {}).get("lat"); lng = el.get("lon") or el.get("center", {}).get("lon")
        rows.append({"name": tg.get("name") or "ChargePoint", "address": " ".join(filter(None, [tg.get("addr:housenumber"), tg.get("addr:street")])),
                     "city": tg.get("addr:city", ""), "zip": tg.get("addr:postcode", ""), "lat": round(lat, 6), "lng": round(lng, 6),
                     "access": tg.get("access"), "ports": tg.get("capacity"), "dcFast": any(k.startswith("socket:") and ("ccs" in k or "chademo" in k) for k in tg),
                     "fee": tg.get("fee"), "source": "OpenStreetMap", "ref": f"{el['type']}/{el['id']}"})
    return rows


def from_afdc(path):
    j = json.loads(Path(path).read_text())
    rows = []
    for s in j.get("fuel_stations", j if isinstance(j, list) else []):
        if not (S <= s["latitude"] <= N and W <= s["longitude"] <= E):
            continue
        rows.append({"name": s["station_name"], "address": s["street_address"], "city": s["city"], "zip": s["zip"],
                     "lat": s["latitude"], "lng": s["longitude"], "access": s.get("access_code"),
                     "ports": (s.get("ev_level2_evse_num") or 0) + (s.get("ev_dc_fast_num") or 0), "dcFast": bool(s.get("ev_dc_fast_num")),
                     "fee": s.get("ev_pricing"), "hours": s.get("access_days_time"), "source": "DOE AFDC", "ref": f"afdc/{s['id']}"})
    return rows


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--afdc"); ap.add_argument("--tries", type=int, default=10)
    a = ap.parse_args()
    rows = from_afdc(a.afdc) if a.afdc else from_osm(a.tries)
    OUT.write_text(json.dumps({"brand": "ChargePoint", "fetchedAt": time.strftime("%Y-%m-%d"), "stations": rows}, indent=1))
    pub = sum(1 for r in rows if (r.get("access") or "public") in ("public", "yes", "customers", "permissive"))
    print(f"{len(rows)} ChargePoint stations in the area ({pub} public or unspecified access, {sum(r['dcFast'] for r in rows)} with DC fast)")


if __name__ == "__main__":
    main()
