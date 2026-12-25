# MDS Search Discovery Plan

Search is the slow, compounding channel. The goal is pages that answer a real Marathi need and then lead to a working studio. No volume numbers are invented here: none were available from Search Console during the audit.

## 1. Intent matrix

Status values: LIVE (page exists and ranks-eligible), GAP (no page), PARTIAL (page exists but does not answer the intent).

| # | Intent (Marathi) | What the user wants | Matching product feature | Page | Status | Next step |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | मराठी सुविचार कार्ड बनवा | a quote card with own text, downloaded | Quote studio | `/greeting-cards` (landing), `/guides/festival-suvichar-cards` | LIVE | measure clicks after deploy |
| 2 | मराठी वाढदिवसाच्या शुभेच्छा | birthday greeting card | Quote studio | `/greeting-cards` (landing), `/guides/marathi-birthday-wishes` | LIVE (added in Stage 4) | measure clicks and studio opens after deploy |
| 3 | सणांच्या शुभेच्छा पोस्टर | festival greeting image | Quote studio, poster gallery | `/guides/festival-suvichar-cards` | LIVE | seasonal refresh |
| 4 | मराठी लग्न निमंत्रण पत्रिका | a wedding invitation card | Invitation studio | `/invitation` (landing), `/guides/invitation-card` | LIVE | measure clicks after deploy |
| 5 | मराठी लग्न बायोडाटा | a marriage biodata document | Biodata studio | `/biodata` (landing), `/guides/marathi-wedding-biodata` | LIVE | measure clicks after deploy |
| 6 | मराठी बायोडाटा मेकर | an online biodata tool | Biodata studio | `/biodata` | LIVE (landing page added on branch `growth/stage3-landing-pages`) | watch ranking for the maker phrasing |
| 7 | किराणा दुकान ऑफर पोस्टर | a shop offer poster | Business studio | `/shop-poster` (landing), `/guides/kirana-offer-poster` | LIVE | measure clicks after deploy |
| 8 | सलून पार्लर पोस्टर | a salon price poster | Business studio | `/guides/salon-beauty-poster` | LIVE | add sample image |
| 9 | हॉटेल टिफिन मेनू पोस्टर | a menu or tiffin poster | Business studio | `/guides/hotel-tiffin-poster` | LIVE | add sample image |
| 10 | दुकानाची जाहिरात पोस्टर | a generic shop advert | Business studio | `/shop-poster` (landing), `/guides/local-business-poster` | LIVE | broaden internal links |
| 11 | WhatsApp वर HD पोस्टर डाउनलोड | a poster sized for WhatsApp status | all studios | `/guides/whatsapp-hd-poster-download` | LIVE | add size table |
| 13 | मकर संक्रांतीच्या शुभेच्छा | a Sankranti greeting card | Quote studio | `/guides/makarsankranti-wishes` | LIVE (added in Stage 4) | refresh the date line each January |
| 12 | मराठी पोस्टर डिझाईन | browse ready designs | poster gallery | `/posters` | LIVE | now readable without JS |

Rules used:

- A new page is created only when it has its own sample output, its own steps and its own FAQs. Otherwise the existing guide is improved.
- No doorway pages, no swapped-word duplicates, no keyword stuffing.
- Every new page must exist in `sitemap.xml` with a clean canonical URL.

## 2. Technical checklist

| Item | State |
| --- | --- |
| Valid robots.txt with sitemap | PASS |
| Sitemap contains only canonical 200 URLs | PASS |
| One canonical per page | PASS |
| `.html` and trailing-slash duplicates redirect | PASS (308) |
| One H1 per page | PASS |
| Unique title and description | PASS |
| Structured data matches visible content | PASS on guides; home uses `SoftwareApplication` |
| Content visible without JavaScript | PASS on `/posters` after this branch |
| Icon declared on every page | PASS after this branch |
| Internal links use clean URLs | PASS in the footer after this branch |
| Mobile performance | FAIL (see baseline audit) |
| Accessibility on home | FAIL (93) |

## 3. Search Console workflow

Repeat monthly, in this order:

1. Open Search Console, property `marathi-design-studio-full.pages.dev`.
2. `Indexing -> Pages`: record indexed, "Discovered - not indexed", "Crawled - not indexed", and excluded counts.
3. `Performance -> Search results`, last 28 days: record impressions, clicks, CTR, average position.
4. Export the top 20 queries and the top 10 landing pages.
5. Compare with the previous month. List every page that lost more than 20% of impressions and every page that gained.
6. For a page that has impressions but under 1% CTR, rewrite the title and description first. Do not create a new page.
7. Submit a URL for indexing only when its content actually changed.

Record each run in a dated row. Do not re-submit the whole sitemap.

## 4. Experiments this plan enables

| ID | Hypothesis | Measure |
| --- | --- | --- |
| SEO-01 | Static gallery cards increase `/posters` impressions because the content is now crawlable | impressions for `/posters` over 28 days |
| SEO-02 | A dedicated `मराठी बायोडाटा मेकर` page earns more clicks than the current guide | clicks and studio opens from that page |
| SEO-03 | Guide pages with a real sample image get more clicks than text-only guides | CTR by page |
