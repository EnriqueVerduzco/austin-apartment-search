# Austin Apartment Search

An interactive map of Austin, TX apartment communities rated B- or better on apartmentratings.com, with the current 1 bed / 1 bath rent from each community's own website, estimated monthly cost (specials, required fees, parking, utilities), Google Maps rating and review count, and distance to the nearest grocers (H-E-B, Trader Joe's, Whole Foods, Costco), gyms and EV chargers.

**Live map:** published with GitHub Pages from this repo (the root `index.html` redirects to `map/`). To publish your own copy: Settings → Pages → deploy from branch `main`, folder `/ (root)`.

To run it locally, open `map/index.html` in a browser (map tiles need an internet connection). You can also serve it with:

```
python3 -m http.server 8765 --directory map
```

## Optional: commute times to your workplace

The public map has no commute data. To add your own (kept on your machine, no API keys needed):

```
python3 scripts/commute.py --address "123 Main St, Austin, TX 78701"   # first run; add --label "Office" if you like
python3 scripts/build.py
```

Your address is saved in `data/commute_config.json`; results go to `data/sources/commute.json` and `map/commute.local.js`. All three are git-ignored, so they are never published. If `map/commute.local.js` is missing, the map simply hides the commute filter.

Commute times are **estimates**: free-flow drive time from OpenStreetMap routing (Valhalla, tolls avoided), times a rush-hour factor. The default factors (about ×1.3 for 8–9 AM, ×1.15 for 3–4 PM) are rough guesses for Austin, so tune them in `data/commute_config.json` for your city, then run `python3 scripts/commute.py --rescale` (no network). There is no live or predicted traffic.

`data/apartments.csv` is the spreadsheet version. Each row has the website, floor-plans link, price, sq ft and special.

How to refresh or extend the data, and which steps go to Opus or Sonnet agents: see **[CLAUDE.md](CLAUDE.md)**.

## Layout

| Path | What it is |
|---|---|
| `data/sources/apartmentratings.json` | apartmentratings.com "B's and above" for Austin: grades, coordinates, listed floor plans, specials, fees, websites |
| `data/checks/*.jsonl` | Append-only log of prices checked on each property's own website, one line per check |
| `data/sources/website_prices.json` | Generated: the newest check per property |
| `data/apartments.json` / `.csv`, `map/apartments.js` | Generated: merged dataset used by the map |
| `data/price_history.csv` | Generated: every check, so you can see prices move over time |
| `scripts/build.py` | Merges the checks and rebuilds everything. Run it after any data change |
| `scripts/todo.py` | Lists stale or unchecked properties and splits them into agent work packets |
| `scripts/review_checks.py` | Flags suspicious checks for review |
| `scripts/browser/*.js` | Saved in-browser scrapers (ApartmentRatings list, floor-plan finder, 1x1 extractor) |
| `scripts/import_apartmentratings.py` | Imports a fresh ApartmentRatings scrape and archives the old one |
| `scripts/commute.py`, `data/commute_config.example.json` | Optional, local-only: estimated weekday commute to your workplace (8–9 AM) and back (3–4 PM) |
| `scripts/ratings.py`, `data/ratings/` | Google Maps rating + review count per community (collected in the browser, no API key) |
| `prompts/price_check_agent.md` | Prompt template for price-check agents |
| `.claude/agents/` | Sonnet subagent definitions: `price-checker`, `listing-refresher` |

## Using the map

- **Shortlist:** tap the ☆ next to an apartment (or **Save** in its popup) to keep it. Add a private note in the popup. Tap **★ Saved** to see only your shortlist. Saved apartments and notes live in your browser only; they are never uploaded or part of the site.
- **Compare:** with two or more saved, tap **Compare** to see up to four side by side, with the best value in each row highlighted.
- **Share:** **Copy link** copies a link that restores your filters. If you are viewing your shortlist, the link shows exactly those apartments (without your notes); the person who opens it can save them all.
- **How sure are we?** Each apartment shows ✓ Verified, ◐ Mostly verified or ! Call to confirm. The last one means the rent, parking cost or fees are unknown or unconfirmed; the popup lists what to double-check and has a Call button with what to ask.

## Which price the map shows
1. The newest property-website check (`data/checks`).
2. Otherwise, the lowest 1 bed / **1 bath** floor plan listed on ApartmentRatings.
3. Otherwise, no price. The pin is grey and shows the grade instead.

## Website links
`website` is the community's official site with tracking parameters (`utm_*`, `rcstdid`) removed. If the listed link is dead, the community's RentCafe page is used instead. `floorPlansUrl` is the page where the price was checked.

## Grades
"B's and above" on ApartmentRatings means an epIQ score of 60 or higher (`/highly-rated/`). Inferred grade cut-offs: A+ 95, A 85, A- 80, B+ 75, B 65, B- 60.
