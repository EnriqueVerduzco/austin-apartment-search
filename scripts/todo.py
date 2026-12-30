#!/usr/bin/env python3
"""List properties whose 1bd/1ba price needs a (re)check on the property website, and split them into
work packets for parallel agents.

  python3 scripts/todo.py                    # show what needs checking (never checked, or older than 14 days)
  python3 scripts/todo.py --days 7 --split 4 # write data/todo/group{1..4}.json + ready-to-paste agent prompts
  python3 scripts/todo.py --ids 512401811078717,78705 --split 1   # re-check specific properties
  python3 scripts/todo.py --all --split 4    # re-check everything

Each packet's prompt (data/todo/prompt{N}.md) is prompts/price_check_agent.md with the paths filled in.
Agents append results to data/checks/<date>_agent{N}.jsonl; then run scripts/build.py.
Properties with a check line dated today are skipped (unless --ids/--all), so a same-day rerun before
build.py doesn't check them twice. Packets carry lastGoodUrl / lastFail from earlier checks.
"""
import argparse, datetime as dt, json
from pathlib import Path

import exclusions
from merge_checks import load

ROOT = Path(__file__).resolve().parent.parent

ap = argparse.ArgumentParser()
ap.add_argument("--days", type=int, default=14, help="re-check if the last website check is older than this")
ap.add_argument("--split", type=int, default=0, help="write N work packets for agents")
ap.add_argument("--ids", default="", help="comma-separated ids to check regardless of age")
ap.add_argument("--all", action="store_true")
ap.add_argument("--retry-failed", action="store_true", help="also include properties whose last check had no price")
a = ap.parse_args()

apts = exclusions.apply(json.loads((ROOT / "data/apartments.json").read_text()))
mixed = exclusions.mixed_income_ids()
today = dt.date.today()
cutoff = (today - dt.timedelta(days=a.days)).isoformat()
ids = set(filter(None, a.ids.split(",")))

checks = {}
for r in sorted(load(), key=lambda r: r["checkedAt"]):
    checks.setdefault(r["id"], []).append(r)

todo = []
for p in apts:
    hist = checks.get(p["id"], [])
    if not (a.all or p["id"] in ids) and hist and hist[-1]["checkedAt"] == today.isoformat():
        continue
    v = p.get("verified") or {}
    why = None
    if a.all or p["id"] in ids:
        why = "requested"
    elif not v:
        why = "never checked"
    elif v.get("checkedAt", "") < cutoff:
        why = f"stale ({v.get('checkedAt')})"
    elif a.retry_failed and v.get("min") is None:
        why = "last check had no price"
    if why:
        site = next((r["website"] for r in reversed(hist) if r.get("website")), None)
        t = {"id": p["id"], "name": p["name"], "website": site or p.get("websiteListed") or p.get("website", ""),
             "lastPrice": p.get("price"), "why": why}
        if p["id"] in mixed:
            t["mixedIncome"] = True
        good = next((r["url"] for r in reversed(hist) if r.get("min") is not None and r.get("url")), None)
        if good:
            t["lastGoodUrl"] = good
        if hist and hist[-1].get("min") is None:
            t["lastFail"] = f'{hist[-1]["checkedAt"]}: {(hist[-1].get("note") or "no price")[:200]}'
        todo.append(t)

print(f"{len(todo)} of {len(apts)} properties need a check")
for t in todo:
    print(f"  {t['id']:>20}  {t['name'][:40]:40}  {t['why']}")

if a.split and todo:
    d = ROOT / "data/todo"
    d.mkdir(parents=True, exist_ok=True)
    for f in [*d.glob("group*.json"), *d.glob("prompt*.md")]:  # only this script's own packets
        f.unlink()
    tmpl = (ROOT / "prompts/price_check_agent.md").read_text()
    for i in range(min(a.split, len(todo))):
        g = todo[i::a.split]
        gf = d / f"group{i + 1}.json"
        of = ROOT / "data/checks" / f"{today.isoformat()}_agent{i + 1}.jsonl"
        gf.write_text(json.dumps(g, indent=1))
        (d / f"prompt{i + 1}.md").write_text(
            tmpl.replace("{{GROUP_FILE}}", str(gf)).replace("{{OUT_FILE}}", str(of))
                .replace("{{TODAY}}", today.isoformat()))
        print(f"packet {i + 1}: {len(g)} properties -> {gf.relative_to(ROOT)}, prompt in data/todo/prompt{i + 1}.md")
