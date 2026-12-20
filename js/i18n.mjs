const STORAGE_KEY = "mds_checkout_lang";

export const MESSAGES = {
  mr: {
    brand: "मराठी डिझाइन स्टुडिओ",
    skip: "मुख्य मजकुरावर जा",
    lang_label: "भाषा",
    lang_mr: "मराठी",
    lang_en: "English",
    page_title: "UPI पेमेंट",
    back_editor: "← एडिटरवर परत",
    loading_title: "पेमेंट तयार होत आहे…",
    loading_note: "कृपया थांबा. QR लवकरच दिसेल.",
    signin_title: "आधी ऑफर प्रकाशित करा",
    signin_note: "पेमेंट सुरू करण्यासाठी याच ब्राउझरमध्ये ऑफर प्रकाशित करा. व्यवस्थापन कोड या ब्राउझरमध्ये जतन केलेला असतो.",
    plan_title: "योजना निवडा",
    plan_note: "किंमतीत १–९९ पैशांचा युनिक फरक जोडला जातो, जेणेकरून तुमचे पेमेंट ओळखता येईल.",
    plan_monthly: "मासिक",
    plan_yearly: "वार्षिक",
    plan_monthly_desc: "३० दिवसांसाठी व्यवसाय सदस्यता",
    plan_yearly_desc: "३६५ दिवसांसाठी व्यवसाय सदस्यता",
    plan_price_monthly: "₹९९ + ०.०१–०.९९",
    plan_price_yearly: "₹४९९ + ०.०१–०.९९",
    choose_monthly: "मासिक योजना निवडा",
    choose_yearly: "वार्षिक योजना निवडा",
    retry: "पुन्हा प्रयत्न करा",
    step_pay: "पेमेंट",
    step_utr: "UTR नोंदवा",
    step_pending: "पडताळणी बाकी",
    exact_amount_label: "नेमकी रक्कम भरा",
    copy_amount: "रक्कम कॉपी करा",
    copied: "कॉपी झाले",
    payee_label: "प्राप्तकर्ता",
    upi_id_label: "UPI आयडी",
    copy_upi: "UPI आयडी कॉपी करा",
    scan_qr: "QR स्कॅन करून पेमेंट करा",
    qr_alt: "या ऑर्डरसाठी UPI पेमेंट QR कोड",
    qr_note: "कोणत्याही UPI अ‍ॅपने स्कॅन करा. रक्कम बदलू नका.",
    pay_with_upi: "UPI अ‍ॅपमध्ये पेमेंट करा",
    countdown_label: "ऑर्डर वैध राहण्याची वेळ",
    countdown_expired: "ऑर्डरची वेळ संपली",
    order_ref_label: "ऑर्डर संदर्भ",
    copy_ref: "संदर्भ कॉपी करा",
    paid_cta: "पेमेंट केले? UTR नोंदवा",
    utr_title: "बँक व्यवहार क्रमांक नोंदवा (UTR)",
    utr_label: "१२ अंकी UTR क्रमांक",
    utr_placeholder: "उदा. १२३४५६७८९०१२",
    utr_hint: "UTR तुमच्या UPI अ‍ॅपमधील पेमेंट तपशीलात दिसतो.",
    utr_error_required: "UTR क्रमांक भरा.",
    utr_error_format: "UTR मध्ये बरोबर १२ अंक असावेत.",
    utr_error_duplicate: "हा UTR दुसऱ्या ऑर्डरसाठी वापरला आहे. तपासून पुन्हा प्रयत्न करा.",
    utr_error_generic: "UTR नोंदवता आला नाही. कृपया पुन्हा प्रयत्न करा.",
    utr_submit: "UTR नोंदवा",
    utr_submitting: "नोंदवत आहे…",
    utr_help_summary: "GPay, PhonePe किंवा Paytm मध्ये UTR कसा शोधायचा?",
    utr_help_gpay: "GPay: पेमेंट झाल्यावर Payment details उघडा आणि UTR क्रमांक कॉपी करा.",
    utr_help_phonepe: "PhonePe: Transactions मध्ये पेमेंट उघडा आणि Transaction ID मधील १२ अंक कॉपी करा.",
    utr_help_paytm: "Paytm: Balance & History मध्ये पेमेंट उघडा आणि UPI Transaction ID कॉपी करा.",
    utr_help_alt: "UTR न मिळाल्यास बँक SMS मधील १२ अंकी संदर्भ क्रमांक वापरा.",
    pending_title: "पडताळणी बाकी",
    pending_note: "तुमचा UTR नोंदवला आहे. मालक बँक खात्यात रक्कम तपासल्यानंतरच पेमेंट मंजूर होईल.",
    pending_note_late: "ऑर्डरची वेळ संपल्यानंतर UTR नोंदवला आहे. मालक पडताळणी करेपर्यंत पेमेंट बाकी आहे.",
    view_status: "ऑर्डर स्थिती पहा",
    status_title: "ऑर्डर स्थिती",
    status_refresh: "स्थिती रीफ्रेश करा",
    status_loading: "स्थिती लोड होत आहे…",
    status_error: "ऑर्डर स्थिती मिळाली नाही.",
    status_back: "पेमेंट पेजवर परत",
    status_timeline_title: "पेमेंट प्रवास",
    status_step_created: "ऑर्डर तयार",
    status_step_utr: "UTR नोंदवला",
    status_step_review: "मालक पडताळणी",
    status_step_done: "पूर्ण",
    status_step_pending: "बाकी",
    status_step_rejected: "नाकारले",
    status_amount: "रक्कम",
    status_order: "ऑर्डर संदर्भ",
    status_created: "तयार झाली",
    status_utr_time: "UTR नोंदवला",
    status_expires: "वैधता",
    status_reason: "कारण",
    status_support: "मदत घ्या",
    state_pending: "पेमेंट बाकी",
    state_submitted: "UTR नोंदवला · पडताळणी बाकी",
    state_approved: "पेमेंट मंजूर",
    state_rejected: "पेमेंट नाकारले",
    state_expired: "ऑर्डरची वेळ संपली",
    state_late_payable: "ऑर्डर संपली · UTR पडताळणी बाकी",
    state_reversed: "परतावा / रद्द नोंद",
    state_note_pending: "QR स्कॅन करून नेमकी रक्कम भरा.",
    state_note_submitted: "मालक बँक खात्यात रक्कम तपासल्यानंतरच मंजूर होईल.",
    state_note_approved: "मालकाने बँक खात्यातील रक्कम तपासून पेमेंट मंजूर केले आहे.",
    state_note_rejected: "मालकाने हे पेमेंट नाकारले. कारण खाली दिले आहे.",
    state_note_expired: "या ऑर्डरची वेळ संपली आहे. नवीन QR तयार करा.",
    state_note_late_payable: "ऑर्डरची वेळ संपली आहे, पण UTR नोंदवला आहे. मालक पडताळणी करू शकतो.",
    state_note_reversed: "प्रवेश रद्द केला आहे. बँकेतून परतावा स्वतंत्रपणे हाताळला जातो.",
    error_title: "पेमेंट सुरू करता आले नाही",
    error_retry_hint: "जर समस्या राहिली तर काही वेळाने पुन्हा प्रयत्न करा.",
    error_no_auth: "ऑफरचा व्यवस्थापन कोड या ब्राउझरमध्ये सापडला नाही. आधी ऑफर प्रकाशित करा.",
    error_network: "इंटरनेट कनेक्शन तपासा आणि पुन्हा प्रयत्न करा.",
    support_fallback: "मदतीसाठी मालकाशी संपर्क करा.",
    footer_note: "सुरक्षित UPI पेमेंट · पडताळणी मॅन्युअल"
  },
  en: {
    brand: "Marathi Design Studio",
    skip: "Skip to main content",
    lang_label: "Language",
    lang_mr: "मराठी",
    lang_en: "English",
    page_title: "UPI payment",
    back_editor: "← Back to editor",
    loading_title: "Preparing payment…",
    loading_note: "Please wait. The QR will appear shortly.",
    signin_title: "Publish your offer first",
    signin_note: "Publish an offer in this browser before starting payment. The management code is saved in this browser.",
    plan_title: "Choose a plan",
    plan_note: "A unique 1–99 paise difference is added so your payment can be matched exactly.",
    plan_monthly: "Monthly",
    plan_yearly: "Yearly",
    plan_monthly_desc: "Business membership for 30 days",
    plan_yearly_desc: "Business membership for 365 days",
    plan_price_monthly: "₹99 + 0.01–0.99",
    plan_price_yearly: "₹499 + 0.01–0.99",
    choose_monthly: "Choose monthly plan",
    choose_yearly: "Choose yearly plan",
    retry: "Try again",
    step_pay: "Pay",
    step_utr: "Submit UTR",
    step_pending: "Verification pending",
    exact_amount_label: "Pay the exact amount",
    copy_amount: "Copy amount",
    copied: "Copied",
    payee_label: "Payee",
    upi_id_label: "UPI ID",
    copy_upi: "Copy UPI ID",
    scan_qr: "Scan the QR to pay",
    qr_alt: "UPI payment QR code for this order",
    qr_note: "Scan with any UPI app. Do not change the amount.",
    pay_with_upi: "Pay with UPI app",
    countdown_label: "Order time left",
    countdown_expired: "Order expired",
    order_ref_label: "Order reference",
    copy_ref: "Copy reference",
    paid_cta: "Paid? Submit UTR",
    utr_title: "Submit bank transaction number (UTR)",
    utr_label: "12-digit UTR number",
    utr_placeholder: "e.g. 123456789012",
    utr_hint: "Find the UTR in your UPI app payment details.",
    utr_error_required: "Enter the UTR number.",
    utr_error_format: "UTR must be exactly 12 digits.",
    utr_error_duplicate: "This UTR is already used on another order. Check it and try again.",
    utr_error_generic: "Could not submit the UTR. Please try again.",
    utr_submit: "Submit UTR",
    utr_submitting: "Submitting…",
    utr_help_summary: "How to find the UTR in GPay, PhonePe or Paytm?",
    utr_help_gpay: "GPay: Open Payment details after paying and copy the UTR number.",
    utr_help_phonepe: "PhonePe: Open the payment in Transactions and copy the 12 digits shown as Transaction ID.",
    utr_help_paytm: "Paytm: Open the payment in Balance & History and copy the UPI Transaction ID.",
    utr_help_alt: "If you cannot find the UTR, use the 12-digit reference in your bank SMS.",
    pending_title: "Verification pending",
    pending_note: "Your UTR is submitted. Payment is approved only after the owner checks the credit in the bank account.",
    pending_note_late: "The UTR was submitted after the order expired. Payment stays pending until the owner reviews it.",
    view_status: "View order status",
    status_title: "Order status",
    status_refresh: "Refresh status",
    status_loading: "Loading status…",
    status_error: "Could not load order status.",
    status_back: "Back to payment",
    status_timeline_title: "Payment progress",
    status_step_created: "Order created",
    status_step_utr: "UTR submitted",
    status_step_review: "Owner verification",
    status_step_done: "Complete",
    status_step_pending: "Pending",
    status_step_rejected: "Rejected",
    status_amount: "Amount",
    status_order: "Order reference",
    status_created: "Created",
    status_utr_time: "UTR submitted",
    status_expires: "Valid until",
    status_reason: "Reason",
    status_support: "Get support",
    state_pending: "Payment pending",
    state_submitted: "UTR submitted · Verification pending",
    state_approved: "Payment approved",
    state_rejected: "Payment rejected",
    state_expired: "Order expired",
    state_late_payable: "Order expired · UTR pending review",
    state_reversed: "Reversed / refund review",
    state_note_pending: "Scan the QR and pay the exact amount.",
    state_note_submitted: "Approval happens only after the owner checks the bank credit.",
    state_note_approved: "The owner verified the bank credit and approved this payment.",
    state_note_rejected: "The owner rejected this payment. The reason is shown below.",
    state_note_expired: "This order expired. Create a new QR.",
    state_note_late_payable: "The order expired, but a UTR was submitted. The owner can review it.",
    state_note_reversed: "Access is revoked. Any bank refund is handled separately.",
    error_title: "Could not start payment",
    error_retry_hint: "If the problem continues, try again after some time.",
    error_no_auth: "The offer management code was not found in this browser. Publish the offer first.",
    error_network: "Check your internet connection and try again.",
    support_fallback: "Contact the owner for help.",
    footer_note: "Secure UPI payment · Manual verification"
  }
};

export const SUPPORTED_LANGUAGES = Object.keys(MESSAGES);

export function normalizeLanguage(value) {
  return String(value || "").toLowerCase().startsWith("en") ? "en" : "mr";
}

export function getLanguage() {
  try {
    const saved = typeof localStorage !== "undefined" ? localStorage.getItem(STORAGE_KEY) : "";
    if (saved) return normalizeLanguage(saved);
  } catch {}
  try {
    return normalizeLanguage(typeof navigator !== "undefined" ? navigator.language : "mr");
  } catch {
    return "mr";
  }
}

export function setLanguage(lang) {
  const next = normalizeLanguage(lang);
  try {
    if (typeof localStorage !== "undefined") localStorage.setItem(STORAGE_KEY, next);
  } catch {}
  return next;
}

export function t(key, lang = getLanguage()) {
  const normalized = normalizeLanguage(lang);
  return MESSAGES[normalized][key] ?? MESSAGES.mr[key] ?? key;
}

export function applyTranslations(root = document, lang = getLanguage()) {
  const normalized = normalizeLanguage(lang);
  if (typeof document !== "undefined") document.documentElement.lang = normalized;
  if (!root?.querySelectorAll) return;
  for (const element of root.querySelectorAll("[data-i18n]")) {
    element.textContent = t(element.dataset.i18n, normalized);
  }
  for (const element of root.querySelectorAll("[data-i18n-placeholder]")) {
    element.setAttribute("placeholder", t(element.dataset.i18nPlaceholder, normalized));
  }
  for (const element of root.querySelectorAll("[data-i18n-aria-label]")) {
    element.setAttribute("aria-label", t(element.dataset.i18nAriaLabel, normalized));
  }
  if (typeof document !== "undefined") {
    document.title = t("page_title", normalized) + " · " + t("brand", normalized);
  }
}
