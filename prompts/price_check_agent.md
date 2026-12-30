Check current 1 bedroom / 1 bathroom rent on Austin, TX apartment communities' own websites.

INPUT: {{GROUP_FILE}} — JSON list of {id, name, website, lastPrice, why, lastGoodUrl?, lastFail?}. `website` may be empty, carry tracking params, or be dead.
OUTPUT: append one JSON line per property to {{OUT_FILE}} as soon as each is done (`cat >> file <<'EOF'`), so partial progress survives. Never edit any other file.

Line format — omit unknown fields, never guess numbers:
{"id":"<id>","min":1234,"max":1500,"totalMin":1290,"sqftMin":650,"sqftMax":800,"url":"<page the prices are on>","website":"<official homepage, only if better than the input one>","note":"lease term, specials, income-restricted plans, 'call for price'…","checkedAt":"{{TODAY}}","method":"browser (sonnet agent)"}

Rules
- min/max: lowest/highest advertised monthly rent across plans or units that are exactly 1 bed AND 1 bath. Exclude 1 bed/1.5 bath, studios, 2+ beds.
- Base rent and total-with-fees both shown → min = base, totalMin = total. Only the total shown → use it as min and say so in note.
- Income-restricted / affordable plans: leave out of min/max and mention them in note.
- `mixedIncome: true` → this community has restricted units: restricted/affordable unit rents never go in min/max.
- If the community is age-restricted (55+, 60+, senior), or every 1x1 is income-restricted, start the note with "RESTRICTION:" so the orchestrator can label it.
- 1x1 plans shown but no prices → {"id":…,"min":null,"url":…,"note":"call for price"}. Site unreachable → {"id":…,"min":null,"note":"could not check: <reason>"}.

- lastGoodUrl: try it first. lastFail: re-check briefly; if nothing changed, record that and move on. Still one line per property.
- Bridge and other "/models" sites show base rent plus a higher est. total: base → min, total → totalMin.
- Some sites list only the first units: open "View All" / next pages before recording min/max.

How to browse
- Use the built-in browser (mcp__Claude_Browser__*; if deferred, load with ToolSearch query "mcp__Claude_Browser__", max_results 40).
- Other agents share the browser. FIRST open your own tab with mcp__Claude_Browser__preview_start {url}, then pass that tabId on EVERY call. Never touch other tabs.
- Use mcp__Claude_Browser__browser_batch to run several steps per call. No screenshots unless stuck. Never log in, submit forms or solve CAPTCHAs.
- Recipe: navigate to the homepage → wait 3 s → run scripts/browser/goto_floorplans.js (Read it once, paste its code into javascript_tool) → wait 4 s → run scripts/browser/extract_1x1.js.
- If the extractor finds nothing: wait longer, use get_page_text, look for a "1 Bed" filter/tab, or try /floorplans, /floor-plans, /apartments.
- Fallbacks: (a) empty/dead site, or one that redirects to rentcafe.com's homepage or is behind a bot check → WebSearch (mode "standard") for the official site and put it in "website"; (b) many communities have a RentCafe page at https://www.rentcafe.com/apartments/tx/austin/<slug>/default.aspx listing "1 Bed / 1 Bath / N Sqft $X+" → use it and say "via RentCafe" in note.
- ALWAYS close your own tab (mcp__Claude_Browser__tabs_close {tabId}) when finished, including when you stop on a failure: agents share a tab limit.

Finish with a 3-line summary: how many properties got a price, which failed and why.
