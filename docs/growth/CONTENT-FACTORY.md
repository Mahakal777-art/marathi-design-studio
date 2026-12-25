# MDS Content Factory

A reusable production system for Marathi content. It does not publish anything. It produces ready packs that a person posts by hand.

The existing weekly social automation stays untouched. This factory is a separate set of templates and a checklist, written so the same pack can be handed to that automation later.

## 1. Pack template

Every pack has exactly these fields. Fill all of them or do not publish.

| Field | Rule |
| --- | --- |
| Campaign name | `MDS-<pillar>-<YYYYMM>-<slug>` |
| Pillar | A, B, C, D or E |
| Target audience | one sentence, a real group |
| User problem | the need in the user's words |
| Main message | one Marathi sentence |
| Marathi caption | under 300 characters, no clickbait |
| English caption | optional, only when the audience is mixed |
| CTA | one action, one link |
| Hashtags | 5 to 8, relevant, no unrelated trending tags |
| Reel script | shot, on-screen text, voice note, 20-30 seconds |
| Shorts adaptation | same shots, vertical, first 2 seconds show the result |
| Facebook post | longer text, same link |
| Carousel outline | 4 to 6 frames |
| WhatsApp message | short, forwardable, no "forward to 10 people" |
| Landing URL | a real page that exists today |
| Tracking id | `utm_campaign` value used in the link |
| Expected action | one measurable action |
| Success metric | the metric and the window |
| Status | draft, approved, posted, measured |

## 2. Pillars and reusable angles

| Pillar | Audience | Reusable angle | Page to link |
| --- | --- | --- | --- |
| A: daily utility | anyone with WhatsApp | "आजचा सुविचार" card made in 30 seconds | `/guides/festival-suvichar-cards` |
| B: family needs | families, wedding season | invitation or biodata made on a phone | `/guides/invitation-card`, `/guides/marathi-wedding-biodata` |
| C: local business | kirana, salon, tiffin, coaching | offer poster without a designer | `/guides/kirana-offer-poster` and the other business guides |
| D: demonstration | first-time users | screen recording of one studio, start to download | `/posters` |
| E: seasonal | everyone | festival greeting made for the exact date | the matching guide |

## 3. Reel and Shorts script skeleton

```
0-2 s   show the finished design full screen
2-6 s   "हे पोस्टर २ मिनिटांत कसे बनवायचे ते पाहा"
6-20 s  screen recording: choose design, type Marathi text, tap download
20-25 s show the saved PNG in WhatsApp
25-30 s "लिंक बायोमध्ये / कॅप्शनमध्ये"
```

Rules: no background music claim, no "free forever" claim unless true, no numbers of users, no ratings. Show only features that work in production today: the four studios, PNG download, 2-page biodata PDF, WhatsApp share.

## 4. Seasonal calendar

Dates must be checked each year before a pack is scheduled. Do not reuse last year's date.

| Occasion | Typical month | Design available today |
| --- | --- | --- |
| मकर संक्रांती | January | festival card (quote studio) |
| प्रजासत्ताक दिन | January | quote card |
| गुढीपाडवा | March-April | festival card |
| महाराष्ट्र दिन | May | quote card |
| गुरुपौर्णिमा | July | quote card |
| रक्षाबंधन | August | festival card |
| गणेशोत्सव | August-September | festival card |
| नवरात्र | September-October | festival card |
| दिवाळी | October-November | `diwali` poster template |
| शिवजयंती | February-March | festival card |
| लग्नसराई | November-May | invitation, biodata |
| शाळा प्रवेश | May-June | business poster for coaching classes |

The poster gallery has a `diwali` template. Other festival images are made in the quote studio with own text. Do not claim a template exists when it does not.

## 5. Weekly production rhythm

| Day | Work | Output |
| --- | --- | --- |
| Monday | pick the pillar and the occasion from real dates | 1 pack draft |
| Tuesday | make the design in production, save the PNG | design file |
| Wednesday | write caption, reel script, WhatsApp text | pack filled |
| Thursday | post or send by hand, record the tracking id | posted log row |
| Next Monday | read the numbers, mark keep / improve / drop | decision row |

## 6. Honesty rules

- A pack that is written but not posted is `prepared`, never `published`.
- Do not invent testimonials, user counts, ratings or "best in Maharashtra" claims.
- Do not show a design that the current production build cannot produce.
- Do not promise AdSense, paid ads or a partner network.
