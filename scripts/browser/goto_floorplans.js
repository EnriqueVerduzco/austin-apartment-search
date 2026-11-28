// Run on a property's homepage (built-in browser javascript_tool). Navigates to its floor-plans/pricing page.
// Returns "go <url>" or "stay <url>" when no such link exists. Wait ~4s afterwards before extracting.
const as = [...document.querySelectorAll('a[href]')].filter(a => !/#$|resident|portal|pay|login|tel:|mailto:|facebook|instagram|apply/i.test(a.href));
const a = as.find(a => /floor ?plans?/i.test(a.textContent + ' ' + a.href)) || as.find(a => /pricing|availability/i.test(a.textContent + ' ' + a.href));
(a && a.href.split('#')[0] !== location.href.split('#')[0]) ? (location.href = a.href, 'go ' + a.href) : 'stay ' + location.href
