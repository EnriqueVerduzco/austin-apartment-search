#!/usr/bin/env python3
"""H-E-B and major-gym locations for the map (see docs/POI_PLAN.md).

  python3 scripts/pois.py --baseline   # re-pull the OpenStreetMap baseline (data/pois/osm_baseline.json)
  python3 scripts/pois.py --baseline --brands "Trader Joe's,Costco"   # pull only these brands; other brands' rows are kept
  python3 scripts/pois.py --packet "Trader Joe's,Costco" --tag grocers # write an agent packet + prompt to data/todo/
  python3 scripts/pois.py              # merge baseline + agent checks -> data/sources/pois.json
  python3 scripts/pois.py --review     # brand counts and suspicious rows

Merge rules: official-locator checks (data/pois/checks/*.jsonl) win. 'closed' / 'not-on-locator' rows are hidden.
Baseline rows no agent mentioned stay visible with status 'osm-only'. Coordinates: check -> baseline -> Nominatim
geocode of the street address (cached in data/pois/geocode_cache.json). build.py computes distances from apartments.
"""
import argparse, json, math, re, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "data/pois"
UA = "apartment-search-pois/1.0 (personal, low-volume)"
BBOX = (30.064, -98.074, 30.544, -97.527)  # S, W, N, E: apartments + ~4 mi margin

# brand -> (regex on OSM brand/name, map colour, short label)
BRANDS = {
    "H-E-B": (r"^h-?e-?b\b|central market", "#dc2626", "HEB"),
    "Trader Joe's": (r"trader joe", "#991b1b", "TJ"),
    "Whole Foods Market": (r"whole foods", "#047857", "WF"),
    "Costco": (r"costco", "#0284c7", "Co"),
    "Crunch Fitness": (r"crunch", "#7c3aed", "Cr"),
    "Planet Fitness": (r"planet fitness", "#a21caf", "PF"),
    "LA Fitness": (r"\bla fitness|esporta", "#1d4ed8", "LA"),
    "Gold's Gym": (r"gold'?s gym", "#ca8a04", "G"),
    "Life Time": (r"^life ?time", "#0f172a", "LT"),
    "24 Hour Fitness": (r"24 hour fitness", "#ea580c", "24"),
    "Anytime Fitness": (r"anytime fitness", "#7e22ce", "AF"),
    "Fitness Connection": (r"fitness connection", "#0891b2", "FC"),
    "YMCA": (r"\bymca\b", "#be123c", "Y"),
    "ChargePoint": (r"chargepoint", "#16a34a", "⚡"),  # EV chargers: added from data/sources/chargers.json (scripts/chargers.py)
}

GROCERY = ["H-E-B", "Trader Joe's", "Whole Foods Market", "Costco"]  # shown under "Grocery" on the map
# Official store locators, used in agent packets (--packet).
SOURCES = {
    "H-E-B": "heb.com store locator (heb.com/store-locations), centralmarket.com/stores",
    "Trader Joe's": "traderjoes.com/home/store-locator (store pages list address, hours and coordinates)",
    "Whole Foods Market": "wholefoodsmarket.com/stores (state: Texas), plus each store's own page",
    "Costco": "costco.com/warehouse-locations (warehouses only; ignore gas stations, tire centers and business centers as separate rows)",
}


def group(brand):
    return "grocery" if brand in GROCERY else "ev" if brand == "ChargePoint" else "gym"


def http_json(url, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def baseline(only=None):
    """Pull OSM locations. With `only` (list of brand names) just those brands are re-pulled; others' rows are kept."""
    s, w, n, e = BBOX
    want = set(only) if only else set(BRANDS)
    parts = []
    if "H-E-B" in want:
        parts.append(f'''nwr["shop"="supermarket"]["brand"~"H-E-B|Central Market",i]({s},{w},{n},{e});
      nwr["shop"="supermarket"]["name"~"^H-?E-?B|Central Market",i]({s},{w},{n},{e});''')
    shops = "supermarket|wholesale|grocery|department_store|convenience"
    gro = [b for b in want if b in ("Trader Joe's", "Whole Foods Market", "Costco")]
    if gro:
        rx = "|".join(BRANDS[b][0] for b in gro)
        parts.append(f'''nwr["shop"~"{shops}"]["brand"~"{rx}",i]({s},{w},{n},{e});
      nwr["shop"~"{shops}"]["name"~"{rx}",i]({s},{w},{n},{e});''')
    if want & {b for b in BRANDS if group(b) == "gym"}:
        parts.append(f'''nwr["leisure"="fitness_centre"]({s},{w},{n},{e});
      nwr["leisure"="sports_centre"]["name"~"YMCA",i]({s},{w},{n},{e});''')
    q = "[out:json][timeout:90];(" + "\n".join(parts) + ");out center tags;"
    res = http_json("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode())
    out = []
    for el in res["elements"]:
        t = el["tags"]; nm = t.get("brand") or t.get("name") or ""
        lat = el.get("lat") or el.get("center", {}).get("lat"); lon = el.get("lon") or el.get("center", {}).get("lon")
        for b, (rx, _, _) in BRANDS.items():
            if b in want and (re.search(rx, nm, re.I) or re.search(rx, t.get("name", ""), re.I)):
                out.append({"brand": b, "name": t.get("name", nm),
                            "address": " ".join(filter(None, [t.get("addr:housenumber"), t.get("addr:street")])),
                            "city": t.get("addr:city", ""), "zip": t.get("addr:postcode", ""),
                            "lat": round(lat, 6), "lng": round(lon, 6), "osm": f"{el['type']}/{el['id']}",
                            "variant": "Central Market" if "central market" in nm.lower() else ("H-E-B plus!" if "plus" in nm.lower() else None)})
                break
    bf = P / "osm_baseline.json"
    if only and bf.exists():
        old = json.loads(bf.read_text())
        out = [r for r in old["pois"] if r["brand"] not in want] + out
    bf.write_text(json.dumps({"source": "OpenStreetMap Overpass", "fetchedAt": time.strftime("%Y-%m-%d"),
                              "bbox": BBOX, "brands": list(BRANDS), "pois": out}, indent=1))
    print(f"baseline: {len(out)} locations ({', '.join(f'{b} {sum(1 for r in out if r['brand'] == b)}' for b in BRANDS if b in want)})")


def packet(brands, tag):
    """Write data/todo/poi_<tag>_baseline.json + poi_<tag>_prompt.md for one poi-checker agent."""
    base = json.loads((P / "osm_baseline.json").read_text())["pois"]
    d = ROOT / "data/todo"; d.mkdir(exist_ok=True)
    bf, pf = d / f"poi_{tag}_baseline.json", d / f"poi_{tag}_prompt.md"
    bf.write_text(json.dumps([r for r in base if r["brand"] in brands], indent=1))
    out = P / "checks" / f"{time.strftime('%Y-%m-%d')}_poi_{tag}.jsonl"
    tmpl = (ROOT / "prompts/poi_check_agent.md").read_text()
    pf.write_text(tmpl.replace("{{BRANDS}}", ", ".join(brands)).replace("{{BASELINE_FILE}}", str(bf))
                  .replace("{{OUT_FILE}}", str(out)).replace("{{SOURCES}}", "; ".join(SOURCES.get(b, "the brand's official site") for b in brands)))
    print(f"packet {tag}: {sum(1 for r in base if r['brand'] in brands)} baseline rows -> {pf.relative_to(ROOT)}; output {out.relative_to(ROOT)}")


def geocode(addr, cache):
    if addr in cache:
        return cache[addr]
    q = urllib.parse.urlencode({"q": addr, "format": "json", "limit": 1, "countrycodes": "us"})
    res = http_json("https://nominatim.openstreetmap.org/search?" + q)
    time.sleep(1.1)  # Nominatim policy: max 1 request/second
    cache[addr] = [float(res[0]["lat"]), float(res[0]["lon"])] if res else None
    return cache[addr]


def miles(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def merge():
    base = json.loads((P / "osm_baseline.json").read_text())["pois"]
    by_osm = {b["osm"]: b for b in base}
    checks = []
    for f in sorted((P / "checks").glob("*.jsonl")):
        checks += [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    cache_f = P / "geocode_cache.json"
    cache = json.loads(cache_f.read_text()) if cache_f.exists() else {}
    mentioned, out, hidden = set(), [], []
    for c in checks:
        if c.get("brand") not in BRANDS:
            continue
        b = by_osm.get(c.get("osm") or "")
        if b:
            mentioned.add(b["osm"])
        row = {**(b or {}), **{k: v for k, v in c.items() if v not in (None, "")}}
        # "not on locator" only hides a location when the agent's source was complete; an incomplete
        # source (e.g. a partial sitemap) leaves it visible as unverified.
        if c.get("status") == "not-on-locator" and re.search(r"incomplete|lacks this location|would not load|not verified closed", c.get("note") or "", re.I):
            mentioned.discard((b or {}).get("osm"))
            continue  # the baseline loop below re-adds it as 'osm-only'
        if c.get("status") in ("closed", "not-on-locator") or re.search(r"pharmacy[- ]only|^h-?e-?b pharmacy", (c.get("name") or "") + " " + (c.get("note") or ""), re.I):
            hidden.append(row); continue
        if row.get("lat") is None or row.get("lng") is None:
            addr = ", ".join(filter(None, [row.get("address"), row.get("city") or "Austin", "TX", row.get("zip")]))
            ll = geocode(addr, cache) if row.get("address") else None
            if not ll:
                row["status"] = "no-coordinates"; hidden.append(row); continue
            row["lat"], row["lng"], row["geocoded"] = ll[0], ll[1], True
        out.append(row)
    for b in base:  # baseline rows no agent mentioned
        if b["osm"] not in mentioned:
            out.append({**b, "status": "osm-only"})
    s, w, n, e = BBOX
    out = [r for r in out if s <= r["lat"] <= n and w <= r["lng"] <= e]
    # de-duplicate: same brand within 0.1 mi -> keep the verified one
    rank = {"confirmed": 0, "new": 1, "osm-only": 2}
    out.sort(key=lambda r: rank.get(r.get("status"), 3))
    final = []
    for r in out:
        if any(f["brand"] == r["brand"] and miles((f["lat"], f["lng"]), (r["lat"], r["lng"])) < 0.1 for f in final):
            continue
        final.append(r)
    # EV chargers come from their own source file (DOE AFDC or OpenStreetMap), not from the store/gym checks.
    cf = ROOT / "data/sources/chargers.json"
    if cf.exists():
        for c in json.loads(cf.read_text())["stations"]:
            hrs = c.get("hours") or ""
            if s <= c["lat"] <= n and w <= c["lng"] <= e and (c.get("access") or "").lower() not in ("private", "no") \
                    and not re.search(r"employee|residents? only|tenants? only", hrs, re.I):
                final.append({**c, "brand": "ChargePoint", "status": "listed",
                              "open24h": True if re.search(r"24 hours", hrs, re.I) else (None if not hrs else False),
                              "note": "; ".join(filter(None, [f"access: {c['access']}" if c.get("access") else "", f"{c['ports']} ports" if c.get("ports") else "",
                                                             "DC fast" if c.get("dcFast") else "", f"pricing: {c['fee']}" if c.get("fee") else "",
                                                             f"hours: {hrs}" if hrs and not re.search(r"24 hours", hrs, re.I) else "",
                                                             f"source: {c.get('source')}"]))})
    for i, r in enumerate(final):
        r["id"] = f"poi{i}"
    cache_f.write_text(json.dumps(cache, indent=1))
    keep = ("id", "brand", "name", "address", "city", "zip", "lat", "lng", "status", "variant", "open24h", "url", "note")
    data = {"brands": {b: {"color": c, "label": l, "group": group(b)} for b, (_, c, l) in BRANDS.items()},
            "pois": [{k: r.get(k) for k in keep} for r in final], "hidden": len(hidden)}
    (ROOT / "data/sources/pois.json").write_text(json.dumps(data, indent=1))
    return data, hidden


def nearby(lat, lng, pois):
    """Nearest location per brand: {brand: {"mi": 1.2, "name": ..., "id": ...}}."""
    best = {}
    for p in pois:
        d = miles((lat, lng), (p["lat"], p["lng"]))
        if p["brand"] not in best or d < best[p["brand"]]["mi"]:
            best[p["brand"]] = {"mi": round(d, 1), "name": p["name"], "id": p["id"]}
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--review", action="store_true")
    ap.add_argument("--brands", help="with --baseline: comma-separated brands to re-pull (others kept)")
    ap.add_argument("--packet", help="comma-separated brands: write an agent packet for them and exit")
    ap.add_argument("--tag", default="packet")
    a = ap.parse_args()
    if a.packet:
        packet([b.strip() for b in a.packet.split(",")], a.tag)
        return
    if a.baseline:
        baseline([b.strip() for b in a.brands.split(",")] if a.brands else None)
    data, hidden = merge()
    from collections import Counter
    cnt = Counter((p["brand"], p["status"]) for p in data["pois"])
    print(f"{len(data['pois'])} visible locations, {len(hidden)} hidden (closed / not on locator / no coordinates)")
    for b in BRANDS:
        parts = {s: cnt[(b, s)] for s in ("confirmed", "new", "osm-only", "listed") if cnt[(b, s)]}
        print(f"  {b:20} {sum(parts.values()):3}  {parts}")
    if a.review:
        for h in hidden:
            print(f"  hidden: {h['brand']} | {h.get('name')} | {h.get('address')} | {h.get('status')}")
        osm_only = [p for p in data["pois"] if p["status"] == "osm-only"]
        for p in osm_only:
            print(f"  unverified (osm-only): {p['brand']} | {p['name']} | {p['address']}")


if __name__ == "__main__":
    main()
