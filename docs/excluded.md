# Excluded communities

Senior (age-restricted) and low-income (every 1x1 income-restricted) communities are left out of the list, map and checks. As of 2026-12-30.
To bring one back, edit its entry in `data/sources/restrictions.json` (remove `age`, or set `income` to `"some"`), then run `python3 scripts/build.py`.

## Senior (5)

| Name | Address | Reason |
|---|---|---|
| Everleigh Lakeline | 9821 North Lake Creek Parkway | Everleigh Lakeline: 60+ community |
| Heritage Estates at Wells Branch | 14011 Owen Tech Blvd | Heritage Estates at Wells Branch: 55+ senior community; also has income-limited units. Evidence (2026-12-30): https://www.heritageestatesatwellsbranch.com/ |
| Overture Arboretum Apartments | 10600 Jollyville Rd | Overture Arboretum: 55+ |
| Overture Domain Apartments | 3100 Kramer Lane | Overture Domain: Overture is a 55+ brand |
| Overture Mueller Apartments | 4818 Berkman Dr | Overture Mueller: 55+; Travis 1x1 is affordable |

## Low-income (14)

| Name | Address | Reason |
|---|---|---|
| Aspire at Onion Creek | 2333 Cascades Ave.  | Aspire at Onion Creek: income-restricted community (cost check 2026-11-26) |
| Bridge at Henley | 6107 E Riverside Dr  | Bridge at Henley: every priced 1x1 is labelled 'Affordable' (income-restricted Affordable Living program), verified on its site 2026-12-24; a few unlabelled 1x1 plans exist but are unavailable |
| Bridge at Heritage Woods | 12205 North Lamar Boulevard | Bridge at Heritage Woods: every priced 1x1 is labelled 'Affordable' (income-restricted Affordable Living program), verified on its site 2026-12-24 |
| Bridge at Mesa Verde | 3201 Duval Rd | Bridge at Mesa Verde: every priced 1x1 is labelled 'Affordable' (income-restricted Affordable Living program), verified on its site 2026-12-24 |
| Bridge at the Kenzie | 3201 Esperanza Crossing | Bridge at the Kenzie: every priced 1x1 is labelled 'Affordable' (income-restricted Affordable Living program), verified on its site 2026-12-24 |
| Carson Crossing | 3335 Caseybridge Court | Carson Crossing: every 1x1 is income-restricted (40/50/60% AMI) |
| Cascades at Onion Creek | 2213 Cascades Avenue | Cascades at Onion Creek: City of Austin and TDHCA inventories list 264 of 264 units income-restricted; site labels 1x1 plans 60%/80%, so unlabelled plans are restricted too. Evidence (2026-12-30): https://www.cascadesonioncreek.com/models ; https://data.austintexas.gov/d/ifzc-3xz8 |
| Frontier East Apartments | 1705 Frontier Valley Drive | Frontier East: income-restricted at 60% AMI; waitlist possible |
| Harris Branch Apartments | 12435 Dessau Road | Harris Branch: LIHTC (low-income tax credit) units per third-party sources; not confirmed on an official site |
| La Cima | 3200 Montopolis Drive | La Cima: every 1x1 is income-restricted (40%/60% AMI) |
| Park Place at Loyola Apartments | 6200 Loyola Lane | Park Place at Loyola: every 1x1 is income-restricted (50%/60% AMI) |
| Prospect | 4515 South Congress Avenue | Prospect: every 1x1 carries an AMI tier (60-120%) |
| SoCo Park | 7201 South Congress | SoCo Park: affordable housing community with income restrictions (LIHTC, 60% AMI). Evidence (2026-12-30): https://www.socoapartment.com/affordableliving |
| The Royce at 8100 | 8100 W Anderson Mill Rd | The Royce at 8100: every priced 1x1 is labelled "Affordable" (income-restricted). Evidence (2026-12-30): https://www.theroyce8100apts.com/models |

## Unclear

| Name | Status | Why |
|---|---|---|
| Harris Branch | removed | Already marked income-restricted. No official site; only third-party directories say LIHTC (https://affordablehousingonline.com/housing-search/Texas/Austin/Harris-Branch-Apartments/10101178) |
| The Park at Summers Grove | kept | TDHCA (2023 copy) lists 240/240 units restricted; its site only mentions some income-limited homes. No 1x1 price shown. Call to confirm |
| Cedar Heights | kept | RentCafe shows an "Income restricted" badge; own site says nothing |
| Alara North Burnet | kept | Only a fee disclaimer mentions an affordable program |
| 1900 Parmer | kept | Site is a landing page with no floor plans or policy |
| Landmark at Prescott Woods | kept | No restriction stated, but rents are unusually low |

Older entries not re-confirmed on 2026-12-30 keep the evidence recorded when they were added.
