# Seasonality Context — Brazilian E-commerce

Seasonal patterns, holidays, and peak periods relevant to interpreting Olist order data (Sep 2016 – Oct 2018).

---

## Dataset Date Range

- **Start:** September 2016
- **End:** October 2018
- **Coverage:** ~25 months — captures two full annual cycles for most seasonal events

---

## Major Brazilian Shopping Events

### Black Friday (Novembro Negro)
- **When:** Last Friday of November
- **In dataset:** Nov 2016, Nov 2017
- **Impact:** Largest single-day sales spike in Brazilian e-commerce. Expect 5–10× normal daily GMV. Order volume surge typically causes delivery delays in the following 2–3 weeks. Review scores can dip slightly due to delivery strain.
- **SQL tip:** `WHERE EXTRACT(MONTH FROM order_purchase_timestamp) = 11 AND EXTRACT(DOW FROM order_purchase_timestamp) = 5`

### Christmas / Natal
- **When:** December 25
- **Lead-up:** Heavy purchase volume in November–December
- **In dataset:** Dec 2016, Dec 2017
- **Impact:** Second-largest peak. Gift categories dominate: toys, electronics, watches_gifts, perfumery. Many orders placed in early December to ensure delivery before Christmas.

### Dia dos Namorados (Brazilian Valentine's Day)
- **When:** June 12 (not February — different from international Valentine's Day)
- **In dataset:** Jun 2017, Jun 2018
- **Impact:** Strong spike in: health_beauty, perfumery, watches_gifts, jewelry. One of the top 3 e-commerce dates in Brazil.

### Dia das Mães (Mother's Day)
- **When:** Second Sunday of May
- **In dataset:** May 2017, May 2018
- **Impact:** Major gifting event — largest gifting holiday in Brazil by GMV. Categories: health_beauty, housewares, clothing, flowers.

### Dia dos Pais (Father's Day)
- **When:** Second Sunday of August
- **In dataset:** Aug 2017, Aug 2018
- **Impact:** Moderate gifting spike. Categories: tools, automotive, electronics, sports_leisure.

### Dia das Crianças (Children's Day)
- **When:** October 12
- **In dataset:** Oct 2017, Oct 2018
- **Impact:** Large spike in toys, games, clothing. Often rivals Christmas for the toys category.

### Carnival (Carnaval)
- **When:** February/March (moveable feast, 40 days before Easter)
- **In dataset:** Feb–Mar 2017, Feb–Mar 2018
- **Impact:** **Negative** — significant dip in order volumes during the 4–5 day carnival period. Brazil effectively shuts down commercially. Delivery times extend as carrier networks reduce operations.

### Semana Santa (Holy Week / Easter)
- **When:** Week before Easter Sunday (March/April)
- **In dataset:** Apr 2017, Apr 2018 (approx)
- **Impact:** Moderate slowdown, similar to Carnival but smaller.

---

## Monthly Patterns

| Month | Pattern |
|---|---|
| January | Post-holiday slowdown. Low GMV. |
| February | Carnival dip (varies by year). Low order volume. |
| March | Recovery from Carnival. Moderate. |
| April | Easter slowdown mid-month. Moderate. |
| May | **Mother's Day spike** (2nd Sunday). Strong month. |
| June | **Dia dos Namorados** (June 12). Strong month for gifting. |
| July | Mid-year school holidays. Moderate uplift in toys/books. |
| August | **Father's Day** (2nd Sunday). Moderate spike. |
| September | Back-to-school. Moderate baseline. |
| October | **Dia das Crianças** (Oct 12). Strong toys month. |
| November | **Black Friday** (last Friday). Peak month of the year. |
| December | **Christmas** lead-up. Second peak. Drop-off after Dec 20. |

---

## Geographic Seasonality

**North/Northeast Brazil (AM, PA, BA, CE, MA, PE):**
- Rainy season: roughly November–May in the North; March–August in the Northeast
- Flooding can cause delivery delays in remote northern states during rainy season
- Lower seller density in these regions means longer delivery times year-round (often 18–25 days vs 10–12 days in Southeast)

**Southeast (SP, RJ, MG):**
- Rainy season: November–March
- São Paulo (SP) has by far the fastest delivery times and highest on-time rates due to seller concentration

---

## Interpreting Anomalies

**Sudden GMV drop:** Check for Carnival week, Easter, or post-Christmas lull before concluding it's a business problem.

**Delivery time spike:** Check whether it follows a Black Friday or Christmas peak — carrier capacity constraints are expected.

**Review score dip in December:** Common — delivery stress during peak season leads to lower satisfaction even if items arrive.

**Low January volume:** Structurally low — not a signal of decline.

---

## Dataset-Specific Note

The dataset has uneven coverage at the edges:
- **Sep–Nov 2016:** Partial data (platform was newer, lower volume)
- **Sep–Oct 2018:** Dataset ends mid-year, so 2018 annual totals are incomplete

When comparing year-over-year, filter to **Jan 2017 – Aug 2018** for the most comparable full-period windows.
