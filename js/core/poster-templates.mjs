// Poster templates as SVG builders. Every visible word comes from `d`. Size 1080x1350.
// Fonts needed: Yatra One, Rozha One, Tiro Devanagari Marathi, Kalam, Noto Sans Devanagari.
const W=1080,H=1350, ctx=document.createElement("canvas").getContext("2d");
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const FAM={y:"'Yatra One'",r:"'Rozha One'",t:"'Tiro Devanagari Marathi'",k:"'Kalam'",n:"'Noto Sans Devanagari'"};
// Centred text that shrinks until it fits maxW; empty value draws nothing.
function T(s,y,size,fill,f="n",wt=800,maxW=920,x=540,extra=""){
  if(!s)return "";ctx.font=`${wt} ${size}px ${FAM[f]}`;const w=ctx.measureText(s).width;if(w>maxW)size=Math.floor(size*maxW/w);
  return `<text x="${x}" y="${y}" text-anchor="middle" font-family="${FAM[f]}" font-weight="${wt}" font-size="${size}" fill="${fill}" ${extra}>${esc(s)}</text>`;
}
let uid="";
const svg=(defs,body)=>`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><defs>${defs}<filter id="${uid}sh" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="10" stdDeviation="12" flood-opacity=".35"/></filter></defs>${body}</svg>`;
const lg=(id,a,b,x2=0,y2=1)=>`<linearGradient id="${uid}${id}" x1="0" y1="0" x2="${x2}" y2="${y2}"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient>`;
const rg=(id,a,b,cy=.42)=>`<radialGradient id="${uid}${id}" cx=".5" cy="${cy}" r=".75"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></radialGradient>`;
const ring=(cx,cy,r,n,col,op)=>{let s=`<g transform="translate(${cx} ${cy})" fill="none" stroke="${col}" stroke-width="2" opacity="${op}">`;for(const k of[1,.74,.5]){for(let i=0;i<n;i++)s+=`<ellipse cx="${r*k*.8}" rx="${r*k*.2}" ry="${r*k*.065}" transform="rotate(${i*360/n})"/>`;s+=`<circle r="${r*k*.58}"/>`}return s+"</g>"};
const flower=(x,y,r,a,b)=>{let s=`<g transform="translate(${x} ${y})">`;for(let i=0;i<10;i++)s+=`<ellipse cx="${r*.6}" rx="${r*.5}" ry="${r*.3}" fill="${a}" transform="rotate(${i*36})"/>`;for(let i=0;i<8;i++)s+=`<ellipse cx="${r*.3}" rx="${r*.3}" ry="${r*.18}" fill="${b}" transform="rotate(${i*45+20})"/>`;return s+`<circle r="${r*.18}" fill="#fff3c4"/></g>`};
const toran=()=>{let s=`<path d="M0 8Q540 70 1080 8" stroke="#6b4416" stroke-width="5" fill="none"/>`;for(let i=0;i<=18;i++){const x=i*60,y=8+124*(x/W)*(1-x/W);if(i%2)s+=`<path d="M${x} ${y}q32 48 0 112q-32-64 0-112" fill="#2f7d4a"/>`;else s+=flower(x,y+14,25,"#f08a00","#ffc233")+flower(x,y+56,19,"#e85d04","#ffb703")}return s};
const phone=p=>p?"☎ "+p:"";

export const TEMPLATES=[
{id:"diwali",label:"सण महासेल",svg:d=>(uid="diwali-",0)||svg(rg("bg","#99202f","#33040f")+lg("gold","#fff6c9","#dc9a2c"),
 `<rect width="${W}" height="${H}" fill="url(#${uid}bg)"/>${ring(540,610,660,32,"#f4c66a",.17)}${toran()}<rect x="34" y="34" width="1012" height="1282" rx="22" fill="none" stroke="#e9b957" stroke-width="3"/>`
 +T(d.name,262,96,"#ffe3a3","y",400)+T(d.title,360,46,"#f7c9a0","t",400)+T(d.offer,700,330,`url(#${uid}gold)`,"n",800,900,540,`filter="url(#${uid}sh)"`)+T(d.offerNote,816,82,"#fff6e6","y",400)
 +T(d.details,914,40,"#fbe5cf","n",600)+T(d.validity,990,38,"#ffd98a","n",600)
 +`<path d="M34 1080Q540 1032 1046 1080V1294q0 22-22 22H56q-22 0-22-22Z" fill="#f8e8c6"/>`+T(phone(d.phone),1176,68,"#5a0b18")+T(d.address,1250,36,"#7a3a20","n",600))},
{id:"fresh",label:"किराणा / भाजी",svg:d=>{uid="fresh-";let leaf="";for(const[x,y,r,k,c]of[[800,60,24,1.3,"#2f6b47"],[900,210,78,1.05,"#4f8a5b"],[720,0,-8,1,"#8ab583"],[-70,1000,-32,1.2,"#2f6b47"],[-40,1110,8,.9,"#8ab583"]])leaf+=`<g transform="translate(${x} ${y}) rotate(${r}) scale(${k})"><path d="M0 0C60-74 190-62 250 0C190 62 60 74 0 0Z" fill="${c}"/><path d="M8 0H230" stroke="#fff" stroke-opacity=".35" stroke-width="4"/></g>`;
 return svg("",`<rect width="${W}" height="${H}" fill="#f7f0e2"/><circle cx="850" cy="690" r="430" fill="#eddcbc"/>${leaf}`
 +T(d.name,170,74,"#1f4d36","y",400,640,400)+T(d.title,246,36,"#8a6a3f","n",600,640,400)+T(d.offerNote,520,160,"#1f4d36","r",400,940)+T(d.details,640,52,"#3b3b33","t",400,900)
 +(d.offer?`<g filter="url(#${uid}sh)"><circle cx="540" cy="850" r="180" fill="#c4502a"/></g><circle cx="540" cy="850" r="160" fill="none" stroke="#ffe9c9" stroke-width="3" stroke-dasharray="8 10"/>`+T(d.offer,890,116,"#fff","n",800,290):"")
 +T(d.validity,1082,36,"#8a3a1e","n",600)+`<rect x="60" y="1110" width="960" height="190" rx="36" fill="#1f4d36"/>`+T(phone(d.phone),1200,70,"#fff")+T(d.address,1264,34,"#cfe3d5","n",600))}},
{id:"hotel",label:"हॉटेल / टिफिन",svg:d=>{uid="hotel-";let steam="";for(const x of[470,540,610])steam+=`<path d="M${x} 640c-40-50 40-70 0-120s30-70 8-110" stroke="#f3d9a4" stroke-opacity=".55" stroke-width="9" stroke-linecap="round" fill="none"/>`;
 return svg(rg("bg","#3a2418","#120a06",.6)+lg("br","#f1cf87","#a8712a"),`<rect width="${W}" height="${H}" fill="url(#${uid}bg)"/><path d="M60 1310V330C60 130 280 50 540 50s480 80 480 280v980" fill="none" stroke="#c99a4a" stroke-width="3"/>`
 +T(d.name,230,100,"#f6dfae","r",400,820)+T(d.title,320,42,"#d9b98a","t",400,820)+steam
 +`<ellipse cx="540" cy="800" rx="300" ry="42" fill="#000" opacity=".35"/><path d="M290 660h500c0 110-110 170-250 170s-250-60-250-170Z" fill="url(#${uid}br)"/><ellipse cx="540" cy="660" rx="250" ry="34" fill="#f7e2ae"/><ellipse cx="540" cy="664" rx="214" ry="22" fill="#b5451f"/>`
 +T(d.offerNote,940,82,"#fff3d8","y",400)+T(d.offer,1052,100,"#ffb347")+T(d.details,1112,34,"#d9c4a0","n",600)+T(d.validity,1160,32,"#d9b98a","n",500)
 +T(phone(d.phone),1232,58,"#fff")+T(d.address,1290,32,"#c9ad82","n",500))}},
{id:"beauty",label:"सलून / ब्युटी",svg:d=>{uid="beauty-";let petals="";for(const[x,y,r]of[[90,110,120],[1000,1240,140],[1010,180,60],[80,1180,52]])petals+=flower(x,y,r,"#e9a0a8","#f6c7c2");
 return svg(lg("bg","#fbe9e4","#f1cfd0"),`<rect width="${W}" height="${H}" fill="url(#${uid}bg)"/>${petals}<path d="M190 1010V520a350 350 0 0 1 700 0v490Z" fill="#fff8f4" filter="url(#${uid}sh)"/><path d="M216 990V525a324 324 0 0 1 648 0v465Z" fill="none" stroke="#b76e79" stroke-width="2"/>`
 +T(d.name,110,66,"#6d2e46","r",400,720)+T(d.title,400,44,"#b76e79","t",400,520)+T(d.offerNote,530,86,"#6d2e46","r",400,590)+T(d.offer,740,190,"#8d3b5a","n",800,590)+T(d.details,850,38,"#5c4750","n",600,590)+T(d.validity,930,32,"#b76e79","n",600,590)
 +`<rect x="230" y="1070" width="620" height="112" rx="56" fill="#6d2e46"/>`+T(phone(d.phone),1146,54,"#fff","n",800,560)+T(d.address,1250,34,"#6d2e46","n",600,760))}},
{id:"suvichar",label:"सुविचार",svg:d=>{uid="suvichar-";let hills="";for(const[y,c]of[[900,"#c2602f"],[990,"#8f3f2b"],[1090,"#552536"],[1190,"#2c1630"]])hills+=`<path d="M0 ${y}Q200 ${y-150} 420 ${y-10}T800 ${y-40}T1080 ${y-70}V1350H0Z" fill="${c}"/>`;
 return svg(lg("bg","#f9b65c","#f7e2b6"),`<rect width="${W}" height="${H}" fill="url(#${uid}bg)"/><circle cx="540" cy="820" r="230" fill="#fff1c9"/><circle cx="540" cy="820" r="300" fill="#fff1c9" opacity=".35"/>${hills}`
 +T(d.title,150,52,"#8a3b16","y",400)+T(d.line1,360,88,"#3b1d12","k",700,800)+T(d.line2,490,88,"#3b1d12","k",700,800)+T(d.name,1275,44,"#ffe2b8","t",400))}},
{id:"wedding",label:"लग्न निमंत्रण",svg:d=>(uid="wedding-",0)||svg(rg("bg","#fffaf0","#f3e3c3")+lg("g2","#c9962e","#8f6417"),
 `<rect width="${W}" height="${H}" fill="url(#${uid}bg)"/><rect x="40" y="40" width="1000" height="1270" fill="none" stroke="url(#${uid}g2)" stroke-width="8"/><rect x="62" y="62" width="956" height="1226" fill="none" stroke="#b8862b" stroke-width="2"/>`
 +[[62,62],[1018,62],[62,1288],[1018,1288]].map(([x,y])=>ring(x,y,150,20,"#a8771f",.75)).join("")
 +T("॥ श्री गणेशाय नमः ॥",190,40,"#9a2a1f","t",400)+T(d.title,330,110,"#9a2a1f","y",400,800)+T(d.line1,430,38,"#6a4a24","t",400,800)
 +T(d.bride,580,124,"#7c1f17","r",400,820)+T("आणि",668,44,"#a8771f","t",400)+T(d.groom,800,124,"#7c1f17","r",400,820)
 +flower(540,900,44,"#d2452c","#f08a00")+T(d.validity,1022,52,"#4a2f14","n",800,800)+T(d.address,1100,40,"#6a4a24","n",600,800)+T(d.name,1210,36,"#8f6417","t",400,760))}
];
