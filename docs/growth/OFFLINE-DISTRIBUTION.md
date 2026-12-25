# MDS Offline Distribution Kit

Printed material reaches Marathi shop owners, salons, tiffin services and printing shops that social media does not reach well. Every piece carries a QR code that opens a real MDS page.

## 1. Campaign destinations

All links use the clean production URL. `utm_*` values are fixed strings; do not change them after printing.

| Kit | Audience | Destination URL |
| --- | --- | --- |
| QR-SHOP | किराणा, दुकान | `https://marathi-design-studio-full.pages.dev/guides/kirana-offer-poster?utm_source=qr&utm_medium=qr&utm_campaign=shop_counter` |
| QR-SALON | सलून, ब्युटी पार्लर | `https://marathi-design-studio-full.pages.dev/guides/salon-beauty-poster?utm_source=qr&utm_medium=qr&utm_campaign=salon_counter` |
| QR-TIFFIN | हॉटेल, टिफिन | `https://marathi-design-studio-full.pages.dev/guides/hotel-tiffin-poster?utm_source=qr&utm_medium=qr&utm_campaign=tiffin_box` |
| QR-WEDDING | लग्न सेवा, छपाई | `https://marathi-design-studio-full.pages.dev/guides/invitation-card?utm_source=qr&utm_medium=qr&utm_campaign=wedding_service` |
| QR-BIODATA | विवाह बायोडाटा | `https://marathi-design-studio-full.pages.dev/guides/marathi-wedding-biodata?utm_source=qr&utm_medium=qr&utm_campaign=biodata_desk` |
| QR-GENERAL | सर्वसाधारण | `https://marathi-design-studio-full.pages.dev/?utm_source=qr&utm_medium=qr&utm_campaign=general` |

Why guides and not the studio: the studio needs a preselected design, and the app has no `?studio=` deep link yet. The guide pages work today, show a real sample and link to the studio. Add `?studio=` preselection later, then reprint.

Important: the site does not read `utm_*` yet (see `EVENT-DICTIONARY.md`). Until the event endpoint exists, these tags only help when a platform or a proxy log shows them. They do not break anything.

## 2. QR images

Generate with the local MIT library that already produces payment QR codes (`worker/src/qrcode.mjs`), so no external service and no paid API is involved:

```
node tools/make-campaign-qr.mjs
```

Output: `docs/growth/qr/QR-SHOP.svg` and the other five files, each 33x33 modules with a 4-module quiet zone. Test one with a phone before printing.

## 3. Print brief — A5 counter card (Marathi)

Heading: **तुमच्या दुकानाचे पोस्टर, मोबाईलवरून २ मिनिटांत**
Body: नाव, ऑफर, किंमत टाका. मराठी पोस्टर तयार होईल. HD PNG डाउनलोड करा आणि WhatsApp वर पाठवा.
Line: पूर्णपणे मोफत · नोंदणी नाही · मोबाईलवरच
Call to action: **QR स्कॅन करा आणि तुमचे पोस्टर तयार करा**
Footer: मराठी डिझाईन स्टुडिओ · marathi-design-studio-full.pages.dev

## 4. Print brief — salon counter card

Heading: **सलूनच्या किंमती आणि ऑफरचे पोस्टर**
Body: हेअरकट, फेशियल, ब्रायडल मेकअप — किंमती टाका, फोटो वापरा, पोस्टर डाउनलोड करा.
Call to action: **QR स्कॅन करा**

## 5. Print brief — tiffin insert slip (1/3 A4)

Heading: **आजचे मेनू, एका पोस्टरमध्ये**
Body: दैनिक मेनू, टिफिन दर, ऑर्डरचा नंबर टाका. पोस्टर तयार करा आणि ग्राहकांना पाठवा.
Call to action: **QR स्कॅन करा**

## 6. Permission rules

- Place material only with the owner's spoken permission, and leave a contact for removal.
- Never paste QR stickers on someone else's shop, vehicle or notice board.
- Never send bulk WhatsApp messages. One message per business, after an introduction.
- Never claim that a shop, salon or association is an MDS partner without a real agreement.
- Printed material must not show a rating, a review, a user count or a revenue claim.

## 7. Tracking the kit

| Step | Measure | Available today |
| --- | --- | --- |
| Kit printed | count of pieces per campaign | manual log |
| Kit placed | count per business, with date | manual log |
| QR scanned | `qr_landing` events | after the event endpoint is approved |
| Studio opened | `studio_open` events | after the event endpoint is approved |
| Design exported | `design_export_success` events | after the event endpoint is approved |

Log placed kits in a simple dated table. Do not estimate scan counts from memory.
