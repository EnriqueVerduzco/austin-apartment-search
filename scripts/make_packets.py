#!/usr/bin/env python3
"""Build work packets for `full-checker` agents: one website visit collects whatever each property is missing.

  python3 scripts/make_packets.py --split 6             # new properties + retries of anything incomplete
  python3 scripts/make_packets.py --split 4 --no-retry  # only properties never checked
  python3 scripts/make_packets.py --ids 123,456 --split 1

A property needs:
  "price"  - never website-checked, or the last check found no 1x1 price
  "costs"  - no cost check yet, or fees / parking still unknown
Skipped: 55+/60+ communities, fully income-restricted ones, and properties a check found to have no 1x1.
Writes data/todo/full_group{N}.json and full_prompt{N}.md (from prompts/full_check_agent.md).
Agents append to data/checks/<date>_full{N}.jsonl and data/costs/<date>_full{N}.jsonl.
"""
import argparse, datetime as dt, json, re, shutil
from pathlib import Path

import exclusions

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--split", type=int, default=4)
ap.add_argument("--no-retry", action="store_true")
ap.add_argument("--ids", default="")
ap.add_argument("--tag", default="full", help="packet/output name prefix, so batches don't collide")
ap.add_argument("--only", choices=["new", "retry"], help="only new properties, or only retries")
a = ap.parse_args()

apts = exclusions.apply(json.loads((ROOT / "data/apartments.json").read_text()))
mixed = exclusions.mixed_income_ids()
ids = set(filter(None, a.ids.split(",")))
NO_1X1 = re.compile(r"no 1 ?bed|no 1x1|only (lists )?2-bed|2-bed only|only studios|no market-rate 1x1", re.I)
today = dt.date.today().isoformat()

todo = []
for p in apts:
    r, v, c = p.get("restriction") or {}, p.get("verified") or {}, p.get("cost") or {}
    if not ids and (r.get("age") or r.get("student") or r.get("income") == "all" or NO_1X1.search(v.get("note") or "")):
        continue
    needs, why = [], []
    if ids and p["id"] in ids:
        needs = ["price", "costs"]; why.append("requested")
    else:
        if not v:
            needs.append("price"); why.append("new property")
        elif v.get("min") is None and not a.no_retry:
            needs.append("price"); why.append(f"last price check failed: {(v.get('note') or '')[:100]}")
        if not c.get("checkedAt"):
            needs.append("costs"); why.append("no cost check yet") if v else None
        elif c.get("incomplete") and not a.no_retry:
            needs.append("costs"); why.append(f"still unknown: {', '.join(c['incomplete'])}")
    if not needs:
        continue
    is_retry = any("failed" in w or "unknown" in w for w in why if w)
    if (a.only == "new" and is_retry) or (a.only == "retry" and not is_retry):
        continue
    todo.append({"id": p["id"], "name": p["name"], "website": p.get("website") or p.get("websiteListed", ""),
                 "floorPlansUrl": p.get("floorPlansUrl", ""), "arUrl": p["sources"][0]["url"],
                 "listedRent": (p.get("oneBedOneBath") or {}).get("min"), "listedSpecials": p.get("specials", [])[:2],
                 "listedFees": [f for f in p.get("mandatoryFees", []) if str(f.get("amt")) not in ("", "0", "0.00", "None")],
                 "listedParking": p.get("listedParking", []), "needs": needs,
                 **({"mixedIncome": True} if p["id"] in mixed else {}),
                 **({"retryReason": "; ".join(w for w in why if w)} if any("failed" in w or "unknown" in w for w in why if w) else {})})

print(f"{len(todo)} properties need work: "
      f"{sum('price' in t['needs'] for t in todo)} price, {sum('costs' in t['needs'] for t in todo)} costs, "
      f"{sum('retryReason' in t for t in todo)} retries")
d = ROOT / "data/todo"
for f in d.glob(f"{a.tag}_*"):
    f.unlink()
d.mkdir(parents=True, exist_ok=True)
tmpl = (ROOT / "prompts/full_check_agent.md").read_text()
n = min(a.split, len(todo)) or 0
for i in range(n):
    g = todo[i::n]
    gf = d / f"{a.tag}_group{i + 1}.json"
    gf.write_text(json.dumps(g, indent=1))
    (d / f"{a.tag}_prompt{i + 1}.md").write_text(
        tmpl.replace("{{GROUP_FILE}}", str(gf))
            .replace("{{OUT_PRICE}}", str(ROOT / "data/checks" / f"{today}_{a.tag}{i + 1}.jsonl"))
            .replace("{{OUT_COST}}", str(ROOT / "data/costs" / f"{today}_{a.tag}{i + 1}.jsonl"))
            .replace("{{TODAY}}", today))
    print(f"packet {i + 1}: {len(g)} properties")
