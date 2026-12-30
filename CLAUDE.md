# Austin apartment hunt — agent playbook

Goal: keep an accurate list of Austin, TX apartment communities rated B- or better on apartmentratings.com ("B's and above", `/tx/austin/highly-rated/`), with the
current **1 bed / 1 bath** rent from each community's own website, shown on `map/index.html`.

## Who does what (to save tokens)

**Opus (orchestrator, the main session)** handles judgment calls and anything new:
- Planning a run: `python3 scripts/todo.py --split N`, then starting N `price-checker` subagents.
- Reviewing results. Run `python3 scripts/review_checks.py --since <date>` and look only at the flagged rows. Re-check a flagged row yourself, or reject it by appending a corrected line to a new `data/checks/<date>_review.jsonl`.
- Escalations: a site format change (the import refuses, or the scrape JS breaks), adding a new data source, schema or map changes, deciding grade cut-offs.
- Talking to the user, including asking them to clear a Cloudflare "Verify you are human" check in the browser pane.

**Sonnet subagents** handle repetitive, scripted work. Their definitions live in `.claude/agents/`:
- `full-checker` (preferred): one visit per property collects whatever it is missing (price and/or costs). Packets come from `python3 scripts/make_packets.py --split N`, which covers new properties and retries anything incomplete. Give each agent the text of `data/todo/full_promptN.md`.
- `price-checker`: works through one packet of property websites and appends JSON lines to `data/checks/`. Give it the text of `data/todo/promptN.md`.
- `rating-checker`: looks up Google Maps ratings for one packet (see "Google ratings").
- `listing-refresher`: re-runs the apartmentratings.com scrape with the saved script and imports it.
- Use `model: sonnet` for these, and plain `Explore`/`general-purpose` with `model: sonnet` or `haiku` for simple lookups such as "find the official website of X".
- Rough sizing: about 15 properties per price-checker, at most 4–5 in parallel. They all share one browser and each opens its own tab.

## Data flow

```
apartmentratings.com --(listing-refresher: scripts/browser/scrape_apartmentratings.js)--> data/sources/apartmentratings.json
property websites    --(price-checker: scripts/browser/*.js)--> data/checks/<date>_<who>.jsonl   (append-only)
                                                                   | scripts/merge_checks.py (newest check per property wins)
                                                                   v
                                                         data/sources/website_prices.json
other sources (future) -----------------------------------> data/sources/<name>.json
                                   | scripts/build.py
                                   v
        data/apartments.json, data/apartments.csv, data/price_history.csv, map/apartments.js -> map/index.html
```

Never hand-edit anything that is generated (`website_prices.json`, `apartments.*`, `price_history.csv`, `map/apartments.js`).
To fix a value, append a new check line, with a later `checkedAt` or in a later file, and rebuild.

## Routine runs

| Task | Command / agent |
|---|---|
| Rebuild everything | `python3 scripts/build.py` |
| What needs a price check? | `python3 scripts/todo.py` (default: never checked or older than 14 days) |
| Price refresh (scheduled Mon + Thu, task `apartment-price-refresh`; use `--days 2`) | `python3 scripts/quick_prices.py --days 7` (no model calls) → `python3 scripts/build.py` → `python3 scripts/todo.py --days 7 --split N` (about 15 per packet, at most 4–5 agents at once) → `price-checker` agents with `data/todo/prompt{N}.md` → `python3 scripts/build.py` → `python3 scripts/review_checks.py --since <today>` |
| Monthly listing refresh | `listing-refresher` agent (the user may need to clear Cloudflare first) → `scripts/commute.py` → `scripts/todo.py --split N` for new properties |
| Offline helper (no browser) | `python3 scripts/fetch_sites.py <cache_dir>` then `python3 scripts/extract_site_prices.py <cache_dir>`. This gives candidates only, from about half the sites. Copy only the obviously right ones into a check log with `"method": "script"` |
| View the map | open `map/index.html`, or run `python3 -m http.server 8765 --directory map` (the `map` entry in `.claude/launch.json`) |

`quick_prices.py` reads the SightMap unit widget or JSON-LD on each last-verified price page and accepts only readings near the last agent check (8% / 3%, check no older than 45 days). Sites that return 403 or have no structured data go to agents; don't try to get around a block. `--backtest` writes nothing. Quick-pass lines have `"method": "script (quick)"`.

## Commute estimates (private, local-only)

The work address is personal, so it is never in the shared data. This repo is published, so keep it that way:
- `data/commute_config.json` (git-ignored) holds the user's work address, its cached coordinates and the rush-hour factors. `data/commute_config.example.json` is the committed template. If the private file is missing, `commute.py` exits with instructions.
- First run: `python3 scripts/commute.py --address "..."` (optionally `--label`). Then `python3 scripts/build.py`. Re-running with a different `--address` re-routes everything.
- `commute.py` routes any property that has no commute yet and writes `data/sources/commute.json` (git-ignored). `build.py` turns it into `map/commute.local.js` (git-ignored), which `map/index.html` loads if present. **`apartments.json`, `apartments.csv` and `apartments.js` never contain commute data**, because route distances could reveal the address. Never add commute fields to them.
- How the numbers are made: Valhalla (OpenStreetMap, tolls avoided) gives a free-flow drive time in one batched request each way. It is multiplied by the factors: default about ×1.3 for 8–9 AM to work and ×1.15 for 3–4 PM home.
- These are estimates, not live traffic. To calibrate, change the factors and run `python3 scripts/commute.py --rescale`, which makes no network calls.
- The address goes to OpenStreetMap Nominatim only once (then the cached coordinates are reused), and routes go to the public Valhalla server. No API keys are used or wanted.
- Sonnet can run this; it's mechanical. Changing the method is an Opus or user decision.
- Before publishing, check that nothing private is tracked: `git ls-files | grep -E "commute_config.json|commute.json|commute.local.js"` must print nothing.

## Grocers, gyms and EV chargers (see docs/POI_PLAN.md)

- `scripts/pois.py --baseline` pulls the grocers (H-E-B, Trader Joe's, Whole Foods Market, Costco) and the major gym brands (the list is at the top of the script) from OpenStreetMap. `--baseline --brands "A,B"` re-pulls only those brands and keeps the other rows.
- `scripts/pois.py --packet "Brand,Brand" --tag NAME` writes a `poi-checker` packet (`data/todo/poi_NAME_*`); to add a brand, add it to `BRANDS` (and `GROCERY` / `SOURCES` for grocers), pull its baseline, make a packet, run an agent, then merge.
- `poi-checker` Sonnet agents verify them against each brand's official locator. Their packets are `data/todo/poiN_prompt.md`, and their output goes to `data/pois/checks/*.jsonl`.
- `scripts/pois.py` merges everything into `data/sources/pois.json`. `--review` lists hidden and unverified rows.
- `build.py` adds `nearby` to each apartment: straight-line miles to the nearest location of each brand. The map groups brands by `group` (grocery / gym / ev) from `pois.json`.
- Rules: the official locator wins. A "not-on-locator" row is hidden only when the agent's source was complete; a partial source keeps it visible as unverified (osm-only). Pharmacy-only H-E-B sites are hidden. Missing coordinates are geocoded with Nominatim and cached.

## EV chargers (ChargePoint)

- Source: the DOE AFDC station API, which has port counts, DC-fast counts and hours. It moved from developer.nrel.gov to **developer.nlr.gov** in 2026; the old host no longer resolves. Refresh:
  `curl -o data/afdc/chargepoint_tx.json "https://developer.nlr.gov/api/alt-fuel-stations/v1.json?api_key=DEMO_KEY&fuel_type=ELEC&state=TX&ev_network=ChargePoint%20Network&status=E&limit=all"`
  then `python3 scripts/chargers.py --afdc data/afdc/chargepoint_tx.json`, `python3 scripts/pois.py` and `python3 scripts/build.py`.
- `chargers.py` keeps stations inside the map box and writes `data/sources/chargers.json`; `pois.py` merges them as the brand "ChargePoint".
- Fallback: `python3 scripts/chargers.py` with no arguments pulls from OpenStreetMap, which is less complete (257 vs 647 stations in Nov 2026).
- Private chargers and ones whose hours say employee/resident only are hidden. "On-site / next door" means within 0.1 mi. The DOE has no ChargePoint pricing; it's set per site in the ChargePoint app.

## Google ratings (no API, no key)

- `rating-checker` Sonnet agents open each community on Google Maps in the browser pane and record the star rating, review count and place URL (never review text). Prompt template: `prompts/rating_check_agent.md`; packets: `python3 scripts/ratings.py --split N` -> `data/todo/ratings_promptN.md`; output: `data/ratings/checks/<date>_agentN.jsonl` (append-only).
- `python3 scripts/ratings.py` merges to `data/sources/google_ratings.json` (newest check per id; a failed re-check never overwrites a good rating; only "exact"/"probable" matches with a 1-5 rating and a count are kept). `--review` flags ambiguous/unrated rows, tiny review counts, and Google-vs-ApartmentRatings gaps of 1.5+ stars. `build.py` attaches it as `google`; the map shows it and filters/sorts on it.
- If Google shows a CAPTCHA or "unusual traffic", the agent stops and the user decides; never solve it. Keep volume low (about 10 s between lookups). Refresh about every 90 days (`--split` skips fresh ones).
- Caveat: Google's terms restrict automated collection and storing of their content. This is low-volume, public-page, rating+count only, and kept in its own file (`data/sources/google_ratings.json`, `data/ratings/`) so it can be removed in one step. Revisit before wider publicity.

## Monthly cost model

`data/costs/*.jsonl` holds the cost checks from the `cost-checker` Sonnet agents (template: `prompts/cost_check_agent.md`). Each line records the property's move-in special, its required monthly fees and the cost of parking 2 cars. `scripts/costs.py` merges the newest check per property with `data/cost_config.json` (number of cars, lease length, Austin 1BR utility averages) and builds `cost`:

- effective rent = rent − (free weeks/months × rent + $ off) ÷ lease months. It only applies when the special can apply to a 1x1; "select units" is treated as *maybe*.
- required fees = recurring required monthly fees. They're skipped when the stored rent is already a total monthly price. If the fees aren't itemised, they're taken as total monthly price − base rent.
- parking = first car + second car at the cheapest standard option.
- utilities = estimates from the config. An estimate is dropped when the property bills that item as a required fee.
- total = the sum of the above. Unknown parts are listed in `incomplete`, never guessed.

Cost checks merge field by field (newer non-empty values win; a retry that found less never erases earlier data). Price checks: newest line per property wins. To overrule an agent, append a line with `"method": "orchestrator review"` to `data/checks/<date>_review.jsonl` and explain why in `note`. `restrictions.json` also supports `"student": true`; student housing is hidden with the 55+ filter.

To refresh: split the work into packets the way `todo.py` does (`data/todo/costs_groupN.json` + `costs_promptN.md`), run N `cost-checker` agents, then `build.py` and `review_checks.py`. The review flags fees over $250, parking over $300 and specials that cut rent by more than 25%.

## Check-line format (`data/checks/*.jsonl`)

`{"id","min","max","totalMin","sqftMin","sqftMax","url","website","note","checkedAt","method"}`. Only `id` is required.
- `min` / `max` cover exact 1 bed / 1 bath plans only. Use base rent, and put the total monthly price with required fees in `totalMin`.
- `"min": null` plus a `note` means the property was checked but shows no online price.
- `website`, when set, replaces the property's listed website in the map and data.

## Restrictions (Opus task)

`data/sources/restrictions.json` is curated by hand from the agents' notes. It is keyed by id: `{"age": "55+", "income": "all"|"some", "note": ...}`.
- When a review turns up a 55+/60+ community, or a property whose 1x1 units are all income-restricted, add it here and rebuild.
- `income: "all"` removes the listed price, because it would be an income-restricted rent.
- The map hides age-restricted communities by default.

## Adding a new source (Opus task)

Write a converter that outputs a JSON array to `data/sources/<source>.json`, e.g.
`[{"name","address","source","url","checkedAt","oneBedOneBath":{"min","max"}}]`.
`build.py` matches records to properties by street address and attaches them under `other`.
To bring in properties that aren't on ApartmentRatings, extend `build.py` (new ids, a `grade` of `null`) and add a filter to the map.

## Map behaviour to preserve (map/index.html)

- Shortlist, notes and the saved-only view use `localStorage` key `apt.shortlist.v1` only; never send them anywhere or write them into data files.
- Filter state is mirrored into the URL hash (`syncHash` / `applyHash`); a new filter needs an entry in `H_FIELDS` / `H_FLAGS` or `hashString` so links keep working. `#only=id,id` shows exactly those apartments.
- The confidence badge comes from `sure(a)` (levels 0 verified / 1 minor / 2 call). Assumed-free open parking and "select units" specials are deliberately not caveats; unknown parking, a listing-site rent, unknown fees and no price are.
- Leaflet rebuilds popup HTML after it opens, so popup behaviour must use one delegated listener on the popup container, not per-element handlers.

## Known facts / gotchas
- ApartmentRatings sits behind Cloudflare. curl gets a 403, and the browser needs the user to tick the check once per session.
- Filters: "A's and above" = `/top-rated/` (epIQ 80+), "B's and above" = `/highly-rated/` (epIQ 60+). Grade cut-offs (inferred from the grades the site shows): A+ 95, A 85, A- 80, B+ 75, B 65, B- 60. The listing-refresher should scrape `/highly-rated/`.
- The listing site's 1x1 prices come from the same property feeds and are usually close, but they can be off by 15% or more (e.g. Arboretum Oaks). The website price wins.
- Some listed websites only redirect to rentcafe.com's homepage. The community's RentCafe page (`rentcafe.com/apartments/tx/austin/<slug>/default.aspx`) is a reliable substitute.
- The listing site sometimes gives a placeholder pin (for example the downtown centre) instead of the real address. Fix those in `data/sources/location_overrides.json` (`{id: {lat, lng, note}}`), never in `apartmentratings.json`, which a refresh overwrites. `build.py` and `commute.py` apply it via `scripts/overrides.py`. Then re-route the fixed ones with `python3 scripts/commute.py --ids id1,id2`. After a listing refresh, compare each place's Google Maps coordinates (the `@lat,lng` in the rating check URLs) with its pin and add any that are over a mile off.
- Very low prices (under $700) are usually income-restricted units. Leave them out of min and mention them in note.
