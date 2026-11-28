Verify store and gym locations for an apartment-search map of the Austin, TX area against each brand's OFFICIAL store locator.

BRANDS: {{BRANDS}}
AREA: only locations inside latitude 30.064–30.544 and longitude −98.074 to −97.527. That's Austin, Pflugerville, south Round Rock, Cedar Park, south Leander, Lakeway, Bee Cave, Buda, Kyle (north) and Manor. Skip anything clearly outside it, such as Georgetown, San Marcos or Hutto.
BASELINE: {{BASELINE_FILE}}. It's a JSON list of {brand, name, address, city, zip, lat, lng, osm} from OpenStreetMap, which may be incomplete or out of date.
OUTPUT: append one JSON line per location to {{OUT_FILE}} (`cat >> file <<'EOF'`). Write lines as you go. Never edit any other file.

Line format (null when unknown; never guess coordinates or addresses):
{"brand":"Crunch Fitness","name":"Crunch Fitness - North Lamar","address":"8820 Burnet Rd","city":"Austin","zip":"78757","lat":30.37|null,"lng":-97.72|null,"status":"confirmed|new|closed|not-on-locator","osm":"<baseline osm id if it matches a baseline row>"|null,"url":"<official location page>","open24h":true|false|null,"variant":"H-E-B plus!|Central Market|null","note":""}

What to do for each brand
1. Open the brand's official locator (suggested sources: {{SOURCES}}) and list every location in the area. Searching by ZIP codes such as 78701, 78753, 78745, 78613, 78660, 78738 and 78610 usually covers it.
2. For each official location, write one line. Use status "confirmed" if it matches a baseline row (same street address, or within ~0.2 mi) and put that baseline's osm id in "osm". Use status "new" if it's not in the baseline. Take lat/lng from the official page if it shows them, for example in a map link or JSON-LD; otherwise use null.
3. For each baseline row of your brands that you could NOT find on the official locator, write a line with status "not-on-locator", or "closed" if the site says it's closed, copying its name, address and osm.
4. Mark "Opening soon" or "Coming soon" locations as status "new" with note "coming soon".

How to browse
- Use the built-in browser (mcp__Claude_Browser__*). If deferred, load the tools with a ToolSearch query of "mcp__Claude_Browser__" and max_results 40. FIRST create your own tab with mcp__Claude_Browser__tabs_create, then use that tabId on EVERY call, and close it when done. Other agents share the browser.
- Prefer page text or small javascript_tool extracts. Locator pages often embed all locations as JSON (look for `__NEXT_DATA__`, `application/ld+json`, or a `locations` array), so one extract can return everything. Avoid screenshots unless stuck.
- If an official locator is unusable, WebSearch (mode "standard") for "<brand> Austin TX locations" and use the brand's own location pages. Never use third-party directories as the only source; say so in note if you must.
- Never log in, submit forms, sign up or solve CAPTCHAs.

Finish with a short summary per brand: official count in the area, how many were confirmed/new/not-on-locator, and anything odd.
