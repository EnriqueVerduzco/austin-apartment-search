Collect the public Google rating and review count for apartment communities in Austin, TX, by looking each one up on Google Maps in the browser, the way a person would.

INPUT: {{GROUP_FILE}}. It's a JSON list of {id, name, address, city, zip, lat, lng, website, phone}.
OUTPUT: append one JSON line per property to {{OUT_FILE}} as soon as each is done (`cat >> file <<'EOF'`). Never edit any other file.

Line format (null when unknown; never guess a rating, count or URL):
{"id":"<id from input>","match":"exact|probable|ambiguous|none","googleName":"<name on Google>"|null,"googleAddress":"<address on Google>"|null,"rating":4.2|null,"count":1234|null,"url":"<the Google Maps place URL you ended on>"|null,"note":"","checkedAt":"{{TODAY}}","method":"google maps (browser)"}

How to look one up
1. Open https://www.google.com/maps/search/<URL-encoded "name address city TX zip"> in your own tab. If the results are a list, open the entry whose name AND street address match the property; if Google goes straight to one place, check it matches.
2. Read the place panel: the star rating (for example 4.2) and the number of reviews (for example "1,234 reviews" or "(1.2K)"; turn "1.2K" into the best whole-number estimate and say so in note). Prefer page text or find/read_page (look for "stars" and "reviews") over screenshots.
3. match: "exact" = same name and street address; "probable" = same address, slightly different name (renamed or rebranded; say what in note); "ambiguous" = several plausible places or you can't tell; "none" = no matching place on Google. For "ambiguous" or "none" leave rating and count null.
4. A matching place with no rating yet: match as above, rating null, count null, note "no rating on Google".
5. Take the rating of the apartment community itself, never a leasing office listing for another company, a nearby business, or a different property with a similar name. If Google shows both a community listing and a separate "leasing office" listing at the same address, use the one with the most reviews and say so in note.

How to browse
- Use the built-in browser (mcp__Claude_Browser__*). If deferred, load the tools with a ToolSearch query of "mcp__Claude_Browser__" and max_results 40. FIRST create your own tab with mcp__Claude_Browser__tabs_create, then use that tabId on EVERY call, and close it when done. Other agents share the browser.
- Go slowly: about 10 seconds between lookups. This is a low-volume manual-style lookup, not a crawl.
- Never log in, submit forms, accept sign-in prompts or solve CAPTCHAs. Accepting no cookie options beyond declining is fine. If Google shows "unusual traffic", a CAPTCHA, a consent wall you can't dismiss, or blocks you, STOP at once, keep the lines you've already written, and report which ids are left.
- Do not use any Google API or key. Do not scrape review text or reviewer names; only the rating, the count and the place URL.

Finish with a short summary: how many were exact / probable / ambiguous / none, how many had no rating, and anything odd (renamed properties, duplicates).
