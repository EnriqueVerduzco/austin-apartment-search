# Plan: H-E-B and major gyms on the apartment map

Goal: show every H-E-B and every major-gym location near the 191 apartments, and for each apartment show how far the nearest H-E-B and the nearest gym of each brand are. Then you can filter, for example: "Crunch within 2 miles".

## Scope

- **Grocery:** H-E-B, including H-E-B plus! and Central Market (which H-E-B owns), plus Trader Joe's, Whole Foods Market and Costco (warehouses only). Added 2026-11-28 with `poi-checker` agents grocersA (Trader Joe's, Costco) and grocersB (Whole Foods); sources are in `SOURCES` in `scripts/pois.py`.
- **Major gyms (full-service membership chains):** Crunch Fitness, Planet Fitness, LA Fitness (including Esporta), Gold's Gym, Life Time, 24 Hour Fitness, Anytime Fitness, Fitness Connection and the YMCA of Austin.
- **Area:** the box around every apartment plus about 4 miles of margin. That's latitude 30.064–30.544 and longitude −98.074 to −97.527, which covers Austin, Pflugerville, Round Rock (south), Cedar Park, Leander (south), Lakeway, Bee Cave, Buda and Manor.
- **Out of scope:** boutique studios (yoga, barre, Orangetheory, F45, CrossFit) and apartment-complex gyms. They can be added later as more brands in the same format.

## Who does what

| Step | Who | Output |
|---|---|---|
| 1. Baseline: one OpenStreetMap Overpass query for H-E-B and fitness centres in the area, kept to the brands above | Opus (done, 2026-11-28) | `data/pois/osm_baseline.json`: 42 H-E-B, 46 gyms |
| 2. Verify each brand against its official store locator: confirm, add missing, mark closed | **3 Sonnet `poi-checker` agents**, one brand group each | `data/pois/checks/<date>_<group>.jsonl` |
| 3. Merge: the locators win, OpenStreetMap supplies coordinates, Nominatim geocodes any missing address | Opus: `scripts/pois.py` | `data/sources/pois.json` |
| 4. For each apartment, distance to the nearest H-E-B and nearest location of each gym brand | `scripts/pois.py` (straight-line miles) | `nearby` field in `data/apartments.json` |
| 5. Map layers, filters and list columns | Opus: `map/index.html` | toggle-able H-E-B and gym pins, "Near" filters, "H-E-B" and "Gym" columns |
| 6. Review: brand counts against the locators' totals, and any pin far from its address | Opus: `scripts/pois.py --review` | flags only |

### Sonnet agent packets (step 2)

| Agent | Brands | Official source to use |
|---|---|---|
| poi-1 | H-E-B / H-E-B plus! / Central Market | heb.com store locator (store pages list address, hours and lat/lng); centralmarket.com/stores |
| poi-2 | Crunch Fitness, Planet Fitness, Fitness Connection, 24 Hour Fitness | crunch.com/locations, planetfitness.com/gyms, fitnessconnection.com/gyms, 24hourfitness.com club locator |
| poi-3 | LA Fitness, Gold's Gym, Life Time, Anytime Fitness, YMCA of Austin | lafitness.com club locator, goldsgym.com/locations, lifetime.life/locations, anytimefitness.com/locations, austinymca.org/locations |

Each agent gets the baseline locations for its brands and returns one line per location:
`{"brand","name","address","city","zip","lat","lng","status":"confirmed|new|closed|not-on-locator","url","open24h":true|false|null,"note"}`.

## Rules

- The official locator is the source of truth. A baseline location that's missing from the locator is marked `not-on-locator`, which hides it from the map, rather than deleted.
- Coordinates come from the locator page when it shows them, otherwise from OpenStreetMap. Failing both, `pois.py` geocodes the street address with OpenStreetMap Nominatim, which is public business data.
- Distances are straight-line miles. That's enough to compare "close vs not". Drive times to H-E-B could be added later with the same Valhalla matrix used for commutes.

## Refreshing later

Re-run step 1, which is `python3 scripts/pois.py --baseline`, then steps 2–4. Brand lists live at the top of `scripts/pois.py`, so adding a brand means one entry there and one row in a packet.
