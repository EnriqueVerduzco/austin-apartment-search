#!/usr/bin/env python3
"""Turn cost checks (data/costs/*.jsonl) + data/cost_config.json into a monthly cost breakdown per property.

Used by build.py. The breakdown for a 1 bed / 1 bath is:
  effective rent  = base rent - (free weeks/months + $ off) spread over the lease   (special must apply to a 1x1)
  required fees   = recurring monthly fees every resident must pay (trash, valet, pest, amenity, tech package…)
  parking         = cost to park `cars` cars at the cheapest standard option
  utilities (est) = Austin 1BR averages, minus any item the property already bills as a required fee
  total           = effective rent + required fees + parking + utilities
Unknown pieces stay None, and the total is flagged 'incomplete' instead of guessing.
"""
import datetime, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEEKS_PER_MONTH = 52 / 12
TODAY = datetime.date.today().isoformat()


def load_checks():
    """Newest cost check per property id (logs are append-only; later checkedAt/file/line wins)."""
    rows = []
    for f in sorted((ROOT / "data/costs").glob("*.jsonl")):
        for line in f.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                r["id"] = str(r["id"])
                r.setdefault("checkedAt", f.name[:10])
                rows.append(r)
    # Field-level merge, oldest -> newest: a newer non-empty value replaces an older one,
    # but a retry that found less (null / empty) never erases what an earlier check found.
    def empty(v):
        return v is None or v == "" or v == [] or v == {}
    latest = {}
    for r in sorted(rows, key=lambda r: r["checkedAt"]):
        cur = latest.setdefault(r["id"], {})
        for k, v in r.items():
            if isinstance(v, dict) and isinstance(cur.get(k), dict):
                cur[k] = {**cur[k], **{kk: vv for kk, vv in v.items() if not empty(vv)}}
            elif not empty(v) or k not in cur:
                cur[k] = v
    return latest


def num(v):
    try:
        return float(str(v).replace("$", "").replace(",", "")) if v not in (None, "") else None
    except ValueError:
        return None


def breakdown(apt, check, cfg):
    rent = apt.get("price")
    out = {"rent": rent, "checkedAt": (check or {}).get("checkedAt"), "url": (check or {}).get("url")}
    if rent is None:
        return out
    check = check or {}

    # Rent may already be a "total monthly" price that includes required fees.
    v = apt.get("verified") or {}
    # The stored rent is base rent unless the price check recorded only a total-monthly figure.
    vmin, vtot = num(v.get("min")), num(v.get("totalMin"))
    if vtot is not None and vmin is not None:
        rent_is_total = vmin >= vtot
    else:
        rent_is_total = "total monthly" in (v.get("note") or "").lower() and "base" not in (v.get("note") or "").lower()
    # The cost agent may show "base $1,365 -> $1,383 incl. fees": if our stored rent is the post-arrow figure, fees are in it.
    incl = [num(x) for x in re.findall(r"(?:->|→)\s*\$([\d,]+)", check.get("note") or "")]
    if rent in incl:
        rent_is_total = True
    out["rentIncludesFees"] = rent_is_total

    # Effective rent after the move-in special.
    sp = check.get("special") or {}
    if sp.get("expires") and str(sp["expires"]) < TODAY:
        out["specialExpired"] = sp.get("expires")
        sp = {}
    lease = num(sp.get("leaseMonths")) or cfg["defaultLeaseMonths"]
    months_free = (num(sp.get("weeksFree")) or 0) / WEEKS_PER_MONTH + (num(sp.get("monthsFree")) or 0)
    dollars = num(sp.get("dollarsOff")) or 0
    applies = sp.get("appliesTo1x1")
    if sp and applies is not False and (months_free or dollars):
        months_free = min(months_free, lease)
        out["effectiveRent"] = round(rent - (rent * months_free + dollars) / lease)
        out["specialApplies"] = "yes" if applies else "maybe"  # None = 'select units'
    else:
        out["effectiveRent"] = rent
        out["specialApplies"] = "no" if sp else None
    if sp:
        out["special"] = {k: sp.get(k) for k in ("text", "weeksFree", "monthsFree", "dollarsOff", "leaseMonths", "conditions", "expires")}
        out["special"]["leaseMonthsAssumed"] = lease

    # Required monthly fees (skip if the advertised rent already includes them).
    fees, fee_cats = [], set()
    for f in check.get("fees") or []:
        amt = num(f.get("amount"))
        # Usage-based utility estimates are covered by the utilities estimate, not counted as fees.
        if re.search(r"\b(est\.?|estimated|usage|metered|variable)\b|\b(electric|gas)\b", (f.get("name") or "").lower()):
            continue
        if f.get("required") and (f.get("freq") or "monthly").lower().startswith("month"):
            fee_cats.add(f.get("category") or "other")
            if amt is not None:
                fees.append({"name": f.get("name"), "amount": amt, "category": f.get("category")})
    out["fees"] = fees
    if rent_is_total:
        out["feesTotal"] = 0
    elif fees:
        out["feesTotal"] = round(sum(f["amount"] for f in fees))
    elif vtot is not None and vmin is not None and vtot > vmin:
        # No itemised fees, but the site showed base and total: the difference is the required fees.
        out["feesTotal"] = round(vtot - vmin)
        out["fees"] = [{"name": "Required fees (total monthly − base rent)", "amount": out["feesTotal"], "category": "other"}]
    else:
        out["feesTotal"] = 0
    out["feesKnown"] = bool(check) or vtot is not None

    # Parking for N cars.
    p = check.get("parking") or {}
    first, second = num(p.get("firstCar")), num(p.get("secondCar"))
    # Policy (orchestrator, 2026-11-26): open/surface/unassigned parking with no listed price is free in practice
    # at Austin garden-style communities, so count it as $0 but label it "assumed free".
    ptext = " ".join(str(p.get(k) or "") for k in ("included", "options", "note")).lower()
    open_free = re.search(r"\b(open|surface|unassigned|first[- ]come|uncovered)\b", ptext) and not re.search(
        r"\b(open|surface|unassigned)[^;,.]{0,25}\$\s?[1-9]", ptext)
    # Only premium options priced (covered/carport/garage/reserved) and nothing says every space is paid:
    # standard open parking is the free default.
    premium_only = re.search(r"\b(covered|carport|garage|reserved)\b", ptext) and not re.search(
        r"\b(per (vehicle|car)|all (parking|spaces)|required|structured|parking garage only)\b", ptext)
    open_free = open_free or premium_only
    out["parkingAssumedFree"] = False
    if open_free:
        if first is None:
            first, out["parkingAssumedFree"] = 0, True
        if second is None:
            second, out["parkingAssumedFree"] = 0, True
    # Fallback: apartmentratings' structured parking fees (scraped with the listing).
    if first is None or second is None:
        lp = apt.get("listedParking") or []
        req = [num(x.get("amt")) for x in lp if (x.get("req") or "").lower().startswith("req") and num(x.get("amt"))]
        if req:
            first = first if first is not None else min(req)
            second = second if second is not None else min(req)
            out["parkingFromListing"] = True
        elif lp:  # only optional (premium) parking listed -> standard parking free
            first = 0 if first is None else first
            second = 0 if second is None else second
            out["parkingAssumedFree"] = True
            out.setdefault("parkingOptionsListing", "; ".join(f"{x.get('name')} ${x.get('amt')}" for x in lp if x.get("amt"))[:160])
    if cfg["cars"] == 1:
        second = 0
    out["parking"] = None if first is None or second is None else round(first + second)
    out["parkingOptions"] = p.get("options") or p.get("note") or p.get("included") or out.pop("parkingOptionsListing", None)

    # Utilities estimate, dropping anything the property already bills as a required fee.
    utils = []
    for key, u in cfg["utilities"].items():
        replaced = fee_cats & set(u.get("replacedByFeeCategories", []))
        if not replaced:
            utils.append({"name": u["label"], "amount": u["amount"]})
    out["utilities"] = utils
    out["utilitiesTotal"] = sum(u["amount"] for u in utils)

    parts = [out["effectiveRent"], out["feesTotal"], out["parking"], out["utilitiesTotal"]]
    out["total"] = round(sum(x or 0 for x in parts))
    out["incomplete"] = [n for n, x in zip(["fees", "parking"], [out["feesKnown"] or None, out["parking"]]) if x is None]
    return out


def apply(apartments):
    cfg = json.loads((ROOT / "data/cost_config.json").read_text())
    checks = load_checks()
    for a in apartments:
        a["cost"] = breakdown(a, checks.get(a["id"]), cfg)
    return cfg
