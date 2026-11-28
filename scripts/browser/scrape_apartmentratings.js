// Scrape an apartmentratings.com city list page plus each property's detail page.
//
// 1. In the built-in browser open e.g. https://www.apartmentratings.com/tx/austin/top-rated/
//    ("top-rated" = the site's "A's and above" filter = epIQ >= 80). If Cloudflare shows
//    "Verify you are human", the USER must tick it - agents never solve bot checks.
// 2. Run this file with javascript_tool. It starts a background loop (~3 s per property, polite)
//    and returns the property count immediately.
// 3. Poll with:  ({n: Object.keys(_det).length, total: _list.length, err: _err, done: !!window._done})
// 4. When done, run:  JSON.stringify(window._result)
//    The tool saves the oversized result to a file; pass that file to scripts/import_apartmentratings.py.
//
// Field positions in complexesShortForm were mapped on 2026-11-26. If the import shows odd values,
// the site changed its format: escalate to the orchestrator (see CLAUDE.md).
const d = JSON.parse(document.getElementById('__NEXT_DATA__').textContent);
const c = d.props.pageProps.dehydratedState.queries.find(x => x.queryKey[0] === 'getComplexesWithinBoundsFiltered').state.data.complexes;
window._list = c.complexesShortForm.map(r => ({
  id: r[0], name: r[1].trim(), address: r[2], city: r[3], zip: r[5],
  priceMin: r[8], priceMax: r[9], price1bdPlus: r[50], bedsMin: r[12], bedsMax: r[13],
  lat: r[18], lng: r[19], epiq: r[34], stars: r[35], reviews: r[16], amen: r[39], tags: r[78],
  arUrl: 'https://www.apartmentratings.com' + c.complexUrls[r[0]],
}));
window._det = {}; window._err = []; window._done = false;
(async () => {
  for (const p of _list) {
    try {
      const h = await fetch(p.arUrl).then(r => { if (!r.ok) throw r.status; return r.text(); });
      const doc = new DOMParser().parseFromString(h, 'text/html');
      const qs = JSON.parse(doc.getElementById('__NEXT_DATA__').textContent).props.pageProps.dehydratedState.queries;
      const g = n => qs.find(x => x.queryKey[0] === n)?.state?.data;
      const ci = g('getComplexInfo') || {}, fees = g('getComplexFees') || {};
      _det[p.id] = {
        website: ci.url || '', phone: ci.phone || '', mgmt: g('getAddlComplexInfo')?.managementName || '',
        fp: (g('getFloorPlans')?.floorPlans || []).filter(f => parseFloat(f.bedrooms) === 1)
          .map(f => ({ n: f.name, bd: f.bedrooms, ba: f.bathrooms, min: f.rentMin, max: f.rentMax, sf: f.squareFeetMin, sfx: f.squareFeetMax, av: f.unitsAvailable })),
        promo: [...new Set((g('getPromotionals')?.promotionalsList || []).map(x => x.promotional))],
        mandatory: (fees.mandatoryFees || []).map(f => ({ name: f.offerName, amt: f.amounts, freq: f.paymentFrequency })),
        parking: (fees.parkingFees || []).map(f => ({ name: f.offerName, amt: f.amounts, freq: f.paymentFrequency, req: f.chargeRequirement })),
      };
    } catch (e) { _err.push([p.id, String(e)]); }
    await new Promise(r => setTimeout(r, 700));
  }
  window._result = { scrapedAt: new Date().toISOString().slice(0, 10), source: location.href,
    properties: _list.map(p => ({ ...p, detail: _det[p.id] || {} })) };
  window._done = true;
})();
_list.length
