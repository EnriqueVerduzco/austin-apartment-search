#!/usr/bin/env python3
"""Download each property's website + likely floor-plan pages into a cache dir for price extraction."""
import json, sys, subprocess, hashlib, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import exclusions
ROOT = Path(__file__).resolve().parent.parent
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
PATHS = ["", "floorplans", "floor-plans", "floorplans/", "floor-plans/", "floorplans.aspx", "apartments/tx/austin/floor-plans"]

def get(url):
    r = subprocess.run(["curl", "-sL", "--max-time", "25", "-A", UA, "-o", "-", "-w", "\n__STATUS__%{http_code} %{url_effective}", url], capture_output=True)
    body, _, tail = r.stdout.decode("utf-8", "replace").rpartition("\n__STATUS__")
    code, _, final = tail.partition(" ")
    return code, final, body

def one(a):
    w = a["website"]
    if not w: return a["id"], []
    if not w.startswith("http"): w = "http://" + w
    code, final, body = get(w)
    res = [(w, code, final, len(body))]
    (out / f"{a['id']}_home.html").write_text(body)
    base = re.match(r"https?://[^/?#]+", final or w).group(0) + "/"
    seen = set()
    for p in PATHS[1:]:
        u = base + p
        c, f, b = get(u)
        if c == "200" and len(b) > 5000 and f not in seen:
            seen.add(f)
            (out / f"{a['id']}_{hashlib.md5(f.encode()).hexdigest()[:6]}.html").write_text(b)
            res.append((u, c, f, len(b)))
    return a["id"], res

apts = exclusions.apply(json.load(open(ROOT / "data/apartments.json")))
with ThreadPoolExecutor(12) as ex:
    log = dict(ex.map(one, apts))
json.dump(log, open(out / "_log.json", "w"), indent=1)
