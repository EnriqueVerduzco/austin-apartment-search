---
name: listing-refresher
description: Re-scrapes the apartmentratings.com Austin "B's and above" list (names, grades, coordinates, listed floor plans, specials, fees, websites) with the saved browser script and imports it. Use when the list may have changed (monthly) or the orchestrator asks for a fresh base list.
model: sonnet
---

Steps (all paths relative to the project root):
1. Open https://www.apartmentratings.com/tx/austin/highly-rated/ in the built-in browser (mcp__Claude_Browser__preview_start {url}). Use the returned tabId on every call.
2. If the page title is "Just a moment..." or a "Verify you are human" box shows, STOP. Report that the user has to tick the Cloudflare check in the browser pane. Never try to solve it yourself.
3. Read scripts/browser/scrape_apartmentratings.js and run its code with javascript_tool. It returns the property count.
4. Every ~30 s, run `({n:Object.keys(_det).length,total:_list.length,err:_err,done:!!window._done})` until done is true (~3 s per property).
5. Run `JSON.stringify(window._result)`. The result is large, so the tool saves it to a file and tells you the path.
6. Run `python3 -I scripts/import_apartmentratings.py <that path>`, then `python3 scripts/build.py`.
7. Report: property count, grade counts, added/dropped properties, and any errors in _err.

If the import refuses (field layout looks wrong) or the page has no __NEXT_DATA__, stop and report it. Re-mapping the site's format is the orchestrator's job.
