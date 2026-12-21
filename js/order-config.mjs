// Public order configuration for "आम्ही बनवून देतो" custom Marathi designs.
// UPI ID and WhatsApp order number come from this single config file.
export const ORDER_CONFIG = Object.freeze({
  upiId: "9284769061@ptaxis",
  payeeName: "HEMANT BHAGWAT PATIL",
  whatsappNumber: "+919284769061",
  paymentNote: "पेमेंटनंतर WhatsApp वर स्क्रीनशॉट पाठवा आणि बँक व्यवहार क्रमांक नोंदवा (UTR). मालक बँक खात्यात रक्कम तपासल्यानंतरच डिझाईन सुरू होते. हे पेमेंट manual पडताळणीने तपासले जाते.",
  deliveryNote: "ऑर्डरची माहिती आणि पेमेंट पडताळल्यानंतर २ कामकाजाच्या दिवसांत पहिले डिझाईन WhatsApp वर मिळेल. जास्तीत जास्त २ सुधारणा समाविष्ट आहेत.",
  refundNote: "डिझाईन सुरू होण्यापूर्वी ऑर्डर रद्द केल्यास पूर्ण रक्कम परत. ठरलेल्या वेळेत डिलिव्हरी न झाल्यास ५ कामकाजाच्या दिवसांत पूर्ण परतावा. डिलिव्हरीनंतर केवळ नॉन-डिलिव्हरी किंवा तांत्रिक दोषासाठी परतावा.",
  offers: Object.freeze([
    Object.freeze({
      id: "new-year-poster",
      title: "नववर्ष पोस्टर",
      price: "₹९९",
      description: "तुमच्या नावाने, फोटोने किंवा दुकानाच्या नावाने तयार नववर्ष शुभेच्छा पोस्टर.",
      delivery: "२ कामकाजाच्या दिवसांत",
      message: "नमस्कार, मला नववर्ष पोस्टर (₹९९) बनवून हवे आहे. कृपया पुढील माहिती विचारा."
    }),
    Object.freeze({
      id: "festival-pack-3",
      title: "३ पोस्टर सण पॅक",
      price: "₹२४९",
      description: "एकाच व्यवसायासाठी ३ वेगवेगळे सणाचे पोस्टर — एका ऑर्डरमध्ये तयार.",
      delivery: "३ कामकाजाच्या दिवसांत",
      message: "नमस्कार, मला ३ पोस्टरांचा सण पॅक (₹२४९) बनवून हवा आहे. कृपया पुढील माहिती विचारा."
    }),
    Object.freeze({
      id: "marriage-biodata",
      title: "लग्न बायोडाटा",
      price: "₹१४९",
      description: "मराठीत सुंदर, छापण्यायोग्य लग्न बायोडाटा — तुमची माहिती आणि फोटोसह.",
      delivery: "२ कामकाजाच्या दिवसांत",
      message: "नमस्कार, मला लग्न बायोडाटा (₹१४९) बनवून हवा आहे. कृपया पुढील माहिती विचारा."
    })
  ])
});

export function offerWhatsAppUrl(offer) {
  const number = String(ORDER_CONFIG.whatsappNumber || "").replace(/[^0-9]/g, "");
  const text = String(offer?.message || "").trim();
  if (!/^91[6-9][0-9]{9}$/.test(number) || !text) return "";
  return "https://wa.me/" + number + "?text=" + encodeURIComponent(text);
}

export function orderUpiUri() {
  return "upi://pay?pa=" + encodeURIComponent(ORDER_CONFIG.upiId)
    + "&pn=" + encodeURIComponent(ORDER_CONFIG.payeeName)
    + "&cu=INR&tn=" + encodeURIComponent("Marathi Design Studio order");
}

export function findOffer(offerId) {
  return ORDER_CONFIG.offers.find((offer) => offer.id === offerId) || null;
}
