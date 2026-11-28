// Run on a floor-plans page. Returns [title, url, ...snippets] around every "1 bed ... 1 bath" mention,
// compact enough to read prices, sq ft and plan names without dumping the whole page.
// Works on RentCafe/Yardi, Entrata, RealPage, Knock, Griffis, MAA and most WordPress floor-plan widgets.
const C = document.body.innerText.split('\n').map(s => s.trim()).filter(s => s && s.length < 70).join(' | ');
const R = /(1\s*\|?\s*(bed(room)?s?|bd|br)\b[^$]{0,40}?1(\.0)?\s*\|?\s*(bath(room)?s?|ba)\b|one bed(room)?)/ig;
const out = []; let m;
while ((m = R.exec(C)) && out.length < 10) {
  out.push(C.slice(Math.max(0, m.index - 30), m.index + 130).replace(/\s*\|\s*/g, '|'));
  R.lastIndex = m.index + 110;
}
[document.title.slice(0, 40), location.href.slice(0, 90), ...out]
