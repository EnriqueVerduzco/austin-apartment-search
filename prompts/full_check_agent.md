For each Austin, TX apartment community in your packet, collect the current 1 bed / 1 bath rent AND its monthly costs (move-in special, required monthly fees, parking for 2 cars) in ONE visit to its website. The renter wants a 1 bed / 1 bath and has 2 cars.

INPUT: {{GROUP_FILE}}. It's a JSON list of {id, name, website, floorPlansUrl, arUrl, listedRent, listedSpecials, listedFees, listedParking, needs}.
- `needs` says what to collect for that property: "price", "costs" or both.
- The listed* fields come from apartmentratings.com and may be stale; confirm them on the property's own site.
- `retryReason`, if present, explains why an earlier attempt failed. Try a different route this time.

OUTPUT: two append-only files. Write each property's lines as soon as you finish it (`cat >> file <<'EOF'`). Never edit any other file.
- PRICE line → {{OUT_PRICE}}  (only if `needs` includes "price")
  {"id":"<id>","min":1234,"max":1500,"totalMin":1290,"sqftMin":650,"sqftMax":800,"url":"<page the prices are on>","website":"<official homepage, only if better than the input one>","note":"lease term, income-restricted plans, 'call for price'…","checkedAt":"{{TODAY}}","method":"browser (sonnet agent)"}
- COST line → {{OUT_COST}}  (only if `needs` includes "costs")
  {"id":"<id>","checkedAt":"{{TODAY}}","url":"<main page you used>",
   "special":{"text":"<verbatim, short>","appliesTo1x1":true|false|null,"weeksFree":8|null,"monthsFree":null,"dollarsOff":null,"leaseMonths":12|null,"conditions":"select units / move in by …","expires":"YYYY-MM-DD"|null} | null,
   "fees":[{"name":"Trash","amount":25,"freq":"monthly","required":true,"category":"trash|valet-trash|pest|amenity|tech-package|internet|cable|water-sewer|utility-admin|renters-insurance|other"}],
   "parking":{"included":"…"|null,"firstCar":0|null,"secondCar":35|null,"options":"surface free; covered $35; garage $125","note":""},
   "oneTime":{"application":75|null,"admin":250|null,"deposit":"…"|null},
   "priceIncludesFees":true|false|null,
   "note":"anything that changes the monthly cost"}

Rules (use null for unknown values and never guess a number):
- Rent min/max: the lowest and highest advertised monthly rent across plans or units that are exactly 1 bed AND 1 bath. Exclude 1 bed/1.5 bath, studios and 2+ beds. If both base rent and a total with fees are shown, use base rent for min and the total for totalMin. If only the total is shown, use it as min and say "total monthly" in note. Leave income-restricted or affordable plans out of min/max and name them in note. If 1x1 plans show no price, write "min":null with a note. If the site is unreachable, write "min":null with note "could not check: <reason>".
- `mixedIncome: true` → this community has restricted units: restricted/affordable unit rents never go in min/max.
- If the community is age-restricted (55+, 60+, senior) or every 1x1 is income-restricted, start BOTH notes with "RESTRICTION:".
- special: the best current move-in special a 1x1 can get. "1 month free" → monthsFree 1; "6 weeks free" → weeksFree 6; "$500 off" → dollarsOff 500. Set appliesTo1x1 false if it's for other plans only, and null if it says "select units".
- fees: only recurring monthly charges every resident must pay (trash, valet trash, pest, amenity, tech/internet bundle, flat water/sewer, utility admin, required renter's-insurance minimum). Usage-based utilities (metered or RUBS water, electric, gas) are NOT fees: mention them in note only.
- parking: the monthly cost for 2 cars at the cheapest standard option. If open or surface parking is free or unassigned, write firstCar 0 and secondCar 0. Put covered and garage prices in options. If the site only prices premium parking and says nothing about open parking, write firstCar null and secondCar null, list the options, and say so in note.
- priceIncludesFees: true if the rent you recorded already includes required fees (a "Total Monthly Leasing Price").

Where to look
- Prices and fees are usually on the Floor plans page. The "Calculate my costs" / cost estimator pop-up shows base rent, total monthly and fees; a RentCafe estimator can be opened directly from its iframe src (rentcafe.com/rentestimator/...). Recurring fees sometimes appear under "Move-in costs" as "Next month's …": count those as monthly.
- Also check pages titled Fees, Pricing, Parking, Amenities or FAQ, the homepage specials banner, and the community's RentCafe page (rentcafe.com/apartments/tx/austin/<slug>/default.aspx).
- arUrl, the apartmentratings page, lists fees and parking near the bottom. Use it only as a fallback, and mark the note "from apartmentratings, unconfirmed".
- If the website is empty, dead or blocked, find the official site with WebSearch (mode "standard") and put it in "website".
- Spend no more than about 4 minutes per property.

How to browse
- Use the built-in browser (mcp__Claude_Browser__*). If deferred, load the tools with a ToolSearch query of "mcp__Claude_Browser__" and max_results 40.
- Other agents share this browser. FIRST create your own tab with mcp__Claude_Browser__tabs_create, then navigate it and pass that tabId on EVERY call. Never use another tab. Close your tab when done.
- Use mcp__Claude_Browser__browser_batch for several steps per call. For prices, run the code in scripts/browser/goto_floorplans.js and then scripts/browser/extract_1x1.js (Read them once). For costs, use small text extracts like `[...document.body.innerText.matchAll(/.{0,80}(fee|parking|garage|covered|trash|pest|amenity|weeks? free|months? free|special).{0,80}/gi)].map(m=>m[0]).slice(0,40)`. No screenshots unless stuck.
- Never log in, submit forms, start applications or solve CAPTCHAs. Opening a pop-up by clicking it is fine.

Finish with a 4-line summary: how many are complete, which failed and why, any RESTRICTION found, and any patterns you noticed.
