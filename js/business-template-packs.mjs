export const BUSINESS_TEMPLATE_PACK_VERSION=1;
export const BUSINESS_TEMPLATE_PACKS=Object.freeze([
 {id:"coaching-new-batch",category:"coaching",label:"क्लासेस · नवीन बॅच",headline:"नवीन बॅच सुरू होत आहे",description:"प्रवेश सुरू आहेत. वेळ आणि अभ्यासक्रमासाठी संपर्क करा.",badge:"प्रवेश सुरू",price:"",validity:""},
 {id:"food-tiffin-menu",category:"food",label:"टिफिन · मेनू",headline:"घरगुती टिफिन सेवा",description:"आजचा मेनू आणि वेळ जाणून घेण्यासाठी WhatsApp करा.",badge:"ऑर्डर सुरू",price:"",validity:""},
 {id:"retail-new-stock",category:"retail",label:"किराणा · नवीन स्टॉक",headline:"नवीन माल उपलब्ध",description:"वस्तूंची उपलब्धता आणि दरांसाठी दुकानाशी संपर्क करा.",badge:"नवीन आगमन",price:"",validity:""},
 {id:"clothing-festive",category:"clothing",label:"कपडे · नवीन कलेक्शन",headline:"नवीन कलेक्शन उपलब्ध",description:"डिझाईन, रंग आणि आकार पाहण्यासाठी भेट द्या.",badge:"नवीन कलेक्शन",price:"",validity:""},
 {id:"salon-appointment",category:"salon",label:"सलून · अपॉइंटमेंट",headline:"अपॉइंटमेंट बुकिंग सुरू",description:"सेवा, वेळ आणि उपलब्ध स्लॉटसाठी संपर्क करा.",badge:"बुकिंग सुरू",price:"",validity:""},
 {id:"repair-service",category:"repair",label:"दुरुस्ती · सेवा",headline:"दुरुस्ती व सेवा उपलब्ध",description:"समस्या आणि सेवा क्षेत्र सांगून अंदाजित वेळ विचारा.",badge:"संपर्क करा",price:"",validity:""}
]);
export function applyBusinessTemplate(form,id){
 const pack=BUSINESS_TEMPLATE_PACKS.find(item=>item.id===id);
 if(!pack)throw new Error("Unknown business template pack.");
 return {...form,bizHead:pack.headline,bizDesc:pack.description,bizBadge:pack.badge,bizPrice:pack.price,bizValid:pack.validity,bizTemplateId:pack.id,bizTemplateVersion:BUSINESS_TEMPLATE_PACK_VERSION};
}
