#!/usr/bin/env python3
"""Script-only price pass: no model calls. Run before sending agents.

Reads structured data from each property's last verified price page: unit lists (SightMap widget,
Entrata, Greystar, Camden) and floor-plan "starting at" figures (schema.org JSON-LD, RentCafe).
Only exact 1 bed / 1 bath base rents are used. A reading is accepted only if it is close to the
last verified price (8% for unit lists, 3% otherwise); everything else is left for the
price-checker agents. A host that answers 403 is not requested again during the run.
Except with --backtest, properties that already have a check line dated today are skipped, so a
same-day rerun writes no duplicates.

  python3 scripts/quick_prices.py --days 7             # accept into data/checks/<date>_quick.jsonl
  python3 scripts/quick_prices.py --backtest           # compare readings with verified prices; writes nothing
Then:  python3 scripts/build.py && python3 scripts/todo.py --days 7 --split N   (only the misses remain)
"""
import argparse, collections, datetime as dt, gzip, json, re, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import exclusions

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
METHOD = "script (quick)"
RESTRICTED = re.compile(r"\bAFF|affordable|income|\bMFI\b|SMART", re.I)
# Sources that list real rentable units (--tol); anything else is a "starting at" figure (3%).
UNIT_SOURCES = {"sightmap", "entrata", "greystar", "camden"}
BLOCKED = set()  # hosts that answered 403 during this run


def get(url):
    host = urllib.parse.urlsplit(url).netloc
    if host in BLOCKED:
        raise urllib.error.HTTPError(url, 403, "host already refused", None, None)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 403:
            BLOCKED.update((host, urllib.parse.urlsplit(e.url or url).netloc))
        raise
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    return body.decode("utf-8", "replace")


def num(x):
    try:
        return float(str(x).replace(",", "").replace("$", ""))
    except ValueError:
        return None


def sightmap(page, url=""):
    """[(price, sqft)] for available 1x1 units, from every SightMap embedded on the page."""
    out = []
    for code in sorted(set(re.findall(r"sightmap\.com\\?/embed\\?/([a-z0-9]+)(?![a-z0-9.])", page + " " + url))):
        embed = get(f"https://sightmap.com/embed/{code}")
        apis = re.findall(r'https:\\?/\\?/sightmap\.com\\?/app\\?/api\\?/v1\\?/[a-z0-9]+\\?/sightmaps\\?/\d+', embed)
        for api in sorted({a.replace("\\", "") for a in apis}):
            d = json.loads(get(api))["data"]
            plans = {p["id"]: p for p in d.get("floor_plans", [])}
            for u in d.get("units", []):
                p = plans.get(u.get("floor_plan_id"), {})
                price = num(u.get("price"))
                if p.get("bedroom_count") == 1 and p.get("bathroom_count") == 1 and price:
                    if not RESTRICTED.search(json.dumps([p.get("name"), p.get("filter_label")])):
                        out.append((price, num(u.get("area"))))
    return out


def jsonld(page):
    """[(price, sqft)] from schema.org offers/floor plans that state exactly 1 bed and 1 bath."""
    out = []

    def walk(o, price=None):
        if isinstance(o, list):
            for x in o:
                walk(x, price)
        if not isinstance(o, dict):
            return
        spec = o.get("priceSpecification") if isinstance(o.get("priceSpecification"), dict) else {}
        price = num(o.get("price") or o.get("lowPrice") or spec.get("price") or spec.get("minPrice")) or price
        if (num(o.get("numberOfBedrooms")) == 1 and num(o.get("numberOfBathroomsTotal")) == 1 and price
                and not RESTRICTED.search(str(o.get("name")))):
            size = o.get("floorSize") or (o.get("accommodationFloorPlan") or {}).get("floorSize") or {}
            out.append((price, num(size.get("value")) if isinstance(size, dict) else None))
        for v in o.values():
            walk(v, price)

    for block in re.findall(r"(?s)<script[^>]*ld\+json[^>]*>(.*?)</script>", page):
        try:
            walk(json.loads(block))
        except (json.JSONDecodeError, AttributeError):
            pass
    return out


def entrata(page):
    """Server-rendered Entrata /models cards: exact "1 Bed | 1 Bath" heading, then the Base Rent of each unit."""
    out = []
    for card in page.split('class="model-list-content"')[1:]:
        title = re.search(r'class="model-title"[^>]*>(.*?)<', card)
        sub = re.search(r'class="model-subtitle"[^>]*>\s*1 Bed\s*\|\s*1 Bath(?=\s*[|<])(?:\s*\|\s*([\d,]+) Sq)?', card)
        if not sub or (title and RESTRICTED.search(title[1])):
            continue
        for v in re.findall(r'data-label="Base Rent"[^>]*>\s*<span[^>]*title="\$([\d,]+)"', card):
            out.append((num(v), num(sub[1])))
    return out


def greystar(page):
    """Greystar property pages embed the unit list (escaped JSON); minPrice is base rent."""
    text = page.replace('\\"', '"')

    def arrays(key):
        for m in re.finditer(f'"{key}":(?=\\[)', text):
            try:
                yield from json.JSONDecoder().raw_decode(text, m.end())[0]
            except json.JSONDecodeError:
                pass

    plans = {str(f.get("id")): f for f in arrays("floorplans") if isinstance(f, dict)}
    out = []
    for u in arrays("propertyUnits"):
        f = plans.get(str(u.get("floorPlanId")), {})
        if f.get("bedroomCount") == 1 and f.get("bathroomCount") == 1 and num(u.get("minPrice")):
            if not RESTRICTED.search(f"{f.get('label')} {u.get('floorPlanLabel')}"):
                out.append((num(u["minPrice"]), num(u.get("area"))))
    return out


def camden(page):
    """Camden __NEXT_DATA__: available apartments; monthlyRent is base rent (totalMonthlyRent has fees)."""
    m = re.search(r'(?s)<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page)
    if not m:
        return []
    out = []

    def walk(o):
        if isinstance(o, list):
            for x in o:
                walk(x)
        if isinstance(o, dict):
            if o.get("__typename") == "AvailableApartment" and str(o.get("bedrooms")) == "1" and str(o.get("bathrooms")) == "1":
                if num(o.get("monthlyRent")) and not RESTRICTED.search(str(o.get("name"))):
                    out.append((num(o["monthlyRent"]), num(o.get("squareFeet"))))
            for v in o.values():
                walk(v)

    walk(json.loads(m[1]).get("props", {}).get("pageProps", {}).get("suggestedFloorPlans"))
    return out


def ld_objects(page):
    """Every dict in every JSON-LD block."""
    stack = []
    for block in re.findall(r"(?s)<script[^>]*ld\+json[^>]*>(.*?)</script>", page):
        try:
            stack.append(json.loads(block))
        except json.JSONDecodeError:
            pass
    while stack:
        o = stack.pop()
        if isinstance(o, list):
            stack += o
        elif isinstance(o, dict):
            stack += o.values()
            yield o


def ldrefs(page):
    """JSON-LD offers that point by @id to a floor plan stating exactly 1 bed and 1 bath."""
    objs = list(ld_objects(page))
    plans = {o["@id"]: o for o in objs if o.get("@id") and "numberOfBedrooms" in o}
    out = []
    for o in objs:
        item = o.get("itemOffered")
        f = plans.get(item.get("@id")) if isinstance(item, dict) else None
        price = num(o.get("lowPrice") or o.get("price"))
        if f and price and num(f.get("numberOfBedrooms")) == 1 and num(f.get("numberOfBathroomsTotal")) == 1:
            if not RESTRICTED.search(str(f.get("name"))):
                size = f.get("floorSize") or {}
                out.append((price, num(size.get("value"))))
    return out


def rentcafe(page):
    """RentCafe floor-plan buttons (price), joined by plan name to JSON-LD (beds, full and half baths)."""
    plans = {o.get("name"): o for o in ld_objects(page) if o.get("@type") == "FloorPlan"}
    out = []
    for name, beds, sqft, price in re.findall(
            r'data-floorplan-name="([^"]*)" data-floorplan-size="(\d)" data-floorplan-sqft="([\d,]*)" data-floorplan-price="([\d,.]+)(?:\s*-\s*[\d,.]+)?"', page):
        f = plans.get(name, {})
        if (beds == "1" and num(f.get("numberOfBedrooms")) == 1 and num(f.get("numberOfFullBathrooms")) == 1
                and not f.get("numberOfPartialBathrooms") and not RESTRICTED.search(name) and num(price)):
            out.append((num(price), num(sqft)))  # "943 -1465" is a lease-term range: keep the low end
    return out


SOURCES = (("sightmap", sightmap), ("entrata", entrata), ("greystar", greystar), ("camden", camden),
           ("jsonld", jsonld), ("rentcafe", rentcafe), ("ldrefs", ldrefs))


def read(p):
    """-> (property, {source: reading}, error)"""
    url = p["verified"]["url"]
    try:
        page = get(url)
    except Exception as e:
        return p, {}, f"fetch: {type(e).__name__} {getattr(e, 'code', '')}".strip()
    res = {}
    for name, fn in SOURCES:
        try:
            found = sightmap(page, url) if fn is sightmap else fn(page)
            rows = [(v, s) for v, s in found if 700 <= v <= 8000]
        except Exception:
            continue
        if rows:
            sq = [s for _, s in rows if s and 350 <= s <= 1300]
            res[name] = {"min": round(min(r[0] for r in rows)), "max": round(max(r[0] for r in rows)),
                         "sqftMin": round(min(sq)) if sq else None, "sqftMax": round(max(sq)) if sq else None}
    return p, res, None if res else "no structured data"


def near(a, b, tol):
    return bool(a and b) and abs(a - b) / b <= tol


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7, help="only properties last checked more than this many days ago")
    ap.add_argument("--tol", type=float, default=0.08, help="max change from the verified min for unit-widget readings")
    ap.add_argument("--max-age", type=int, default=45, help="require an agent/human check at least this recent")
    ap.add_argument("--backtest", action="store_true")
    a = ap.parse_args()
    today = dt.date.today()
    apts = exclusions.apply(json.loads((ROOT / "data/apartments.json").read_text()))
    mixed = exclusions.mixed_income_ids()

    # Compare against the last agent/human check, never an earlier quick one, so small errors can't drift.
    anchor, done_today = {}, set()
    for f in sorted((ROOT / "data/checks").glob("*.jsonl")):
        for line in f.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if (r.get("checkedAt") or f.name)[:10] == today.isoformat():
                    done_today.add(str(r["id"]))
                if r.get("method") != METHOD and r.get("checkedAt", f.name[:10]) >= anchor.get(str(r["id"]), {}).get("checkedAt", ""):
                    anchor[str(r["id"])] = {**r, "checkedAt": r.get("checkedAt", f.name[:10])}

    todo = []
    for p in apts:
        ref, last = anchor.get(p["id"]), (p.get("verified") or {}).get("checkedAt", "")
        if not ref or not ref.get("min") or not ref.get("url"):
            continue
        if (today - dt.date.fromisoformat(ref["checkedAt"])).days > a.max_age:
            continue
        if a.backtest or (p["id"] not in done_today and last < (today - dt.timedelta(days=a.days)).isoformat()):
            todo.append({**p, "verified": ref})
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(read, todo))

    stats, accepted, wrong = collections.Counter(), [], []
    for p, res, err in results:
        ref = p["verified"]
        if err:
            stats[err] += 1
            continue
        stats["read"] += 1
        # JSON-LD is often a stale "starting at" figure, so it gets a tighter limit than live unit data.
        hit = next(((n, r) for n, r in res.items()
                    if near(r["min"], ref["min"], a.tol if n in UNIT_SOURCES else min(a.tol, 0.03))), None)
        # A RentCafe / by-reference "starting at" figure never overrules live units that disagree.
        units = UNIT_SOURCES & res.keys()
        if hit and hit[0] in ("rentcafe", "ldrefs") and units and not any(near(res[n]["min"], ref["min"], a.tol) for n in units):
            hit = None
        # If the verified min is a total-with-fees price, a base-rent reading is not comparable.
        total_only = ref.get("totalMin") == ref["min"] or re.search(r"(total|incl)[^.;]*(fees|monthly)", ref.get("note") or "", re.I) and not ref.get("totalMin")
        if hit and total_only and hit[1]["min"] != ref["min"]:
            hit = None
        # Mixed-income: a lower figure may be a restricted unit's rent, so an agent has to look.
        if hit and p["id"] in mixed and hit[1]["min"] < ref["min"]:
            hit = None
        if not hit:
            stats["differs -> agent"] += 1
            wrong.append((p["name"], ref["min"], {n: r["min"] for n, r in res.items()}))
            continue
        name, r = hit
        stats[f"accepted ({name})"] += 1
        stats["accepted"] += 1
        stats["accepted: min exact"] += r["min"] == ref["min"]
        line = {"id": p["id"], "min": r["min"], "max": r["max"], "sqftMin": r["sqftMin"] or ref.get("sqftMin"),
                "sqftMax": r["sqftMax"] or ref.get("sqftMax"), "url": ref["url"], "website": ref.get("website"),
                "note": f"Auto-read; note from {ref['checkedAt']} check: {ref['note']}" if ref.get("note") else None,
                "checkedAt": today.isoformat(), "method": METHOD}
        # The widgets often list only available units, so keep the verified max if the minimum is unchanged.
        if r["min"] == ref["min"]:
            line["max"] = ref.get("max")
            line["totalMin"] = ref.get("totalMin")
        accepted.append({k: v for k, v in line.items() if v is not None})

    print(f"{len(todo)} properties tried: {dict(stats)}")
    if a.backtest:
        for n, _ in SOURCES:
            pairs = [(x["name"], x["verified"]["min"], res[n]["min"]) for x, res, _ in results if n in res]
            tol = a.tol if n in UNIT_SOURCES else min(a.tol, 0.03)
            off = [w for w in pairs if not near(w[2], w[1], tol)]
            print(f"  [{n}] read {len(pairs)}, exact {sum(w[1] == w[2] for w in pairs)}, "
                  f"within tol {sum(near(w[2], w[1], tol) and w[1] != w[2] for w in pairs)}, differ {len(off)} {off}")
        for w in wrong:
            print("  differs:", *w)
    elif accepted:
        out = ROOT / "data/checks" / f"{today.isoformat()}_quick.jsonl"
        with out.open("a") as fh:
            fh.writelines(json.dumps(x) + "\n" for x in accepted)
        print(f"wrote {len(accepted)} -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
