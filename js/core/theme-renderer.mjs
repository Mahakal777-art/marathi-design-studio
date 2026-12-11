/**
 * Procedural theme renderer migrated from the legacy design engine.
 * The original theme primitives and five working themes are retained here;
 * Mumbai is completed as an independent Marine Drive / skyline theme.
 */
export function drawThemeBackground(ctx, project, assets = {}) {
  const S = { ...project.design, size: project.design.sizeKey || (project.document.size.height === 1920 ? "story" : "square") };
  const IMG = { bg: assets.bg || null };
  const w = project.document.size.width, h = project.document.size.height;
  function drawImageCover(img,x,y,width,height,zoom=1,px=0,py=0) {
    const ir=img.width/img.height, br=width/height; let dw,dh;
    if(ir>br){dh=height*zoom;dw=dh*ir}else{dw=width*zoom;dh=dw/ir}
    const maxOx=(dw-width)/2,maxOy=(dh-height)/2;
    const ox=Math.max(-maxOx,Math.min(maxOx,px*width)),oy=Math.max(-maxOy,Math.min(maxOy,py*height));
    ctx.drawImage(img,x+(width-dw)/2+ox,y+(height-dh)/2+oy,dw,dh);
  }
/* ---- Decorative primitives ---- */
function paisley(x,y,s,color){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.fillStyle=color;ctx.beginPath();ctx.moveTo(0,-20);ctx.bezierCurveTo(18,-20,22,8,8,18);ctx.bezierCurveTo(-4,26,-18,14,-14,0);ctx.bezierCurveTo(-11,-12,-6,-20,0,-20);ctx.fill();ctx.restore()}
function peacockFeather(x,y,s,rot){ctx.save();ctx.translate(x,y);ctx.rotate(rot);ctx.scale(s,s);
 ctx.fillStyle='#0f6b4e';ctx.beginPath();ctx.ellipse(0,0,26,40,0,0,Math.PI*2);ctx.fill();
 ctx.fillStyle='#17a589';ctx.beginPath();ctx.ellipse(0,2,19,30,0,0,Math.PI*2);ctx.fill();
 ctx.fillStyle='#1b4fb0';ctx.beginPath();ctx.ellipse(0,4,12,19,0,0,Math.PI*2);ctx.fill();
 ctx.fillStyle='#3b2060';ctx.beginPath();ctx.ellipse(0,6,6,10,0,0,Math.PI*2);ctx.fill();
 ctx.strokeStyle='rgba(232,180,74,.9)';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(0,40);ctx.lineTo(0,80);ctx.stroke();
 ctx.restore()}
function diya(x,y,s){ctx.save();ctx.translate(x,y);ctx.scale(s,s);
 const g=ctx.createRadialGradient(0,-26,2,0,-26,40);g.addColorStop(0,'rgba(255,230,120,.9)');g.addColorStop(1,'rgba(255,160,0,0)');ctx.fillStyle=g;ctx.beginPath();ctx.arc(0,-26,40,0,Math.PI*2);ctx.fill();
 ctx.fillStyle='#8c3a1f';ctx.beginPath();ctx.moveTo(-30,0);ctx.quadraticCurveTo(0,26,30,0);ctx.lineTo(24,-6);ctx.quadraticCurveTo(0,4,-24,-6);ctx.closePath();ctx.fill();
 ctx.fillStyle='#c9962d';ctx.beginPath();ctx.ellipse(0,-6,25,5,0,0,Math.PI*2);ctx.fill();
 ctx.fillStyle='#ff9f1a';ctx.beginPath();ctx.moveTo(0,-44);ctx.quadraticCurveTo(12,-22,0,-8);ctx.quadraticCurveTo(-12,-22,0,-44);ctx.fill();
 ctx.fillStyle='#fff3a0';ctx.beginPath();ctx.moveTo(0,-34);ctx.quadraticCurveTo(6,-20,0,-11);ctx.quadraticCurveTo(-6,-20,0,-34);ctx.fill();ctx.restore()}
function marigold(x,y,r,c1='#ff9f1a',c2='#ffd23f'){ctx.save();for(let i=0;i<14;i++){const a=i/14*Math.PI*2;ctx.fillStyle=i%2?c1:c2;ctx.beginPath();ctx.ellipse(x+Math.cos(a)*r*.55,y+Math.sin(a)*r*.55,r*.45,r*.28,a,0,Math.PI*2);ctx.fill()}ctx.fillStyle='#e07b00';ctx.beginPath();ctx.arc(x,y,r*.35,0,Math.PI*2);ctx.fill();ctx.restore()}
function toran(y,w){const n=Math.floor(w/74);for(let i=0;i<=n;i++){const x=i*(w/n);const sag=Math.sin(i/n*Math.PI)*34;ctx.strokeStyle='#2e7d32';ctx.lineWidth=5;if(i<n){ctx.beginPath();ctx.moveTo(x,y+sag);ctx.quadraticCurveTo(x+w/n/2,y+sag+22,x+w/n,y+Math.sin((i+1)/n*Math.PI)*34);ctx.stroke()}
 ctx.fillStyle='#2e7d32';ctx.beginPath();ctx.ellipse(x,y+sag+30,10,20,0,0,Math.PI*2);ctx.fill();marigold(x,y+sag+4,16);if(i%2)marigold(x+w/n/2,y+sag+28,12,'#ff6f00','#ffb300')}}
function swastik(x,y,s,c='#d7262a'){ctx.save();ctx.translate(x,y);ctx.strokeStyle=c;ctx.lineWidth=s*.18;ctx.lineCap='square';ctx.beginPath();ctx.moveTo(-s,0);ctx.lineTo(s,0);ctx.moveTo(0,-s);ctx.lineTo(0,s);ctx.moveTo(-s,0);ctx.lineTo(-s,-s);ctx.moveTo(0,-s);ctx.lineTo(s,-s);ctx.moveTo(s,0);ctx.lineTo(s,s);ctx.moveTo(0,s);ctx.lineTo(-s,s);ctx.stroke();ctx.fillStyle=c;[[-s/2,-s/2],[s/2,-s/2],[s/2,s/2],[-s/2,s/2]].forEach(p=>{ctx.beginPath();ctx.arc(p[0],p[1],s*.1,0,Math.PI*2);ctx.fill()});ctx.restore()}
function lotus(x,y,r,c='#ffb3c1',c2='#ff6f91'){ctx.save();ctx.translate(x,y);for(let i=0;i<8;i++){ctx.save();ctx.rotate(i/8*Math.PI*2);ctx.fillStyle=i%2?c:c2;ctx.beginPath();ctx.moveTo(0,0);ctx.quadraticCurveTo(r*.45,-r*.55,0,-r);ctx.quadraticCurveTo(-r*.45,-r*.55,0,0);ctx.fill();ctx.restore()}ctx.fillStyle='#ffd23f';ctx.beginPath();ctx.arc(0,0,r*.2,0,Math.PI*2);ctx.fill();ctx.restore()}
function mandala(x,y,R,color,alpha=.18){ctx.save();ctx.globalAlpha=alpha;ctx.strokeStyle=color;ctx.lineWidth=2;for(let ring=1;ring<=5;ring++){const r=R*ring/5;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.stroke();const n=8*ring;for(let i=0;i<n;i++){const a=i/n*Math.PI*2;ctx.beginPath();ctx.ellipse(x+Math.cos(a)*r,y+Math.sin(a)*r,R*.09,R*.045,a,0,Math.PI*2);ctx.stroke()}}
 for(let i=0;i<24;i++){const a=i/24*Math.PI*2;ctx.beginPath();ctx.moveTo(x+Math.cos(a)*R*.2,y+Math.sin(a)*R*.2);ctx.lineTo(x+Math.cos(a)*R,y+Math.sin(a)*R);ctx.stroke()}ctx.restore()}
function rays(x,y,R,color,alpha=.25){ctx.save();ctx.globalAlpha=alpha;ctx.fillStyle=color;for(let i=0;i<36;i++){const a=i/36*Math.PI*2,a2=a+Math.PI/36;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+Math.cos(a)*R,y+Math.sin(a)*R);ctx.lineTo(x+Math.cos(a2)*R,y+Math.sin(a2)*R);ctx.fill()}ctx.restore()}
function zariBorder(x,y,w,h,pad){ctx.save();ctx.strokeStyle='#e8b44a';ctx.lineWidth=14;ctx.strokeRect(x+pad,y+pad,w-pad*2,h-pad*2);ctx.lineWidth=3;ctx.strokeStyle='#fff1c2';ctx.strokeRect(x+pad+12,y+pad+12,w-pad*2-24,h-pad*2-24);ctx.strokeStyle='#e8b44a';ctx.lineWidth=2;ctx.strokeRect(x+pad-10,y+pad-10,w-pad*2+20,h-pad*2+20);
 // woven dots
 ctx.fillStyle='#7a0f4b';const step=28;for(let i=x+pad+step/2;i<x+w-pad;i+=step){ctx.beginPath();ctx.arc(i,y+pad,4,0,Math.PI*2);ctx.fill();ctx.beginPath();ctx.arc(i,y+h-pad,4,0,Math.PI*2);ctx.fill()}
 for(let j=y+pad+step/2;j<y+h-pad;j+=step){ctx.beginPath();ctx.arc(x+pad,j,4,0,Math.PI*2);ctx.fill();ctx.beginPath();ctx.arc(x+w-pad,j,4,0,Math.PI*2);ctx.fill()}
 // corner medallions
 [[x+pad,y+pad],[x+w-pad,y+pad],[x+pad,y+h-pad],[x+w-pad,y+h-pad]].forEach(p=>{ctx.fillStyle='#e8b44a';ctx.beginPath();ctx.arc(p[0],p[1],26,0,Math.PI*2);ctx.fill();ctx.fillStyle='#7a0f4b';ctx.beginPath();ctx.arc(p[0],p[1],16,0,Math.PI*2);ctx.fill();ctx.fillStyle='#17a589';ctx.beginPath();ctx.arc(p[0],p[1],7,0,Math.PI*2);ctx.fill()});ctx.restore()}
function warliMan(x,y,s,color='#fff'){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.fillStyle=color;ctx.strokeStyle=color;ctx.lineWidth=2.4;ctx.lineCap='round';
 ctx.beginPath();ctx.arc(0,-26,5,0,Math.PI*2);ctx.fill();
 ctx.beginPath();ctx.moveTo(-9,-20);ctx.lineTo(9,-20);ctx.lineTo(0,-2);ctx.closePath();ctx.fill();
 ctx.beginPath();ctx.moveTo(0,-2);ctx.lineTo(-9,16);ctx.lineTo(9,16);ctx.closePath();ctx.fill();
 ctx.beginPath();ctx.moveTo(-9,-18);ctx.lineTo(-20,-30);ctx.moveTo(9,-18);ctx.lineTo(20,-30);ctx.moveTo(-6,16);ctx.lineTo(-12,30);ctx.moveTo(6,16);ctx.lineTo(12,30);ctx.stroke();ctx.restore()}
function warliTree(x,y,s,color='#fff'){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.strokeStyle=color;ctx.lineWidth=2.2;ctx.beginPath();ctx.moveTo(0,30);ctx.lineTo(0,-10);ctx.stroke();for(let i=0;i<7;i++){const a=-Math.PI/2+(i-3)*.42;ctx.beginPath();ctx.moveTo(0,-10);ctx.lineTo(Math.cos(a)*26,-10+Math.sin(a)*26);ctx.stroke();ctx.beginPath();ctx.arc(Math.cos(a)*26,-10+Math.sin(a)*26,3,0,Math.PI*2);ctx.fillStyle=color;ctx.fill()}ctx.restore()}
function warliSun(x,y,r,color='#fff'){ctx.save();ctx.strokeStyle=color;ctx.lineWidth=2.5;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.stroke();for(let i=0;i<16;i++){const a=i/16*Math.PI*2;ctx.beginPath();ctx.moveTo(x+Math.cos(a)*(r+6),y+Math.sin(a)*(r+6));ctx.lineTo(x+Math.cos(a)*(r+18),y+Math.sin(a)*(r+18));ctx.stroke()}ctx.restore()}
function warliBand(y,w,color){for(let x=50;x<w-40;x+=70){warliMan(x,y,1,color)}ctx.strokeStyle=color;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(30,y-44);ctx.lineTo(w-30,y-44);ctx.moveTo(30,y+40);ctx.lineTo(w-30,y+40);ctx.stroke();for(let x=30;x<w-30;x+=22){ctx.beginPath();ctx.moveTo(x,y-44);ctx.lineTo(x+11,y-56);ctx.lineTo(x+22,y-44);ctx.stroke()}}
function archMehraab(cx,topY,w,h){ctx.save();ctx.strokeStyle='#c9962d';ctx.lineWidth=10;ctx.beginPath();ctx.moveTo(cx-w/2,topY+h);ctx.lineTo(cx-w/2,topY+h*.45);
 const n=7;for(let i=0;i<n;i++){const a1=Math.PI+i/n*Math.PI,a2=Math.PI+(i+1)/n*Math.PI;const r=w/2;const mx=cx+Math.cos((a1+a2)/2)*(r+34),my=topY+h*.45+Math.sin((a1+a2)/2)*(r*.9+34);ctx.quadraticCurveTo(mx,my,cx+Math.cos(a2)*r,topY+h*.45+Math.sin(a2)*r*.9)}
 ctx.lineTo(cx+w/2,topY+h);ctx.stroke();ctx.lineWidth=3;ctx.strokeStyle='#8a5a00';ctx.stroke();
 ctx.fillStyle='#c9962d';ctx.beginPath();ctx.moveTo(cx,topY+h*.45-w/2*.9-50);ctx.lineTo(cx+16,topY+h*.45-w/2*.9-10);ctx.lineTo(cx,topY+h*.45-w/2*.9+6);ctx.lineTo(cx-16,topY+h*.45-w/2*.9-10);ctx.closePath();ctx.fill();ctx.restore()}
function divider(cx,y,w,color='#c9962d'){ctx.save();ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(cx-w/2,y);ctx.lineTo(cx-40,y);ctx.moveTo(cx+40,y);ctx.lineTo(cx+w/2,y);ctx.stroke();ctx.beginPath();ctx.moveTo(cx,y-14);ctx.lineTo(cx+14,y);ctx.lineTo(cx,y+14);ctx.lineTo(cx-14,y);ctx.closePath();ctx.fill();[cx-28,cx+28].forEach(x=>{ctx.beginPath();ctx.arc(x,y,5,0,Math.PI*2);ctx.fill()});[cx-w/2,cx+w/2].forEach(x=>{ctx.beginPath();ctx.arc(x,y,6,0,Math.PI*2);ctx.fill()});ctx.restore()}
function fortSilhouette(y,w,color){ctx.save();ctx.fillStyle=color;ctx.beginPath();ctx.moveTo(0,y+120);ctx.lineTo(0,y+40);
 let x=0;while(x<w){const seg=60+((x*7)%50);const hgt=((x*13)%60);ctx.lineTo(x,y+10-hgt);ctx.lineTo(x+seg*.3,y+10-hgt);if(((x/60)|0)%3===0){ctx.lineTo(x+seg*.3,y-30-hgt);ctx.lineTo(x+seg*.45,y-30-hgt);ctx.lineTo(x+seg*.45,y-18-hgt);ctx.lineTo(x+seg*.6,y-18-hgt);ctx.lineTo(x+seg*.6,y-30-hgt);ctx.lineTo(x+seg*.75,y-30-hgt);ctx.lineTo(x+seg*.75,y+10-hgt)}else{ctx.lineTo(x+seg*.5,y-10-hgt);ctx.lineTo(x+seg*.7,y-10-hgt)}ctx.lineTo(x+seg,y+10-hgt);x+=seg}
 ctx.lineTo(w,y+120);ctx.closePath();ctx.fill();ctx.restore()}
function mountains(y,w,color,amp){ctx.save();ctx.fillStyle=color;ctx.beginPath();ctx.moveTo(0,y+300);ctx.lineTo(0,y);for(let x=0;x<=w;x+=20){ctx.lineTo(x,y-Math.abs(Math.sin(x/140))*amp-Math.sin(x/37)*amp*.2)}ctx.lineTo(w,y+300);ctx.closePath();ctx.fill();ctx.restore()}
function bhagwaFlag(x,y,s){ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.strokeStyle='#5d3a1a';ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(0,-110);ctx.stroke();ctx.fillStyle='#ff6f00';ctx.beginPath();ctx.moveTo(0,-110);ctx.quadraticCurveTo(40,-96,70,-104);ctx.lineTo(40,-72);ctx.quadraticCurveTo(50,-60,0,-54);ctx.closePath();ctx.fill();ctx.restore()}

/* ---- Theme backgrounds ---- */
const THEME={
 paithani:{text:'#fff3d6',accent:'#e8b44a',panel:'rgba(60,8,40,.55)',ring:'#e8b44a',bg(w,h){
   const g=ctx.createLinearGradient(0,0,w,h);g.addColorStop(0,'#5a0a37');g.addColorStop(.5,'#8c1259');g.addColorStop(1,'#0f5a42');ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
   ctx.save();ctx.globalAlpha=.08;ctx.strokeStyle='#fff';ctx.lineWidth=1;for(let i=-h;i<w;i+=14){ctx.beginPath();ctx.moveTo(i,0);ctx.lineTo(i+h,h);ctx.stroke()}for(let i=0;i<w+h;i+=14){ctx.beginPath();ctx.moveTo(i,0);ctx.lineTo(i-h,h);ctx.stroke()}ctx.restore();
   ctx.save();ctx.globalAlpha=.12;for(let i=0;i<10;i++){paisley(90+i*105,h-90,2.2,'#e8b44a');paisley(90+i*105,90,-2.2,'#e8b44a')}ctx.restore();
   zariBorder(0,0,w,h,46);
   const r=Math.min(w,h);[[110,110,-Math.PI/4],[w-110,110,Math.PI/4],[110,h-110,-3*Math.PI/4],[w-110,h-110,3*Math.PI/4]].forEach(p=>peacockFeather(p[0],p[1],.9,p[2]));
   if(S.size==='story'){peacockFeather(110,h/2,.8,-Math.PI/2);peacockFeather(w-110,h/2,.8,Math.PI/2)}
 }},
 peshwai:{text:'#3a1f0b',accent:'#c9962d',panel:'rgba(255,250,236,.72)',ring:'#c9962d',bg(w,h){
   const g=ctx.createRadialGradient(w/2,h/2,80,w/2,h/2,Math.max(w,h)*.75);g.addColorStop(0,'#fffaf0');g.addColorStop(1,'#f2dfb1');ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
   ctx.save();ctx.globalAlpha=.06;ctx.fillStyle='#8a5a00';for(let y=0;y<h;y+=60)for(let x=(y/60%2)*30;x<w;x+=60){ctx.beginPath();ctx.moveTo(x,y-12);ctx.lineTo(x+12,y);ctx.lineTo(x,y+12);ctx.lineTo(x-12,y);ctx.closePath();ctx.fill()}ctx.restore();
   ctx.save();ctx.strokeStyle='#c9962d';ctx.lineWidth=12;ctx.strokeRect(34,34,w-68,h-68);ctx.lineWidth=3;ctx.strokeStyle='#8a5a00';ctx.strokeRect(54,54,w-108,h-108);ctx.lineWidth=2;ctx.strokeStyle='#c9962d';ctx.strokeRect(62,62,w-124,h-124);ctx.restore();
   archMehraab(w/2,70,w-200,h*.26);
   [[70,70],[w-70,70],[70,h-70],[w-70,h-70]].forEach(p=>{ctx.save();ctx.translate(p[0],p[1]);for(let i=0;i<4;i++){ctx.rotate(Math.PI/2);paisley(22,22,1.1,'#c9962d')}ctx.restore()});
   divider(w/2,h-110,w*.6);
 }},
 warli:{text:'#fff6e8',accent:'#ffd9a0',panel:'rgba(60,20,10,.5)',ring:'#ffd9a0',bg(w,h){
   const g=ctx.createLinearGradient(0,0,0,h);g.addColorStop(0,'#8c3a1f');g.addColorStop(1,'#5e1f12');ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
   ctx.save();ctx.globalAlpha=.14;for(let i=0;i<900;i++){ctx.fillStyle=i%2?'#000':'#fff';ctx.fillRect((i*97)%w,(i*53)%h,2,2)}ctx.restore();
   ctx.strokeStyle='rgba(255,255,255,.9)';ctx.lineWidth=4;ctx.strokeRect(40,40,w-80,h-80);ctx.lineWidth=2;ctx.strokeRect(56,56,w-112,h-112);
   warliBand(130,w,'rgba(255,255,255,.95)');warliBand(h-120,w,'rgba(255,255,255,.95)');
   warliSun(w-150,h-250,26,'rgba(255,255,255,.8)');warliTree(140,h-240,1.4,'rgba(255,255,255,.85)');warliTree(w-120,230,1.2,'rgba(255,255,255,.7)');
   ctx.save();ctx.globalAlpha=.15;ctx.strokeStyle='#fff';ctx.lineWidth=3;ctx.beginPath();ctx.arc(w/2,h/2,Math.min(w,h)*.36,0,Math.PI*2);ctx.stroke();for(let i=0;i<12;i++){const a=i/12*Math.PI*2;warliMan(w/2+Math.cos(a)*Math.min(w,h)*.36,h/2+Math.sin(a)*Math.min(w,h)*.36,.8,'#fff')}ctx.restore();
 }},
 bhakti:{text:'#4a1a00',accent:'#b23a00',panel:'rgba(255,248,230,.72)',ring:'#ff9f1a',bg(w,h){
   const g=ctx.createLinearGradient(0,0,0,h);g.addColorStop(0,'#ff8c1a');g.addColorStop(.55,'#ffb347');g.addColorStop(1,'#ffd98a');ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
   rays(w/2,h*.42,Math.max(w,h),'#fff2c2',.35);mandala(w/2,h*.5,Math.min(w,h)*.42,'#7a2e00',.14);
   toran(40,w);
   ctx.save();ctx.strokeStyle='#b23a00';ctx.lineWidth=6;ctx.strokeRect(30,30,w-60,h-60);ctx.restore();
   diya(90,h-90,1.1);diya(w-90,h-90,1.1);lotus(90,h-200,34);lotus(w-90,h-200,34);
   if(S.size==='story'){diya(w/2,h-90,1.1);lotus(90,h/2,28);lotus(w-90,h/2,28)}
 }},
 sahyadri:{text:'#fff6e8',accent:'#ffb74d',panel:'rgba(10,30,20,.55)',ring:'#ffb74d',bg(w,h){
   const g=ctx.createLinearGradient(0,0,0,h);g.addColorStop(0,'#1b2a4a');g.addColorStop(.45,'#ff8f50');g.addColorStop(.6,'#ffd27a');g.addColorStop(1,'#1a3a2a');ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
   ctx.save();ctx.fillStyle='#fff4c2';ctx.globalAlpha=.9;ctx.beginPath();ctx.arc(w/2,h*.5,90,0,Math.PI*2);ctx.fill();ctx.restore();
   mountains(h*.62,w,'#2f5d44',120);mountains(h*.7,w,'#1f4a34',90);fortSilhouette(h*.74,w,'#0f2a1c');mountains(h*.86,w,'#0b1f14',60);
   bhagwaFlag(w*.5,h*.72,1.1);bhagwaFlag(w*.2,h*.76,.8);bhagwaFlag(w*.8,h*.76,.8);
   ctx.save();ctx.strokeStyle='#ffb74d';ctx.lineWidth=8;ctx.strokeRect(30,30,w-60,h-60);ctx.restore();
   ctx.save();ctx.globalAlpha=.7;ctx.fillStyle='#fff';for(let i=0;i<60;i++){ctx.fillRect((i*131)%w,(i*71)%(h*.35),2,2)}ctx.restore();
 }},
 photo:{text:'#ffffff',accent:'#e8b44a',panel:'rgba(0,0,0,.35)',ring:'#e8b44a',bg(w,h){
   if(IMG.bg){drawImageCover(IMG.bg,0,0,w,h,1,0,0)}else{const g=ctx.createLinearGradient(0,0,w,h);g.addColorStop(0,'#3d2c8f');g.addColorStop(1,'#2b1e6b');ctx.fillStyle=g;ctx.fillRect(0,0,w,h)}
   ctx.fillStyle=S.bgDark?`rgba(0,0,0,${S.bgOverlay})`:`rgba(255,255,255,${S.bgOverlay})`;ctx.fillRect(0,0,w,h);
   ctx.save();ctx.strokeStyle='#e8b44a';ctx.lineWidth=6;ctx.strokeRect(28,28,w-56,h-56);ctx.restore();
 }}
};

  THEME.mumbai = { text: "#f8fafc", accent: "#ffd166", panel: "rgba(10,25,55,.58)", ring: "#ffd166", bg(width,height) {
    const g=ctx.createLinearGradient(0,0,0,height); g.addColorStop(0,"#14213d"); g.addColorStop(.45,"#245b78"); g.addColorStop(1,"#f4a261"); ctx.fillStyle=g; ctx.fillRect(0,0,width,height);
    ctx.save(); ctx.globalAlpha=.8; ctx.fillStyle="#fff1c7"; ctx.beginPath(); ctx.arc(width*.77,height*.22,Math.min(width,height)*.07,0,Math.PI*2); ctx.fill(); ctx.restore();
    const base=height*.78; ctx.save(); ctx.fillStyle="#14213d";
    for(let x=0;x<width;x+=38){const bh=80+((x*17)%170);ctx.fillRect(x,base-bh,26,bh);ctx.fillRect(x+5,base-bh-18,16,18);}
    ctx.fillStyle="#0b1831"; ctx.fillRect(0,base,width,height-base);
    ctx.strokeStyle="#ffd166";ctx.lineWidth=5;ctx.beginPath();ctx.moveTo(0,base+28);ctx.lineTo(width,base+28);ctx.stroke();
    ctx.fillStyle="rgba(255,255,255,.18)";for(let i=0;i<14;i++){ctx.fillRect((i*113)%width,base+48+(i%3)*22,72,4)}
    ctx.strokeStyle="#fff4d0";ctx.lineWidth=7;ctx.strokeRect(30,30,width-60,height-60);ctx.restore();
  }};
  const theme = THEME[S.theme] || THEME.paithani;
  theme.bg(w,h);
  return theme;
}
