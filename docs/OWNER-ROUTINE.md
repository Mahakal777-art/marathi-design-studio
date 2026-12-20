# Owner Daily Payment Routine | मालकाची रोजची पेमेंट प्रक्रिया

हा runbook रोज /owner admin console वापरणाऱ्या owner साठी आहे. Manual UPI verification fail-closed राहते: **UTR alone म्हणजे payment proof नाही; bank credit match + explicit owner approval शिवाय entitlement activate होत नाही.** All amounts are integer paise.

## 1. Daily approve queue | रोजची pending queue

- /owner मध्ये sign in करा; Pending queue उघडा. UTR submitted असलेले orders आधी review करा; मग इतर pending orders.
- प्रत्येक order साठी payment reference, plan, exact amount, business/offer आणि UTR bank statement / UPI app मधील credit शी independently match करा.
- Amount paise मध्येच compare करा (उदा. ₹99.07 = 9907 paise). नाव किंवा UTR string जुळली म्हणून approve करू नका.
- Exact credit match झाल्यावरच Approve payment · Verify bank credit वापरा. UTR submit झाल्याने status pending राहायला हवा; approval आधी UI ने Paid म्हणू नये.
- Mismatch, duplicate UTR किंवा bank credit न दिसल्यास approve करू नका. कारण नोंदवून pending/reject review करा; guess करू नका.

## 2. Late payments | मुदत संपलेली पेमेंट

- EXPIRED, UTR submitted वेगळे filter/review करा. Expiry म्हणजे credit झाले किंवा entitlement मिळाले असे नाही.
- Bank credit exact reference/amount/UTR शी जुळल्यासच Approve late payment वापरा. Credit नसेल किंवा mismatch असेल तर approval थांबवा आणि case owner review साठी ठेवा.
- Late approval note/audit event तपासा. Expired order साठी normal approval shortcut वापरू नका.

## 3. Refunds and reversals | परतावा आणि access बंद करणे

- Actual refund bank किंवा UPI app मधून owner स्वतंत्रपणे process करतो; app पैसे परत पाठवत नाही.
- Bank reversal/refund confirmation पाहिल्यानंतरच /owner मधील Reversed / refund review flow वापरून entitlement revoke करा.
- Refund झाल्याचा पुरावा नसताना access revoke करू नका. Reversal note आणि audit history ठेवा; payment/order records delete करू नका.

## 4. Bank CSV reconciliation | बँक CSV जुळवणी

- Bank portal मधून date range साठी CSV export करा. Local/offline copy वापरा; public repo, PR, chat किंवा issue मध्ये CSV upload करू नका.
- Relevant columns: transaction date/time, credit/debit direction, amount, UTR/reference, bank status. Unrelated account/customer columns share करू नका.
- Amount decimal rounding न करता paise मध्ये convert करा; प्रत्येक MDS order चा exact amount + UTR + credit direction match करा.
- Match outcomes नोंदवा: matched, not found, duplicate, amount mismatch, reversed. Duplicate UTR किंवा unmatched credit ला auto-approve करू नका.
- Reconciliation summary आणि unresolved cases ठेवा; original bank file सुरक्षित owner storage मध्येच ठेवा.

## 5. Telegram alerts | Telegram सूचना तपासणी

- /api/health मधील telegram_configured boolean true आहे का तेच तपासा; token किंवा chat identifier कधीही print/share करू नका.
- UTR submission नंतर expected notification मिळाली का ते recent owner activity शी cross-check करा. Alert missing असला तरी order status बदलू नका; Worker logs मधील telegram.failed / telegram.skipped event owner dashboard मधून तपासा.
- Telegram हा सूचना channel आहे, bank proof नाही. Alert आला तरी independent bank match आणि explicit approval आवश्यक आहे.

## End of day | दिवसाअखेरीस

- Remaining pending, expired-with-UTR आणि unmatched bank credits यांची count-only summary करा.
- Verified/approved orders आणि audit history spot-check करा. UTR-only orders साठी entitlement नसल्याची खात्री करा.
- No secret, VPA, payee value, phone-like identifier, UTR, bank CSV किंवा customer details in Git/PR/logs. Placeholders only in documentation: <PAYEE_NAME>, <UPI_VPA>, <TELEGRAM_CHAT_ID>.
