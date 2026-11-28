Collect move-in specials, required monthly fees and parking costs for Austin, TX apartment communities. The renter wants a 1 bed / 1 bath and needs parking for 2 cars.

INPUT: {{GROUP_FILE}}. It's a JSON list of {id, name, website, floorPlansUrl, arUrl, rent, listedSpecials, listedFees}. `listedSpecials` and `listedFees` come from apartmentratings.com and may be stale. Confirm them on the property's own site.
OUTPUT: append one JSON line per property to {{OUT_FILE}} as soon as each is done (`cat >> file <<'EOF'`). Never edit any other file.

Line format. Use null for unknown values and never guess a number:
{"id":"<id>","checkedAt":"{{TODAY}}","url":"<main page you used>",
 "special":{"text":"<verbatim, short>","appliesTo1x1":true|false|null,"weeksFree":8|null,"monthsFree":null,"dollarsOff":null,"leaseMonths":12|null,"conditions":"select units / move in by …","expires":"YYYY-MM-DD"|null} | null,
 "fees":[{"name":"Trash","amount":25,"freq":"monthly","required":true,"category":"trash|valet-trash|pest|amenity|tech-package|internet|cable|water-sewer|utility-admin|renters-insurance|other"}],
 "parking":{"included":"1 car surface"|null,"firstCar":0|null,"secondCar":35|null,"options":"surface free; covered $35; garage $125","note":""},
 "oneTime":{"application":75|null,"admin":250|null,"deposit":"$150 1x1"|null},
 "priceIncludesFees":true|false|null,
 "note":"anything that changes the monthly cost"}

Rules
- special: the best current move-in special that a 1 bed / 1 bath could get. Set `appliesTo1x1` to false if it's only for 2-bed units, specific other plans or penthouses. Set it to null if it says "select units" without naming them. Convert "1 month free" to monthsFree: 1, "6 weeks free" to weeksFree: 6, and "$500 off move-in" to dollarsOff: 500. Write null when there is no special.
- fees: include only recurring monthly charges that are required, or effectively required, for every resident: trash, valet trash, pest, amenity, tech or internet bundles, flat water/sewer, utility admin. Use `required: false` for optional items. A required renter's-insurance minimum counts. Water/sewer billed by usage or "RUBS" goes in with amount null and a note.
- parking: the monthly cost to park 2 cars, using the cheapest standard option such as surface or open parking. If surface parking is free and unassigned, write firstCar 0 and secondCar 0. If only one space is included, give the second car's price. Record covered and garage prices in `options`.
- priceIncludesFees: true if the site's advertised rent is a "Total Monthly Leasing Price" that already includes required fees.
- Where to look: the floor plans or pricing page's "Calculate my costs" / "Fees" / "Pricing breakdown" pop-up; pages titled Fees, Pricing, Parking, Amenities or FAQ; the specials banner on the homepage; the community's RentCafe page (rentcafe.com/apartments/tx/austin/<slug>/default.aspx has a "Fees" section); or the arUrl page (apartmentratings lists Fees and Parking near the bottom).
- Spend no more than about 3 minutes per property. If you can't find something, write null and say why in note.

How to browse
- Use the built-in browser (mcp__Claude_Browser__*). If the tools are deferred, load them with a ToolSearch query of "mcp__Claude_Browser__" and max_results 40.
- Other agents share this browser. FIRST open your own tab with mcp__Claude_Browser__preview_start {url}, then pass that tabId on EVERY call. Never use another tab.
- Use mcp__Claude_Browser__browser_batch to run several steps per call, and prefer get_page_text or small javascript_tool extracts over screenshots. Read text such as `[...document.body.innerText.matchAll(/.{0,80}(fee|parking|garage|covered|trash|pest|amenity|weeks? free|months? free|special).{0,80}/gi)].map(m=>m[0]).slice(0,40)`.
- Never log in, submit forms, start applications or solve CAPTCHAs. Opening a "Calculate my costs" or "Fees" pop-up by clicking it is fine.

Finish with a 3-line summary: how many properties are complete, which had no data, and any patterns you noticed.
