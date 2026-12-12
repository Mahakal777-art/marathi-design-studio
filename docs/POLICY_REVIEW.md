# Model #3 Customer Policy Review — Draft, Not Approved

Status: **NOT APPROVED FOR COMMERCIAL LAUNCH**
Reviewed against feature branch `1a0943041d5db43ca7b6dfa98265dc7cbf99d9ff` on 2026-12-12.

This file records implemented data flows and draft customer wording. It is not legal advice, does not establish a legal retention period, and must not be treated as final published terms.

## Verified implementation facts

### Local editor
- Editor projects and image assets are stored in browser IndexedDB.
- The editor's current image flow does not upload those photos to the Model #3 Worker or R2.
- The app may request external font resources.
- Service worker caches the application shell, but deliberately bypasses `/api/*` and `/o/*` requests.

### Model #3 business offers
- Publishing an offer sends business name, owner name, phone, address, operating hours, offer headline/description/price/discount/validity/template and expiry to the Worker.
- Business and offer records are stored in Cloudflare D1.
- Public offer pages expose the business/offer details and contact route rendered by the offer page. Anyone with the public link can view the page.
- Generated poster and QR SVG responses are rendered by the Worker; business photo uploads are not persisted to server storage in the current implementation.
- Analytics events include page view, WhatsApp click, share and QR scan, and are recorded in D1 via the analytics queue.
- Deleting an offer cascades its offer assets and offer events. Payment orders are configured to retain the payment row and set the offer reference to NULL. Audit records are not cascaded.

### UPI payment records
- The Worker creates a UPI intent/reference; the customer uses their UPI app to make any actual payment.
- Submitted UTR is stored with the payment order and remains pending.
- Entitlement activation occurs only after an owner manually verifies the corresponding bank credit.
- Payment events and audit events are stored in D1.
- The app does not automatically confirm bank credits.
- No final published retention period for UTR/payment/audit records was found.

### Infrastructure / processors
- Cloudflare Pages, Workers and D1 are used for hosting, request processing and database storage.
- Do not claim a specific data residency, encryption certification, regulatory compliance, or deletion SLA unless separately evidenced and approved.

## Draft privacy notice (Marathi)

> **गोपनीयता धोरण**
>
> **स्थानिक डिझाईन संपादक:** तुमचे डिझाईन प्रकल्प आणि संपादनासाठी निवडलेले फोटो या ब्राउझरच्या IndexedDB मध्ये साठवले जातात. सध्याच्या आवृत्तीत हे प्रकल्प किंवा फोटो Marathi Design Studio च्या Worker कडे अपलोड होत नाहीत. बाह्य फॉन्ट सेवा वापरली जाऊ शकते.
>
> **Business Studio आणि सार्वजनिक ऑफर्स:** ऑफर प्रकाशित करताना व्यवसायाचे नाव, मालकाचे नाव, फोन, पत्ता, वेळा, ऑफर मजकूर, मुदत आणि सार्वजनिक लिंक Cloudflare Worker व D1 डेटाबेसमध्ये साठवले जातात. सार्वजनिक ऑफर लिंक असलेली माहिती इतरांना दिसू शकते. सध्याच्या आवृत्तीत व्यवसायाचे फोटो सर्व्हरवर अपलोड होत नाहीत. ऑफर पाहणे, WhatsApp क्लिक, शेअर आणि QR स्कॅन यांसारख्या घटना विश्लेषणासाठी नोंदवल्या जाऊ शकतात.
>
> **UPI आणि पेमेंट संदर्भ:** UPI पेमेंट संदर्भ, सादर केलेला UTR, पेमेंट स्थिती आणि संबंधित ऑडिट नोंदी D1 मध्ये साठवल्या जातात आणि मालकाच्या पेमेंट पुनरावलोकन स्क्रीनवर दिसतात. UTR सादर केल्याने पेमेंट आपोआप निश्चित होत नाही; प्रत्यक्ष बँक क्रेडिट तपासल्यानंतरच मालक स्थिती बदलू शकतो.
>
> **साठवण आणि सेवा पुरवठादार:** Cloudflare Pages, Workers आणि D1 या सेवा होस्टिंग व डेटाबेस प्रक्रियेसाठी वापरल्या जातात. ऑफर हटवल्यास संबंधित ऑफर, तयार केलेली SVG मालमत्ता आणि ऑफर विश्लेषण नोंदी हटतात; संबंधित पेमेंट आणि ऑडिट नोंदी आपोआप हटत नाहीत. सर्व डेटा प्रकारांसाठी निश्चित retention कालावधी अद्याप प्रकाशित केलेला नाही.

## Decisions requiring owner approval

1. Legal business/operator name and customer-facing contact email/address.
2. Retention periods for business/offer data, analytics, payment/UTR records, admin sessions and audit events.
3. Customer data deletion/request channel and response SLA.
4. Whether public offer pages should display the business phone/address by default or require explicit consent.
5. Analytics disclosure/consent requirements and whether analytics can be disabled.
6. Refund policy: rejected UTR, duplicate transfer, mistaken payment, cancellation, service outage, entitlement revocation and refund processing timelines.
7. Final pricing (currently shown as experimental ₹99/month and ₹499/year) and whether taxes/GST are included.
8. Whether any paid plan should be enabled before refund terms and customer support contact are published.

## Refund policy

**No refund policy is approved or published.** Do not invent a refund promise, refund timeline, guarantee or non-refundable clause. Paid commercial onboarding remains NO-GO until the owner supplies and approves the policy and contact channel.

## Release gate

This draft is for review only. The UI privacy/terms copy must be rechecked against the final approved policy before commercial launch. Do not claim the draft itself satisfies legal requirements.
