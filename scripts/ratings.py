#!/usr/bin/env python3
"""Google Maps rating + review count for each apartment community (collected by `rating-checker` agents in the browser).

  python3 scripts/ratings.py --split 4        # write ratings packets for properties with no (or an old) rating
  python3 scripts/ratings.py                  # merge checks -> data/sources/google_ratings.json
  python3 scripts/ratings.py --review         # flag ambiguous / suspicious rows

No Google API or key is used: agents read the public rating shown on Google Maps, at low volume. Checks are append-only
(data/ratings/checks/*.jsonl, newest line per id wins). build.py attaches the result as `google` on each apartment.
Only the rating, the review count and the place URL are stored - no review text.
"""
import argparse, datetime, json
from pathlib import Path

import exclusions

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "data/ratings/checks"
OUT = ROOT / "data/sources/google_ratings.json"


def load_checks():
    rows = []
    for f in sorted(CHECKS.glob("*.jsonl")):
        for n, line in enumerate(f.read_text().splitlines(), 1):
            if line.strip():
                try:
                    r = json.loads(line)
                except ValueError:
                    print(f"skipping bad JSON line {f.name}:{n}")
                    continue
                r["_file"] = f.name
                rows.append(r)
    return rows


def valid(r):
    """A usable rating: 1.0-5.0, a non-negative integer count, and a confident match."""
    return (r.get("match") in ("exact", "probable") and isinstance(r.get("rating"), (int, float)) and 1 <= r["rating"] <= 5
            and isinstance(r.get("count"), int) and r["count"] >= 0)


def merge():
    best = {}
    for r in load_checks():  # files sorted by name (date first); later lines win, but a good row is never replaced by a failed one
        if not r.get("id"):
            continue
        old = best.get(r["id"])
        if old and valid(old) and not valid(r):
            continue
        best[r["id"]] = r
    out = {}
    for pid, r in best.items():
        if valid(r):
            out[pid] = {"rating": round(float(r["rating"]), 1), "count": r["count"], "url": r.get("url"), "match": r["match"],
                        "googleName": r.get("googleName"), "checkedAt": r.get("checkedAt"), "note": r.get("note") or ""}
    OUT.write_text(json.dumps(out, indent=1))
    print(f"{len(out)} properties with a Google rating ({len(best)} checked; the rest are ambiguous / not found / unrated)")
    return best, out


def split(n, days):
    apts = exclusions.apply(json.loads((ROOT / "data/apartments.json").read_text()))
    have = json.loads(OUT.read_text()) if OUT.exists() else {}
    cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    tried = {r["id"] for r in load_checks() if r.get("id") and r.get("checkedAt", "") >= cutoff}  # failed lookups aren't retried until stale
    todo = [a for a in apts if a["id"] not in tried and not (a["id"] in have and (have[a["id"]].get("checkedAt") or "") >= cutoff)]
    if not todo:
        print("nothing to check"); return
    d = ROOT / "data/todo"; d.mkdir(exist_ok=True)
    today = datetime.date.today().isoformat()
    tmpl = (ROOT / "prompts/rating_check_agent.md").read_text()
    for i in range(n):
        g = todo[i::n]
        if not g:
            continue
        gf, pf = d / f"ratings_group{i + 1}.json", d / f"ratings_prompt{i + 1}.md"
        gf.write_text(json.dumps([{k: a.get(k) for k in ("id", "name", "address", "city", "zip", "lat", "lng", "website", "phone")} for a in g], indent=1))
        of = CHECKS / f"{today}_agent{i + 1}.jsonl"
        pf.write_text(tmpl.replace("{{GROUP_FILE}}", str(gf)).replace("{{OUT_FILE}}", str(of)).replace("{{TODAY}}", today))
        print(f"packet {i + 1}: {len(g)} properties -> {gf.relative_to(ROOT)}, prompt {pf.relative_to(ROOT)}")


def review():
    apts = {a["id"]: a for a in json.loads((ROOT / "data/apartments.json").read_text())}
    best, out = merge()
    flags = []
    skip = exclusions.excluded_ids()
    apts = {pid: a for pid, a in apts.items() if pid not in skip}
    for pid, r in best.items():
        if pid in skip:
            continue
        a = apts.get(pid, {}); nm = a.get("name", pid)
        if r.get("match") in ("ambiguous", "none"):
            flags.append(f"{nm}: match={r['match']} - {r.get('note', '')[:100]}")
        elif valid(r):
            if r["count"] < 10:
                flags.append(f"{nm}: only {r['count']} Google reviews ({r['rating']})")
            st = a.get("stars")
            if st and abs(r["rating"] - st) >= 1.5:
                flags.append(f"{nm}: Google {r['rating']} vs ApartmentRatings {st} - check the match ({r.get('googleName')})")
        elif r.get("match") in ("exact", "probable"):
            flags.append(f"{nm}: matched but no usable rating - {r.get('note', '')[:80]}")
    missing = [a["name"] for pid, a in apts.items() if pid not in best]
    print(f"{len(flags)} flagged; {len(missing)} properties never checked")
    for f in flags:
        print("  -", f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", type=int, help="write N agent packets")
    ap.add_argument("--days", type=int, default=90, help="recheck ratings older than this (default 90)")
    ap.add_argument("--review", action="store_true")
    a = ap.parse_args()
    if a.split:
        split(a.split, a.days)
    elif a.review:
        review()
    else:
        merge()


if __name__ == "__main__":
    main()
