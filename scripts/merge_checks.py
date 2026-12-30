#!/usr/bin/env python3
"""Fold every price-check log in data/checks/*.jsonl into data/sources/website_prices.json.

Each line of a check log is one observation of one property:
  {"id": "...", "min": 1234|null, "max": ..., "totalMin": ..., "sqftMin": ..., "sqftMax": ...,
   "url": "...", "website": "...", "note": "...", "checkedAt": "YYYY-MM-DD", "method": "..."}

Logs are append-only. For each property, the newest checkedAt wins (ties go to the later file/line).
A newer check with "min": null is kept: it means the site no longer shows a 1x1 price.
On the same day, though, a null line doesn't replace a priced one (a rerun that failed), unless its
method is "orchestrator review", which deliberately rejects a price.
Writes data/price_history.csv with every observation, so price changes stay visible over time.

Run:  python3 scripts/merge_checks.py     (build.py calls this automatically)
"""
import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = {"id"}


def load():
    rows = []
    for f in sorted((ROOT / "data" / "checks").glob("*.jsonl")):
        for n, line in enumerate(f.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                sys.exit(f"{f.name}:{n}: bad JSON ({e})")
            if not REQUIRED <= r.keys():
                sys.exit(f"{f.name}:{n}: missing {REQUIRED - r.keys()}")
            r["id"] = str(r["id"])
            r.setdefault("checkedAt", f.name[:10])
            r["_src"] = f.name
            rows.append(r)
    return rows


def main():
    rows = load()
    known = {p["id"] for p in json.loads((ROOT / "data/sources/apartmentratings.json").read_text())["properties"]}
    unknown = sorted({r["id"] for r in rows} - known)
    if unknown:
        print(f"warning: {len(unknown)} check(s) for ids not in apartmentratings.json: {unknown[:5]}")
    latest = {}
    for r in sorted(rows, key=lambda r: r["checkedAt"]):  # stable sort keeps file/line order on ties
        prev = latest.get(r["id"])
        if (prev and prev["checkedAt"] == r["checkedAt"] and prev.get("min") is not None
                and r.get("min") is None and r.get("method") != "orchestrator review"):
            continue
        latest[r["id"]] = r
    out = {pid: {k: v for k, v in r.items() if k not in ("id", "_src")} for pid, r in latest.items()}
    (ROOT / "data/sources/website_prices.json").write_text(json.dumps(out, indent=1))
    with open(ROOT / "data/price_history.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "checkedAt", "min", "max", "totalMin", "sqftMin", "sqftMax", "method", "url", "note", "log"])
        for r in sorted(rows, key=lambda r: (r["id"], r["checkedAt"])):
            w.writerow([r["id"], r["checkedAt"], r.get("min"), r.get("max"), r.get("totalMin"), r.get("sqftMin"),
                        r.get("sqftMax"), r.get("method", ""), r.get("url", ""), r.get("note", ""), r["_src"]])
    print(f"{len(rows)} checks -> {len(out)} properties with a website check")


if __name__ == "__main__":
    main()
