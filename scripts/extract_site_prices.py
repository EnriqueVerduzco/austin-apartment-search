#!/usr/bin/env python3
"""Best-effort extraction of 1 bed / 1 bath prices from cached property-website HTML.

Usage: python3 scripts/extract_site_prices.py <cache_dir>   (cache made by fetch_sites.py)
Prints candidates as JSON. Results are reviewed before they go into data/sources/website_prices.json.
"""
import json, re, sys, html
from pathlib import Path
from collections import defaultdict
import exclusions

cache = Path(sys.argv[1])
found = defaultdict(lambda: {"prices": [], "sqft": [], "how": set()})

ONE = r'"?(?:bedrooms|beds|bed|bedroom|numberOfBedrooms)"?\s*:\s*"?1(?:\.0)?"?'
BATH1 = r'"?(?:bathrooms|baths|bath|bathroom|numberOfBathrooms)"?\s*:\s*"?1(?:\.0+)?"?[,}]'
RENT = r'"(?:rent_min|minRent|min_rent|rentMin|lowPrice|price_min|minimumRent|rent|price|startingPrice|starting_price)"\s*:\s*"?\$?([0-9][0-9,]{2,5})'
SQFT = r'"(?:square_feet|sqft|squareFeet|sq_ft|minSqft|sqftMin|square_feet_min)"\s*:\s*"?([0-9]{3,4})'

skip = exclusions.excluded_ids()  # an older cache may still hold them
for f in cache.glob("*.html"):
    pid = f.name.split("_")[0]
    if pid in skip:
        continue
    raw = f.read_text(errors="replace").replace('\\"', '"').replace("\\/", "/")
    # 1) JSON objects describing a unit/floor plan with 1 bed and 1 bath
    for m in re.finditer(ONE, raw):
        win = raw[max(0, m.start() - 600): m.end() + 900]
        if not re.search(BATH1, win):
            continue
        # make sure the bath match is the closest bath key (not a neighbouring plan)
        baths = [b.group(0) for b in re.finditer(r'"?(?:bathrooms|baths)"?\s*:\s*"?([0-9.]+)', win)]
        if baths and not re.search(r'1(\.0+)?"?$', baths[0].rstrip(',}')):
            continue
        for r in re.findall(RENT, win)[:2]:
            v = int(r.replace(",", ""))
            if 600 <= v <= 8000:
                found[pid]["prices"].append(v); found[pid]["how"].add("json")
        for s in re.findall(SQFT, win)[:1]:
            found[pid]["sqft"].append(int(s))
    # 2) Visible text: "1 Bed ... 1 Bath ... $1,234"
    text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[^>]*>.*?</\1>", " ", raw)))
    text = re.sub(r"\s+", " ", text)
    for m in re.finditer(r"\b1\s*(?:Bed(?:room)?s?|BR|Bd)\b\W{0,6}(?:/|\||,|&)?\W{0,6}1(?:\.0)?\s*(?:Bath(?:room)?s?|BA)\b(.{0,160})", text, re.I):
        tail = m.group(1)
        if re.search(r"\b[2-4]\s*(?:Bed|BR)", tail[:60], re.I):
            tail = tail[:60]
        for p in re.findall(r"\$\s?([0-9],[0-9]{3}|[0-9]{3,4})(?!\s*(?:deposit|fee|app))", tail)[:1]:
            v = int(p.replace(",", ""))
            if 600 <= v <= 8000:
                found[pid]["prices"].append(v); found[pid]["how"].add("text")
        for s in re.findall(r"([0-9]{3,4})\s*(?:sq\.?\s*ft|SF|sqft)", tail, re.I)[:1]:
            found[pid]["sqft"].append(int(s))

out = {pid: {"min": min(v["prices"]), "max": max(v["prices"]), "n": len(v["prices"]),
             "sqftMin": min(v["sqft"]) if v["sqft"] else None, "how": sorted(v["how"])}
       for pid, v in found.items() if v["prices"]}
print(json.dumps(out, indent=1))
