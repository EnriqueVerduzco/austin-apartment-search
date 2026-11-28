#!/usr/bin/env python3
"""Flag website price checks that need a second look, so the orchestrator reviews only the outliers.

  python3 scripts/review_checks.py            # all current checks
  python3 scripts/review_checks.py --since 2026-11-26

Flags: website min differs from the listing-site 1x1 price by >20%; min < $700 (often income-restricted);
max < min; sqft outside 350-1300; no price with no note; missing url.
Exit code 1 if anything is flagged.
"""
import argparse, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(); ap.add_argument("--since", default="")
a = ap.parse_args()

apts = {p["id"]: p for p in json.loads((ROOT / "data/apartments.json").read_text())}
wp = json.loads((ROOT / "data/sources/website_prices.json").read_text())
flags = []
for pid, v in wp.items():
    if v.get("checkedAt", "") < a.since:
        continue
    p = apts.get(pid, {"name": f"<unknown id {pid}>"})
    lst = (p.get("oneBedOneBath") or {}).get("min")
    mn, mx = v.get("min"), v.get("max")
    why = []
    if mn is None and not v.get("note"):
        why.append("no price and no note")
    if mn is not None:
        if mn < 700: why.append(f"min ${mn} < $700")
        if mx is not None and mx < mn: why.append("max < min")
        if lst and abs(mn - lst) / lst > 0.20: why.append(f"site ${mn} vs listing ${lst}")
    for k in ("sqftMin", "sqftMax"):
        if v.get(k) and not 350 <= v[k] <= 1300: why.append(f"{k}={v[k]}")
    if not v.get("url") and mn is not None: why.append("price without a source url")
    if why:
        flags.append((p["name"], pid, "; ".join(why), v.get("url", ""), v.get("note", "")))

# Cost checks (data/costs): flag numbers that are probably mis-read.
for p in apts.values():
    c = p.get("cost") or {}
    if not c.get("checkedAt") or c["checkedAt"] < a.since or p.get("price") is None:
        continue
    why = []
    if (c.get("feesTotal") or 0) > 250: why.append(f"fees ${c['feesTotal']}/mo")
    if (c.get("parking") or 0) > 300: why.append(f"parking ${c['parking']}/mo")
    if c.get("effectiveRent") and c["effectiveRent"] < 0.75 * p["price"]: why.append(f"special cuts rent >25% ({p['price']}->{c['effectiveRent']})")
    if why:
        flags.append((p["name"], p["id"], "COST: " + "; ".join(why), c.get("url") or "", (c.get("special") or {}).get("text") or ""))

for f in flags:
    print(f"- {f[0]} ({f[1]}): {f[2]}\n    {f[3]}\n    note: {f[4]}")
print(f"{len(flags)} flagged of {len(wp)} checks")
sys.exit(1 if flags else 0)
