#!/usr/bin/env node
// Prints today's ready-to-forward Marathi promo message (India time). No external services.
import { pathToFileURL } from "node:url";

const SITE = "https://marathi-design-studio-full.pages.dev/";

// Fixed calendar dates only (MM-DD). Lunar festivals change every year and are not guessed.
export const OCCASIONS = {
  "01-01": "नवीन वर्ष", "01-12": "राजमाता जिजाऊ जयंती", "01-26": "प्रजासत्ताक दिन",
  "02-19": "छत्रपती शिवाजी महाराज जयंती", "02-27": "मराठी भाषा गौरव दिन",
  "04-14": "डॉ. बाबासाहेब आंबेडकर जयंती", "05-01": "महाराष्ट्र दिन",
  "08-15": "स्वातंत्र्य दिन", "09-05": "शिक्षक दिन", "10-02": "गांधी जयंती"
};

// Index 0 is Sunday.
const WEEKDAY = [
  "🌼 रविवारच्या शुभेच्छा! आपल्या नावासह सुविचार कार्ड बनवा आणि घरच्यांना पाठवा.",
  "💪 नवीन आठवडा! आपल्या नावाचा प्रेरणादायी सुविचार तयार करा.",
  "🏪 दुकानदारांनो, आजची ऑफर पोस्टरवर टाका आणि WhatsApp status ला लावा.",
  "💌 घरी कार्यक्रम आहे? मराठी निमंत्रण पत्रिका मोबाईलवर तयार करा.",
  "📄 लग्नासाठी बायोडाटा हवा? मोबाईलवर मराठी बायोडाटा बनवा.",
  "🍱 हॉटेल, टिफिन, सलून: शनिवार-रविवारची ऑफर आजच पोस्टरवर टाका.",
  "🙏 सुप्रभात! आजचा सुविचार तुमच्या नावाने पाठवा."
];

export function dailyPost(date) {
  const day = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(date);
  const at = (offset) => new Date(Date.parse(day + "T00:00:00Z") + offset * 86400000);
  let line = WEEKDAY[at(0).getUTCDay()];
  for (let offset = 0; offset <= 7; offset++) {
    const name = OCCASIONS[at(offset).toISOString().slice(5, 10)];
    if (!name) continue;
    line = offset === 0
      ? `🎉 आज ${name}! तुमच्या स्वतःच्या नावाने शुभेच्छा कार्ड पाठवा.`
      : `📅 ${name} ${offset} दिवसांवर आहे. तुमच्या नावाचे शुभेच्छा कार्ड आत्ताच तयार ठेवा.`;
    break;
  }
  return { day, message: `${line}\nमोफत, लॉगिन नाही.\n👉 ${SITE}` };
}

if (import.meta.url === pathToFileURL(process.argv[1] || "").href) {
  const { day, message } = dailyPost(new Date());
  console.log(JSON.stringify({
    title: `आजचा MDS संदेश ${day}`,
    body: "खालील संदेश copy करा आणि WhatsApp status / group वर पाठवा. सोबत MDS मध्ये बनवलेले एक card जोडा.\n\n```\n" + message + "\n```"
  }));
}
