#!/usr/bin/env python3
"""Merge every source in data/sources/ into data/apartments.json and map/apartments.js.

Sources:
  data/sources/apartmentratings.json  - listings scraped from apartmentratings.com (base list)
  data/checks/*.jsonl                 - append-only price checks; folded into data/sources/website_prices.json
  data/sources/<anything>.json        - future sources (see README "Adding a source")

Run:  python3 scripts/build.py
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "sources"


def grade(epiq):
    # Cut-offs inferred from the letter grades shown on apartmentratings.com (A: 2026-11-26, B: 2026-11-27).
    if epiq >= 95: return "A+"
    if epiq >= 85: return "A"
    if epiq >= 80: return "A-"
    if epiq >= 75: return "B+"
    if epiq >= 65: return "B"
    if epiq >= 60: return "B-"
    return "C"


def num(v):
    try:
        return float(v) if v not in (None, "", "0", 0) else None
    except (TypeError, ValueError):
        return None


def is_1x1(fp):
    try:
        return float(fp["bd"]) == 1 and float(fp["ba"]) == 1
    except (TypeError, ValueError, KeyError):
        return False


TRACKING = re.compile(r"^(utm_|rcstdid$|referral$|switch_cls|id$)", re.I)
DEAD = re.compile(r"^https?://(www\.)?rentcafe\.com/?$|rentcafewebsite\.com", re.I)


def clean_url(u):
    """Normalise a property website: add scheme, drop tracking params and listing-site redirect paths."""
    u = (u or "").strip()
    if not u:
        return ""
    if not re.match(r"^https?://", u, re.I):
        u = "https://" + u
    base, _, query = u.partition("?")
    keep = [p for p in query.split("&") if p and not TRACKING.match(p.split("=")[0])]
    base = re.sub(r"/ils/\d+.*$", "/", base)  # '/ils/112/...' is a listing-site tracking path
    return base + ("?" + "&".join(keep) if keep else "")


def norm_key(name, address):
    return re.sub(r"[^a-z0-9]", "", (address or name).lower())[:24]


def main():
    import merge_checks
    merge_checks.main()
    ar = json.loads((SRC / "apartmentratings.json").read_text())
    import overrides
    fixed = overrides.apply(ar["properties"])  # hand-checked corrections for wrong scraped coordinates
    if fixed:
        print(f"{fixed} property locations corrected from data/sources/location_overrides.json")
    scraped_at = ar["scrapedAt"]
    out = {}
    for p in ar["properties"]:
        d = p.get("detail") or {}
        plans = [f for f in d.get("fp", []) if is_1x1(f)]
        mins = [num(f["min"]) for f in plans if num(f["min"])]
        maxs = [num(f["max"]) for f in plans if num(f["max"])]
        sqft = [num(f["sf"]) for f in plans if num(f["sf"])] + [num(f["sfx"]) for f in plans if num(f["sfx"])]
        one = None
        if mins:
            one = {
                "min": int(min(mins)), "max": int(max(maxs or mins)),
                "sqftMin": int(min(sqft)) if sqft else None, "sqftMax": int(max(sqft)) if sqft else None,
                "plans": [f"{f['n'].strip()} ({f['sf'] + ' sqft, ' if f['sf'] else ''}${f['min']}{'-' + f['max'] if f['max'] and f['max'] != f['min'] else ''})"
                          for f in plans if num(f["min"])],
                "unitsAvailable": sum(int(f["av"] or 0) for f in plans if str(f.get("av") or "").isdigit()),
                "source": "apartmentratings.com", "checkedAt": scraped_at,
            }
        out[p["id"]] = {
            "id": p["id"], "name": p["name"], "address": p["address"], "city": p["city"], "zip": p["zip"],
            "lat": p["lat"], "lng": p["lng"],
            "grade": grade(p["epiq"]), "epiq": round(p["epiq"], 1), "stars": p["stars"], "reviews": p["reviews"],
            "website": clean_url(d.get("website", "")), "websiteListed": d.get("website", ""), "phone": d.get("phone", ""), "management": d.get("mgmt", ""),
            "amenities": p.get("amen") or [], "tags": p.get("tags") or [],
            # the listing repeats one special per unit, so de-duplicate
            "specials": list(dict.fromkeys(s.strip() for s in (d.get("promo") or []) if s and s.strip())),
            "mandatoryFees": d.get("mandatory") or [],
            "listedParking": d.get("parking") or [],
            "bedsMin": p["bedsMin"], "bedsMax": p["bedsMax"],
            "listedRange": [p["priceMin"], p["priceMax"]],
            "listed1bdPlusFrom": p.get("price1bdPlus"),
            "oneBedOneBath": one,
            "verified": None,
            "sources": [{"name": "apartmentratings.com", "url": p["arUrl"], "checkedAt": scraped_at}],
        }

    # Prices checked on the property's own website override the listing-site price.
    wp = SRC / "website_prices.json"
    if wp.exists():
        for pid, v in json.loads(wp.read_text()).items():
            if pid in out:
                if v.get("website"):  # corrected/official site found while checking prices
                    out[pid]["website"] = clean_url(v["website"])
                out[pid]["verified"] = v
                out[pid]["sources"].append({"name": "property website", "url": v.get("url"), "checkedAt": v.get("checkedAt")})

    # Future sources: list of {name, address, lat, lng, oneBedOneBath:{min,max}, url, source, checkedAt}.
    for f in sorted(SRC.glob("*.json")):
        if f.name in ("apartmentratings.json", "website_prices.json", "restrictions.json", "commute.json"):
            continue
        idx = {norm_key(a["name"], a["address"]): a for a in out.values()}
        recs = json.loads(f.read_text())
        if not isinstance(recs, list):  # config-like sources (restrictions, commute, pois) are dicts, not listings
            continue
        for rec in recs:
            k = norm_key(rec.get("name"), rec.get("address"))
            if k in idx:
                idx[k].setdefault("other", []).append(rec)
                idx[k]["sources"].append({"name": rec.get("source", f.stem), "url": rec.get("url"), "checkedAt": rec.get("checkedAt")})

    # Commute data is private (it is derived from the user's work address), so it is NOT put into the shared outputs
    # (apartments.json/.csv, apartments.js). It goes to the git-ignored map/commute.local.js instead; see below.
    cm = SRC / "commute.json"
    commute = json.loads(cm.read_text()) if cm.exists() else {"properties": {}}

    # Google Maps rating + review count (scripts/ratings.py -> data/sources/google_ratings.json); None if not found.
    gr = SRC / "google_ratings.json"
    google = json.loads(gr.read_text()) if gr.exists() else {}
    for a in out.values():
        g = google.get(a["id"])
        a["google"] = {k: g[k] for k in ("rating", "count", "url", "match", "googleName", "checkedAt") if k in g} if g else None

    import exclusions
    restrictions = exclusions.load()
    # Age-restricted and fully income-restricted communities are left out of every output (source data keeps them).
    listed = exclusions.apply(out.values())
    print(f"{len(out) - len(listed)} age/income-restricted properties left out")
    out = {a["id"]: a for a in listed}
    for a in out.values():
        a["restriction"] = {k: v for k, v in restrictions.get(a["id"], {}).items() if k in ("age", "income", "student", "note")}
        if a["website"] and DEAD.search(a["website"]):
            # Listed link only redirects to rentcafe.com's home page; fall back to the page we priced from.
            a["website"] = (a["verified"] or {}).get("url", "")
        a["floorPlansUrl"] = (a["verified"] or {}).get("url") or ""
        v = a["verified"]
        if v and v.get("min"):
            a["price"], a["priceSource"] = v["min"], "website"
            if re.search(r"from apartmentratings|apartmentratings,? unconfirmed", v.get("note") or "", re.I):
                a["priceSource"] = "apartmentratings-unconfirmed"  # agent fell back to the listing site
        elif a["restriction"].get("income") == "all":
            a["price"], a["priceSource"] = None, None  # listed price is an income-restricted unit
        elif a["oneBedOneBath"]:
            # 'unconfirmed' = the property website was checked but showed no 1x1 price
            a["price"] = a["oneBedOneBath"]["min"]
            a["priceSource"] = "apartmentratings-unconfirmed" if v else "apartmentratings"
        else:
            a["price"], a["priceSource"] = None, None

    rows = sorted(out.values(), key=lambda a: -a["epiq"])
    import costs
    cost_cfg = costs.apply(rows)
    # Nearest H-E-B / gym of each brand (straight-line miles), from data/sources/pois.json (scripts/pois.py).
    pf = SRC / "pois.json"
    poi_data = json.loads(pf.read_text()) if pf.exists() else {"brands": {}, "pois": []}
    import pois as poimod
    for a in rows:
        a["nearby"] = poimod.nearby(a["lat"], a["lng"], poi_data["pois"])
    (ROOT / "data" / "apartments.json").write_text(json.dumps(rows, indent=1))
    (ROOT / "map" / "apartments.js").write_text(
        "// Generated by scripts/build.py - do not edit by hand\nwindow.APARTMENTS = " + json.dumps(rows) + ";\n"
        "window.POIS = " + json.dumps(poi_data) + ";\n"
        "window.COST_CONFIG = " + json.dumps({"cars": cost_cfg["cars"], "utilities": cost_cfg["utilities"]}) + ";\n")
    # Local-only commute layer (git-ignored). The map loads it if present; without it the commute UI is hidden.
    local = ROOT / "map" / "commute.local.js"
    if commute.get("destination"):
        dest = {"label": commute.get("label", "Work"), "address": commute.get("address", ""),
                "lat": commute["destination"][0], "lng": commute["destination"][1], "windows": commute.get("windows", {})}
        per = {pid: {k: c[k] for k in ("am", "pm", "miles") if k in c} for pid, c in commute["properties"].items()}
        local.write_text("// Generated by scripts/build.py from your private commute data - git-ignored, never publish\n"
                         "window.COMMUTE_DEST = " + json.dumps(dest) + ";\nwindow.COMMUTE = " + json.dumps(per) + ";\n")
        print(f"commute layer written to {local.relative_to(ROOT)} (local only)")
    elif local.exists():
        local.unlink()  # no commute data any more: don't leave a stale private file behind
    import csv
    with open(ROOT / "data" / "apartments.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["name", "grade", "epiq", "stars", "reviews", "google_rating", "google_reviews", "address", "zip", "1bd1ba_from", "1bd1ba_to",
                    "price_source", "sqft_min", "sqft_max", "age_restricted", "income_restricted",
                    "price_note", "effective_rent", "required_fees", "parking_2_cars", "utilities_est",
                    "total_monthly", "total_incomplete", "nearest_heb_mi", "nearest_major_gym", "special", "website", "floor_plans_url",
                    "apartmentratings_url", "phone", "lat", "lng"])
        for a in rows:
            one = a["verified"] if a["priceSource"] == "website" else a["oneBedOneBath"] or {}
            w.writerow([a["name"], a["grade"], a["epiq"], a["stars"], a["reviews"],
                        (a["google"] or {}).get("rating", ""), (a["google"] or {}).get("count", ""), a["address"], a["zip"],
                        a["price"] or "", one.get("max") or "", a["priceSource"] or "",
                        one.get("sqftMin") or "", one.get("sqftMax") or "",
                        a["restriction"].get("age", ""), a["restriction"].get("income", ""),
                        (a["verified"] or {}).get("note", ""),
                        a["cost"].get("effectiveRent", ""), a["cost"].get("feesTotal", ""),
                        "" if a["cost"].get("parking") is None else a["cost"]["parking"],
                        a["cost"].get("utilitiesTotal", ""), a["cost"].get("total", "") if a["price"] else "",
                        ",".join(a["cost"].get("incomplete", [])),
                        (a["nearby"].get("H-E-B") or {}).get("mi", ""),
                        (lambda g: f"{g[0]} {g[1]['mi']} mi" if g else "")(min(((b, v) for b, v in a["nearby"].items() if b != "H-E-B"), key=lambda bv: bv[1]["mi"], default=None)),
                        ((a["cost"].get("special") or {}).get("text") or (a["specials"] or [""])[0]),
                        a["website"], a["floorPlansUrl"], a["sources"][0]["url"], a["phone"], a["lat"], a["lng"]])

    priced = sum(1 for a in rows if a["price"])
    ver = sum(1 for a in rows if a["priceSource"] == "website")
    print(f"{len(rows)} properties, {priced} with a 1bd/1ba price ({ver} checked on the property website)")


if __name__ == "__main__":
    main()
