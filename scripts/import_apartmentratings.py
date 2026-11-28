#!/usr/bin/env python3
"""Import the output of scripts/browser/scrape_apartmentratings.js into data/sources/apartmentratings.json.

  python3 -I scripts/import_apartmentratings.py <file>

<file> may be the plain JSON, or the tool-result file the browser tool saved (a JSON list of
{type,text} blocks whose text is the JSON string). The previous snapshot is kept in
data/sources/archive/ so listing changes can be compared later.
"""
import json, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
raw = Path(sys.argv[1]).read_text()
obj = json.loads(raw)
if isinstance(obj, list) and obj and isinstance(obj[0], dict) and "text" in obj[0]:
    obj, _ = json.JSONDecoder().raw_decode(obj[0]["text"])  # text = JSON string + trailing tool notes
if isinstance(obj, str):
    obj = json.loads(obj)

props = obj["properties"]
bad = [p["name"] for p in props if not (-99 < (p.get("lng") or 0) < -96 and 29 < (p.get("lat") or 0) < 32)]
bad += [p["name"] for p in props if not (0 < (p.get("epiq") or 0) <= 100)]
if bad or not props:
    sys.exit(f"Refusing import - field layout looks wrong ({len(bad)} bad rows, e.g. {bad[:3]}). "
             "The site format probably changed; see CLAUDE.md 'Escalate to the orchestrator'.")

dst = ROOT / "data/sources/apartmentratings.json"
if dst.exists():
    old = json.loads(dst.read_text())
    arch = ROOT / "data/sources/archive"; arch.mkdir(exist_ok=True)
    shutil.copy(dst, arch / f"apartmentratings_{old.get('scrapedAt', 'old')}.json")
    old_ids, new_ids = {p["id"] for p in old["properties"]}, {p["id"] for p in props}
    print(f"added {len(new_ids - old_ids)}, dropped {len(old_ids - new_ids)}")
    # A detail page that failed this time (rate limit) keeps the previous snapshot's details.
    prev = {p["id"]: p.get("detail") or {} for p in old["properties"]}
    kept = 0
    for p in props:
        if not p.get("detail") and prev.get(p["id"]):
            p["detail"], kept = prev[p["id"]], kept + 1
    if kept:
        print(f"kept previous details for {kept} properties whose detail page failed this time")
    missing = [p["name"] for p in props if not p.get("detail")]
    if missing:
        print(f"{len(missing)} properties have no details (re-run later or let agents fill them): {missing[:8]}")
dst.write_text(json.dumps(obj, indent=1))
print(f"imported {len(props)} properties scraped {obj.get('scrapedAt')}; now run: python3 scripts/build.py")
