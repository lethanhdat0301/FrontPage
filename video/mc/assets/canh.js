// Trường quay, diễn xuất của phóng viên và máy quay. ve(t) vẽ một khung hình.
const V=document.getElementById("v"), vx=V.getContext("2d",{alpha:false});
const BX=48,BY=128,BW=1168,BH=657, MX=1560,MY=505,MK=1.12;           // màn hình; hõm cổ và cỡ phóng viên
const mk=()=>{const q=document.createElement("canvas");q.width=1920;q.height=1080;return q};
let nen, ban;
function dungNen(){
  nen=mk(); h=nen.getContext("2d"); h.fillStyle=lg(0,0,0,1080,"#071233","#0c1f58","#081539","#050c24"); h.fillRect(0,0,1920,1080);
  soft(1500,430,760,560,"#2a62e0",.55); soft(300,900,900,300,"#1a4fd0",.35);
  // vách đèn đứng
  [1290,1412,1750,1868].forEach((x,i)=>{h.save();h.filter="blur(16px)";h.fillStyle="#3f8cff";h.globalAlpha=.75;h.fillRect(x-9,170,18,560);h.filter="blur(2px)";h.globalAlpha=1;h.fillStyle="#b9dcff";h.fillRect(x-3,175,6,550);h.restore()});
  // vòm trần
  [[-250,40,"#59b1ff",9],[-205,22,"#2a6cf0",6],[-330,60,"#9fd4ff",5]].forEach(([y,b,c,w])=>{[[b,.55,w*2.6],[1.2,1,w]].forEach(([bl,a,lw])=>{h.save();h.filter=`blur(${bl}px)`;h.globalAlpha=a;h.strokeStyle=c;h.lineWidth=lw;h.beginPath();h.ellipse(960,y,1500,330,0,0,Math.PI);h.stroke();h.restore()})});
  // sàn
  h.fillStyle=lg(0,800,0,1080,"#0a1a4c","#040a20"); h.beginPath();h.moveTo(0,842);h.quadraticCurveTo(960,792,1920,842);h.lineTo(1920,1080);h.lineTo(0,1080);h.fill();
  h.save();h.filter="blur(3px)";h.strokeStyle="#3f8cff";h.lineWidth=6;h.beginPath();h.moveTo(0,842);h.quadraticCurveTo(960,792,1920,842);h.stroke();h.restore(); soft(630,900,620,70,"#2f6bff",.4);
  // bàn
  ban=mk(); h=ban.getContext("2d"); const top="M0,964 C500,918 1420,918 1920,950 L1920,1080 L0,1080 Z"; P(top,lg(0,930,0,1080,"#22409a","#0f2262","#081440"));
  h.save();h.clip(new Path2D(top)); soft(MX,985,330,60,"#3f78ff",.55); soft(630,985,560,46,"#4a86ff",.35); h.restore();
  h.save();h.filter="blur(5px)";h.strokeStyle="#4b9bff";h.lineWidth=8;h.stroke(new Path2D("M0,964 C500,918 1420,918 1920,950"));h.restore(); P("M0,964 C500,918 1420,918 1920,950",null,"#cfe6ff",2.5); P("M0,1052 C500,1022 1420,1022 1920,1040",null,"#ff9d2e",4);
}
function quaCau(t){ // quả cầu số quay chậm phía sau
  const cx=1560,cy=470,R=330; h.save(); h.globalAlpha=.5; soft(cx,cy,R*1.15,R*1.15,"#2f7bff",.5); h.strokeStyle="#6fb4ff"; h.lineWidth=1.4; h.beginPath();h.arc(cx,cy,R,0,TAU);h.stroke();
  h.fillStyle="#9fd0ff"; for(let a=-80;a<=80;a+=8){ const la=rad(a),n=Math.round(46*Math.cos(la)); for(let j=0;j<n;j++){ const lo=j/n*TAU+t*.1, z=Math.cos(la)*Math.cos(lo); if(z<.02)continue; const land=Math.sin(lo*2-t*.2+la*3)+Math.sin(lo*3-t*.3-la*4+1)*.8+Math.cos(la*5+(lo-t*.1)*1)*.6; const r=land>.35?3.1:1.1; h.globalAlpha=(land>.35?.75:.35)*z; h.beginPath();h.arc(cx+R*Math.cos(la)*Math.sin(lo),cy-R*Math.sin(la),r,0,TAU);h.fill(); } } h.restore(); }
function vet(t){ h.save(); for(let i=0;i<9;i++){ const sp=70+i*23%80,L=300+i*61%260,x=((i*521+t*sp)%(1920+2*L))-L,y=80+(i*157)%720,c=i%3?"90,170,255":"255,150,50",q=h.createLinearGradient(x-L,0,x,0); q.addColorStop(0,`rgba(${c},0)`);q.addColorStop(1,`rgba(${c},.8)`); h.strokeStyle=q;h.globalAlpha=.5;h.lineWidth=i%3?2:3.5;h.beginPath();h.moveTo(x-L,y+L*.06);h.lineTo(x,y);h.stroke(); } h.restore(); }

// ---- diễn xuất ----
const NGUYEN={a:[1,.5,0],"ă":[.9,.5,0],"â":[.62,.2,0],e:[.68,.9,0],"ê":[.45,.9,0],i:[.26,1,0],y:[.26,1,0],o:[.72,0,.7],"ô":[.5,0,1],"ơ":[.5,.2,.2],u:[.28,0,1],"ư":[.28,.6,0]};
const goc=c=>{const n=c.normalize("NFD").replace(/[\u0300\u0301\u0303\u0309\u0323]/g,"").normalize("NFC");return n};
const CHU_SO=["ô","ô","a","a","ô","ă","a","a","a","i"];   // nguyên âm khi đọc 0..9, để số viết bằng chữ số ("10/7", "3.000%") vẫn có khẩu hình
const HINH=D.tu.map(([w,a,b],i)=>{ const chuSo=!/\p{L}/u.test(w), s=chuSo?(w.match(/\d/g)||["0"]).map(x=>CHU_SO[x]).join(""):goc(w.toLowerCase()).replace(/[^\p{L}]/gu,""), m=s.match(/^([^aăâeêioôơuưy]*)([aăâeêioôơuưy]+)(.*)$/u)||[,"",s,""]; const next=D.tu[i+1]?.[1]??b, end=Math.min(b,next,chuSo?b:a+.55);
  let v=[...m[2]]; if(m[1]==="q"&&v[0]==="u")v=v.slice(1); return {a,b:end,mo:/^(b|m|p)/.test(m[1])?0:/^(v|ph)/.test(m[1])?.08:.22, v:v.map(c=>NGUYEN[c]||[.4,.3,0]), dong:/^(m|p)/.test(m[3])?0:m[3]?.2:.3}; });
function mieng1(t){ const q=HINH.find(q=>t>=q.a-.05&&t<q.b+.03); if(!q)return [0,0,0]; const L=q.b-q.a,k=(t-q.a)/L; if(k<.12)return [q.mo,q.v[0][1]*.5,q.v[0][2]*.7]; if(k>.82)return [q.dong,q.v.at(-1)[1]*.5,q.v.at(-1)[2]*.5];
  const u=(k-.12)/.7*q.v.length, i=Math.min(q.v.length-1,Math.floor(u)); return q.v[i]; }
function mieng(t){ let o=[0,0,0],W=0; for(let d=-3;d<=3;d++){const w=1-Math.abs(d)/4,m=mieng1(t+d*.018);m.forEach((x,i)=>o[i]+=x*w);W+=w} o=o.map(x=>x/W); const e=D.env[Math.max(0,Math.floor(t*50))]||0; return {open:o[0]*Math.min(1,.35+e*.95)*(e<.04?.25:1),wide:o[1],round:o[2]}; }
const noi=t=>D.cau.some(c=>t>=c.start-.1&&t<=c.end+.1);
// chỉ vào đâu (tọa độ trên bảng 1920x1080), từ lúc nào đến lúc nào
const CHI=CHI_TAY;   // do bang.js tính từ các mục có "chi"
const U=212,F=208, SH=[-146,78];
function ik(tx,ty,k){ // hai khúc tay, khuỷu ở dưới
  let dx=tx-SH[0],dy=ty-SH[1],d=Math.hypot(dx,dy),m=Math.min(d,(U+F)*.985); const an=Math.atan2(dy,dx),c=Math.acos((U*U+m*m-F*F)/(2*U*m)); const a1=an-c, ex=SH[0]+U*Math.cos(a1),ey=SH[1]+U*Math.sin(a1); return [a1,Math.atan2(SH[1]+m*Math.sin(an)-ey,SH[0]+m*Math.cos(an)-ex)]; }
const up2=a=>a<0?a+TAU:a;
const NGHI=[Math.atan2(202,-40),Math.atan2(86,102)];
function tayPhai(t){ // góc hai khúc tay + ngón trỏ
  let g1=NGHI[0],g2=NGHI[1],pt=0; 
  CHI.forEach(c=>{ const k=Math.min(io((t-c.a)/.7),1-io((t-c.b)/.7)); if(k<=0)return; const [px,py]=c.p(t), wx=BX+px*BW/1920, wy=BY+py*BH/1080; let tx=(wx-MX)/MK,ty=(wy-MY)/MK; let vx0=-105,vy0=0; for(let i=0;i<14;i++){ const q=ik(tx-vx0,ty-vy0)[1]; vx0=lerp(vx0,105*Math.cos(q),.5); vy0=lerp(vy0,105*Math.sin(q),.5) } tx-=vx0; ty-=vy0;   // cổ tay lùi lại một bàn tay để ĐẦU NGÓN chạm đích
    let [a,b]=ik(tx,ty).map(up2); b-=TAU;   // cẳng tay nâng lên trước ngực rồi mới duỗi ra
     const kk=Math.max(pt,k), f=pt?k/(pt+k):k; g1=lerp(g1,a,pt?f:k); g2=lerp(g2,b,pt?f:k); pt=kk; });
  return {g1,g2,pt}; }
const CHOP=[.4]; for(let i=0;CHOP.at(-1)<D.dai;i++)CHOP.push(CHOP.at(-1)+2.3+(i*7919%17)/10);
let NGUOI;                                            // khung hình người dẫn như thật (ImageBitmap), dung.mjs đặt trước mỗi lần gọi ve(t)
function nguoiThat(){                                 // chân dung đứng sau bàn, phần dưới ảnh khuất sau mặt bàn
  const H=905, W=NGUOI.width*H/NGUOI.height, x=1560-W/2, y=1012-H;
  h.save(); h.shadowColor="#5fa8ff"; h.shadowBlur=26; h.imageSmoothingQuality="high"; h.drawImage(NGUOI,x,y,W,H); h.restore(); h.drawImage(ban,0,0); }
function phongVien(t){
  if(D.that)return nguoiThat();
  const {g1,g2,pt}=tayPhai(t), sp=noi(t), e=(()=>{let s=0;for(let i=-6;i<=6;i++)s+=D.env[Math.max(0,Math.floor(t*50)+i)]||0;return s/13})();
  // quay sang bảng lúc bắt đầu chỉ, rồi nhìn lại khán giả
  let T=0; CHI.forEach(c=>{T=Math.max(T,Math.min(io((t-c.a+.1)/.45),1-io((t-c.a-(c.b-c.a>3?2.2:.95))/.5)))}); 
  let bl=0; CHOP.forEach(b=>{const d=Math.abs(t-b);if(d<.11)bl=Math.max(bl,1-d/.11)}); const br=Math.sin(t*1.5)*1.6, nod=Math.sin(t*2.3)*1.2+e*3.2, tilt=-.045*T+Math.sin(t*.9)*.012+(sp?Math.sin(t*2.9)*.01:0), sw=Math.sin(t*1.1-.6)*2-T*5, m=mieng(t);
  const o={turn:-T*.92,blink:bl,gx:-T*.95,gy:-T*.1,brow:.15+e*.5,open:m.open,wide:m.wide*(sp?1:0),round:m.round,smile:sp?.4:lerp(.75,1.35,cl((t-D.cau.at(-1).end)/.6))};
  const dau=f=>{h.save();h.translate(-T*9,-142+nod-br*.6);h.rotate(tilt);h.scale(1.1,1.1);f();h.restore()};
  const khung=f=>{h.save();h.translate(MX,MY);h.scale(MK,MK);h.rotate(-T*.012);f();h.restore()};
  khung(()=>{ h.save();h.shadowColor="#5fa8ff";h.shadowBlur=26; dau(()=>hairBack(o.turn,sw)); h.restore(); body(br); }); 
  h.drawImage(ban,0,0);
  khung(()=>{ h.save();h.globalAlpha=.35;h.filter="blur(7px)";h.fillStyle="#020718";h.beginPath();h.ellipse(0,404,150,14,0,0,TAU);h.fill();h.restore();
    const gb=sp?Math.sin(t*3.1)*4*e:0; sleeve([146,78-br],[186,280],[84,366-gb]); hand(80,370-gb,Math.PI-.1,1.05,[.8,.8,.8,.8],{flip:-1,thumb:.4});
    dau(()=>{lock(o.turn,sw,1);face(o);hairFront(o.turn,sw);lock(o.turn,sw,-1)});
    const E=[SH[0]+U*Math.cos(g1),SH[1]-br+U*Math.sin(g1)], W=[E[0]+F*Math.cos(g2),E[1]+F*Math.sin(g2)]; sleeve([SH[0],SH[1]-br],E,W);
    const c=lerp(.8,.2,cl(pt*1.6-.3)); hand(W[0]+8*Math.cos(g2),W[1]+8*Math.sin(g2),lerp(.1,g2,cl(pt*2)),lerp(1.05,1.15,pt),[lerp(.8,1,pt),c,c,c],{thumb:lerp(.4,.8,pt),flip:(q=>Math.sign(q||1)*Math.max(.3,Math.min(1,Math.abs(q)*3)))(Math.cos(g2))}); });
}
// ---- máy quay: [giây, tâm x, tâm y, phóng] ----
const MAY=[[0,960,540,1],...D.canh.slice(1).map((q,i)=>[q.a,960,i%2?510:480,i%2?1.01:1.04]),[D.dai,960,540,1]];
function may(t){ let i=0; while(i<MAY.length-2&&t>=MAY[i+1][0])i++; const a=MAY[i],b=MAY[i+1],k=(1-Math.cos(Math.PI*cl((t-a[0])/(b[0]-a[0]))))/2; return [1,2,3].map(j=>lerp(a[j],b[j],k)); }
function nhan(x,y,s,dot,right){ vx.font='600 28px "Segoe UI",sans-serif'; const w=vx.measureText(s).width+(dot?28:0)+40; if(right)x-=w; vx.fillStyle="rgba(5,14,44,.82)";vx.beginPath();vx.roundRect(x,y,w,56,14);vx.fill(); if(dot){vx.fillStyle="#4adc78";vx.beginPath();vx.arc(x+27,y+28,7,0,TAU);vx.fill()} vx.fillStyle="#fff";vx.textAlign="left";vx.textBaseline="middle";vx.fillText(s,x+20+(dot?28:0),y+28); }
const LOP=mk(), LX=LOP.getContext("2d",{alpha:false});
function ve(t){
  if(!nen)dungNen(); draw(t); h=LX; h.setTransform(1,0,0,1,0,0); h.globalAlpha=1; h.filter="none"; const [cx,cy,z]=may(t), ox=Math.min(0,Math.max(1920-1920*z,960-cx*z)), oy=Math.min(0,Math.max(1080-1080*z,540-cy*z)); h.setTransform(z,0,0,z,ox,oy);
  h.drawImage(nen,0,0); quaCau(t); vet(t);
  h.save();h.shadowColor="#3f8cff";h.shadowBlur=46*z;h.fillStyle="#0b1430";h.beginPath();h.roundRect(BX-12,BY-12,BW+24,BH+24,14);h.fill();h.restore(); h.strokeStyle="#6fb0ff";h.lineWidth=2;h.beginPath();h.roundRect(BX-12,BY-12,BW+24,BH+24,14);h.stroke();
  h.imageSmoothingQuality="high"; h.drawImage(c,BX,BY,BW,BH);
  h.save();h.globalAlpha=.06;h.fillStyle="#fff";h.beginPath();h.moveTo(BX,BY);h.lineTo(BX+BW*.42,BY);h.lineTo(BX+BW*.2,BY+BH);h.lineTo(BX,BY+BH);h.fill();h.restore();
  phongVien(t); vx.setTransform(1,0,0,1,0,0); vx.globalAlpha=1; vx.drawImage(LOP,0,0);
  nhan(56,34,D.nhan,true); nhan(1864,34,"Nội dung tạo bởi AI",false,true);
  const k=D.tieu_de?out((t-.5)/.6)*(1-cl((t-4.5)/.35)):0; if(k>0){ let z=44; const W2=()=>{vx.font=`700 ${z}px "Segoe UI",sans-serif`;const a=vx.measureText(D.tieu_de).width;vx.font='600 30px "Segoe UI",sans-serif';return Math.max(a,vx.measureText(D.phu_de).width)+80}; while(W2()>1100&&z>26)z--; const w=Math.max(560,W2()), H=D.phu_de?124:84;
    vx.save();vx.beginPath();vx.rect(56,812,w*k,H);vx.clip();vx.fillStyle="rgba(8,24,82,.94)";vx.fillRect(56,812,w,H);vx.fillStyle="#ffa62b";vx.fillRect(56,812,10,H);vx.fillStyle="#fff";vx.textAlign="left";vx.textBaseline="middle";vx.font=`700 ${z}px "Segoe UI",sans-serif`;vx.fillText(D.tieu_de,96,855);vx.font='600 30px "Segoe UI",sans-serif';vx.fillStyle="#b4c8f0";vx.fillText(D.phu_de,96,906);vx.restore(); }
  const q=D.caps.find(q=>t>=q.a&&t<q.b); if(q){ vx.font='600 44px "Segoe UI",sans-serif'; const s=vx.measureText(" ").width,ws=q.w.map(w=>vx.measureText(w[0]).width),tot=ws.reduce((a,b)=>a+b)+s*(ws.length-1); let x=960-tot/2,cur=-1; q.w.forEach((w,i)=>{if(w[1]<=t+.04)cur=i}); vx.fillStyle="rgba(5,13,42,.88)";vx.beginPath();vx.roundRect(x-30,978,tot+60,76,18);vx.fill(); vx.textAlign="left";vx.textBaseline="middle"; q.w.forEach((w,i)=>{vx.fillStyle=i===cur?"#ffb84d":"#fff";vx.fillText(w[0],x,1015);x+=ws[i]+s}); }
}
