// Phóng viên vẽ hoàn toàn bằng code. Gốc tọa độ: hõm cổ. Mọi chuyển động là hàm của thời gian t.
const SK={a:"#ffe1cf",b:"#f6c4a8",c:"#e39f82",line:"#a8604a"};
// a sáng, b chính, c tối, d nét viền, e ve áo, f ánh sáng trên vai
const AO={xanh:{a:"#2f6bf0",b:"#1546c4",c:"#0b2a86",d:"#071c5e",e:"#3f7bff",f:"#6d9bff"},do:{a:"#d8394a",b:"#ab1f33",c:"#6d0f20",d:"#430813",e:"#e6505f",f:"#ff8d95"},"xanh-la":{a:"#1f9d7a",b:"#0f7358",c:"#074637",d:"#042b22",e:"#2fb48e",f:"#7fe0c4"},tim:{a:"#7d55e0",b:"#5a35b5",c:"#361d78",d:"#20104d",e:"#9169f0",f:"#bfa3ff"},trang:{a:"#ffffff",b:"#dfe6f5",c:"#a9b6d3",d:"#5f6d90",e:"#ffffff",f:"#ffffff"},den:{a:"#3d4763",b:"#262d44",c:"#141929",d:"#070a14",e:"#4a5574",f:"#8492b8"}};
const TOC={nau:{a:"#5a382c",b:"#2c1a17",c:"#150c0d",s:"#7d4f3c"},den:{a:"#34343f",b:"#17171f",c:"#0a0a0f",s:"#555566"},"hat-de":{a:"#8a5434",b:"#57301d",c:"#331a10",s:"#b57850"}};
const BL=AO[D.nguoi?.ao]||AO.xanh, HA=TOC[D.nguoi?.toc]||TOC.nau;
const TAU=Math.PI*2, rad=d=>d*Math.PI/180;
let h;                                                // ngữ cảnh vẽ hiện tại
const P=(d,fill,stroke,lw=2)=>{const p=new Path2D(d); if(fill){h.fillStyle=fill;h.fill(p)} if(stroke){h.strokeStyle=stroke;h.lineWidth=lw;h.lineCap="round";h.lineJoin="round";h.stroke(p)} return p};
const lg=(x0,y0,x1,y1,...s)=>{const q=h.createLinearGradient(x0,y0,x1,y1);s.forEach((c,i)=>q.addColorStop(i/(s.length-1),c));return q};
const rg=(x,y,r,...s)=>{const q=h.createRadialGradient(x,y,0,x,y,r);s.forEach((c,i)=>q.addColorStop(i/(s.length-1),c));return q};
const soft=(x,y,rx,ry,col,a=1)=>{h.save();h.translate(x,y);h.scale(1,ry/rx);h.globalAlpha*=a;h.fillStyle=rg(0,0,rx,col,col.slice(0,7)+"00");h.beginPath();h.arc(0,0,rx,0,TAU);h.fill();h.restore()};

function hand(x,y,ang,k,ext,{flip=1,thumb=.8,spread=1}={}){ // +x theo hướng ngón; ext: độ duỗi ngón trỏ..út
  h.save();h.translate(x,y);h.rotate(ang);h.scale(k,k*flip);
  const cap=(x,y,a,l,w,f)=>{h.save();h.translate(x,y);h.rotate(a);h.beginPath();h.moveTo(0,-w/2);h.lineTo(l-w*.45,-w*.42);h.quadraticCurveTo(l,-w*.4,l,0);h.quadraticCurveTo(l,w*.4,l-w*.45,w*.42);h.lineTo(0,w/2);h.closePath();h.fillStyle=f;h.fill();h.strokeStyle=SK.line+"88";h.lineWidth=1.3;h.stroke();h.restore()};
  const F=[[40,-15,-.10,52,14],[43,-4,-.02,57,14.5],[41,8,.06,52,13.5],[36,18.5,.16,41,12]];
  P("M-14,-17 C4,-22 26,-25 42,-22 C50,-10 50,12 42,25 C24,27 4,22 -14,17 Z",lg(0,-24,0,26,SK.a,SK.b),SK.line+"77",1.3);
  [3,2,1,0].forEach(i=>{const [fx,fy,a,l,w]=F[i],e=ext[i]; if(e>.5) cap(fx-6,fy,a*spread,l*e+6,w,lg(0,-w/2,0,w/2,SK.a,SK.b));
    else {cap(fx-8,fy,a,24,w+1.5,lg(0,-w/2,0,w/2,SK.a,SK.b)); cap(fx+13,fy+1.5,Math.PI-.04,22,w-1,lg(0,-w/2,0,w/2,SK.b,SK.a));}
    if(e>.5){h.save();h.translate(fx-6,fy);h.rotate(a*spread);h.fillStyle="#f7a9a4";h.beginPath();h.ellipse(l*e-1,-1.5,6,w*.26,0,0,TAU);h.fill();h.restore()}});
  cap(4,-14,-.95*thumb-.05,38,15,lg(0,-8,0,8,SK.a,SK.b)); h.restore(); }

function sleeve(s,e,w,side){                         // tay áo hai khúc, có khối sáng tối
  const seg=(a,b,wa,wb)=>{const an=Math.atan2(b[1]-a[1],b[0]-a[0]),nx=-Math.sin(an),ny=Math.cos(an),p=new Path2D();p.moveTo(a[0]+nx*wa,a[1]+ny*wa);p.lineTo(b[0]+nx*wb,b[1]+ny*wb);p.arc(b[0],b[1],wb,an+Math.PI/2,an-Math.PI/2,true);p.lineTo(a[0]-nx*wa,a[1]-ny*wa);p.arc(a[0],a[1],wa,an-Math.PI/2,an+Math.PI/2,true);
    const up=ny<0?1:-1,q=h.createLinearGradient(a[0]+nx*wa*up,a[1]+ny*wa*up,a[0]-nx*wa*up,a[1]-ny*wa*up);q.addColorStop(0,BL.a);q.addColorStop(.45,BL.b);q.addColorStop(1,BL.c);return [p,q]};
  const [p1,q1]=seg(s,e,38,31),[p2,q2]=seg(e,w,31,22);
  h.lineJoin="round";h.strokeStyle=BL.d;h.lineWidth=3;{const an=Math.atan2(e[1]-s[1],e[0]-s[0]),nx=-Math.sin(an),ny=Math.cos(an);h.lineCap='butt';h.beginPath();[1,-1].forEach(k=>{h.moveTo(s[0]+nx*38*k+(e[0]-s[0])*.12,s[1]+ny*38*k+(e[1]-s[1])*.12);h.lineTo(e[0]+nx*31*k,e[1]+ny*31*k)});h.stroke()} h.stroke(p2);h.fillStyle=q1;h.fill(p1);h.fillStyle=q2;h.fill(p2);
  h.strokeStyle=BL.d+"aa";h.lineWidth=2.5;h.lineCap="round";const m=(a,b,k)=>[a[0]+(b[0]-a[0])*k,a[1]+(b[1]-a[1])*k],a=m(e,s,.16),b=m(e,w,.2);
  h.beginPath();h.moveTo(a[0],a[1]);h.quadraticCurveTo(e[0],e[1],b[0],b[1]);h.stroke(); }

function face(o){ // o: turn, blink, gx,gy (mắt), brow, open, wide, round, smile
  const T=o.turn, fx=T*15, far=1-.2*Math.abs(T);
  // mặt
  const jx=T*7, sp=`M-83,-52 C-90,2 ${-84+jx},46 ${-54+jx},84 C${-36+jx},106 ${-15+jx},117 ${jx},117 C${15+jx},117 ${36+jx},106 ${54+jx},84 C${84+jx},46 90,2 83,-52 C74,-128 -74,-128 -83,-52 Z`;
  P(sp,lg(-60,-110,60,125,SK.a,"#fbd3bb",SK.b),"#c98a70",1.6);
  h.save();h.clip(new Path2D(sp)); soft(78+T*20,20,46,120,"#d98d70",.38); soft(-86+T*20,10,34,110,"#d98d70",.22); soft(fx-46,40,30,20,"#ff8f86",.42); soft(fx+46,40,30,20,"#ff8f86",.42); soft(0,-108,90,34,"#8a4a36",.35); soft(jx,118,46,16,"#d98d70",.35); h.restore();
  // mắt
  [-1,1].forEach(s=>{ const near=(s===-1)===(T<0)?far:1, x=fx+s*38*(1-.08*Math.abs(T)), y=-2; h.save();h.translate(x,y);h.scale(s*near*1.16,1.3);
    const L=o.blink, top=-15+L*19, bot=9-L*2; // trục x: âm = góc trong, dương = đuôi mắt
    const eye=`M-21,5 C-14,${top} 10,${top-3} 23,-3 C15,${bot+2} -8,${bot+3} -21,5 Z`;
    soft(2,-13,26,11,"#c9785e",.35);
    if(L<.85){ const pe=P(eye,"#fffdfb"); h.save();h.clip(pe); const ix=o.gx*7*s+1, iy=-3+o.gy*4;
      h.fillStyle=rg(ix,iy+3,12.5,"#8a5232","#4a2718","#241110");h.beginPath();h.arc(ix,iy,12.5,0,TAU);h.fill();h.fillStyle="#0c0607";h.beginPath();h.arc(ix,iy,5.8,0,TAU);h.fill();
      h.fillStyle="#fff";h.beginPath();h.arc(ix-4.2*s,iy-4.6,3.4,0,TAU);h.fill();h.globalAlpha=.6;h.beginPath();h.arc(ix+4*s,iy+4.5,1.7,0,TAU);h.fill();h.globalAlpha=1; soft(0,-14,26,9,"#5a3a3a",.4); h.restore();
      P(`M-19,6 C-8,${bot+3} 14,${bot+2} 22,-2`,null,"#8d5344",1.4); }
    P(`M-22,6 C-14,${top-1} 10,${top-4} 24,-4 L32,-10 C25,${L>.6?0:-1} 20,-1 18,${top*.42} C8,${top+1.5} -12,${top+3} -22,6 Z`,"#1d0f10");
    if(L<.7)P(`M-17,${-9+L*6} C-8,-22 12,-23 25,-13`,null,"#a9654f",1.7);
    const by=-34-o.brow*6; P(`M-21,${by+3} C-6,${by-4} 14,${by-6} 32,${by+6} C14,${by-.5} -4,${by+2} -20,${by+8.5} Z`,"#5b3a2e"); h.restore(); });
  // mũi
  const nx=T*21; soft(nx+7,30,13,24,"#cf8263",.28); P(`M${nx-10},42 C${nx-6},48 ${nx+6},48 ${nx+10},42`,null,"#b8694f",2.2); soft(nx-1,33,6,9,"#ffffff",.6);
  // miệng
  const mx=T*18, w=26+o.wide*6-o.round*11+o.smile*5, op=o.open*24, y=74, cr=2+o.smile*7, ul=6.5+o.round*2, ll=8+o.round*2;
  const inT=`${mx-w+4},${y-cr*.7} C${mx-w*.4},${y-1-op*.12} ${mx+w*.4},${y-1-op*.12} ${mx+w-4},${y-cr*.7}`;
  if(op>1.2){ const pm=P(`M${inT} C${mx+w*.55},${y+op*1.25+cr*.6} ${mx-w*.55},${y+op*1.25+cr*.6} ${mx-w+4},${y-cr*.7} Z`,"#5a1420"); h.save();h.clip(pm); h.fillStyle="#fff";h.beginPath();h.roundRect(mx-w,y-12,w*2,12+Math.min(7,op*.38),3);h.fill(); h.fillStyle="#e0697a";h.beginPath();h.ellipse(mx,y+op*1.15,w*.5,op*.45,0,0,TAU);h.fill();h.restore(); }
  P(`M${mx-w},${y-cr} C${mx-w*.5},${y-ul-2} ${mx-6},${y-ul-5} ${mx},${y-ul-1} C${mx+6},${y-ul-5} ${mx+w*.5},${y-ul-2} ${mx+w},${y-cr} C${mx+w*.4},${y-1-op*.12+cr*.35} ${mx-w*.4},${y-1-op*.12+cr*.35} ${mx-w},${y-cr} Z`,"#d6485a");
  P(`M${mx-w},${y-cr} C${mx-w*.5},${y+op*.98+cr*.7} ${mx+w*.5},${y+op*.98+cr*.7} ${mx+w},${y-cr} C${mx+w*.6},${y+op*1.1+ll+cr*.9+2} ${mx-w*.6},${y+op*1.1+ll+cr*.9+2} ${mx-w},${y-cr} Z`,lg(0,y,0,y+op+ll+4,"#e25a69","#ee7d86")); soft(mx,y+op*1.02+ll*.6+cr*.6,11,3.4,"#ffffff",.55);
  if(op<=1.2)P(`M${mx-w+1},${y-cr} C${mx-w*.4},${y+cr*.55} ${mx+w*.4},${y+cr*.55} ${mx+w-1},${y-cr}`,null,"#9a2c3e",2);
  soft(mx,y+op+ll+11,16,4,"#c97a60",.4);
}
const strands=(list,a=.5)=>{h.save();h.globalAlpha*=a;list.forEach(([d,w])=>P(d,null,HA.s,w));h.restore()};
function hairBack(T,sw){ h.save(); h.translate(-T*4,0);
  P(`M4,-166 C-104,-172 -124,-70 -116,20 C-112,90 ${-134+sw},140 ${-120+sw},196 L${116+sw},204 C${142+sw},150 106,96 114,20 C122,-76 100,-170 4,-166 Z`,lg(0,-160,0,200,HA.b,HA.c)); h.restore(); }
function hairFront(T,sw){ h.save(); h.translate(-T*2,0);
  // mái và đỉnh đầu, rẽ ngôi lệch
  P("M-86,6 C-122,-96 -78,-172 8,-172 C98,-172 122,-92 88,10 C92,-44 76,-94 28,-120 C2,-86 -66,-78 -86,6 Z",lg(-60,-170,60,0,HA.a,HA.b,HA.c));
  strands([["M22,-126 C-20,-108 -76,-90 -92,-20",2.5],["M16,-138 C-34,-126 -90,-96 -98,-24",3],["M10,-152 C-44,-142 -94,-112 -101,-40",2],["M38,-124 C70,-108 90,-70 92,-14",2.5],["M44,-140 C84,-120 102,-78 99,-20",2]],.75);
  soft(-46,-128,48,16,"#b98468",.45); soft(66,-122,26,14,"#b98468",.3); h.restore(); }
function lock(T,sw,side){ h.save(); h.translate(-T*2,0);
  if(side<0){ P(`M-84,-60 C-128,-6 -92,56 ${-124+sw*.6},112 C${-158+sw},166 ${-104+sw},206 ${-132+sw},262 C${-150+sw*1.3},300 ${-118+sw*1.3},338 ${-84+sw*1.3},330 C${-48+sw*1.3},318 ${-78+sw},282 ${-58+sw},238 C${-34+sw},190 ${-94+sw*.6},150 -76,98 C-66,62 -92,30 -80,-14 Z`,lg(-140,0,-50,0,HA.c,HA.b,HA.a,HA.b),"#120a0b",1.5);
    strands([[`M-94,-16 C-112,36 -78,74 ${-106+sw*.6},126 C${-134+sw},178 ${-84+sw},214 ${-110+sw},268 C${-122+sw*1.3},296 ${-106+sw*1.3},318 ${-94+sw*1.3},322`,3],[`M-88,14 C-98,56 -70,92 ${-92+sw*.6},138 C${-112+sw},186 ${-68+sw},218 ${-90+sw},272`,2.4]],.7); }
  else { P(`M80,-62 C126,-8 92,48 ${122+sw*.6},104 C${152+sw},152 ${112+sw},184 ${136+sw},236 C${108+sw},246 ${78+sw},204 ${92+sw*.6},150 C102,106 70,66 82,6 Z`,lg(70,0,140,0,HA.b,HA.a,HA.c),"#120a0b",1.5); strands([[`M92,-8 C110,44 86,72 ${110+sw*.6},122 C${128+sw},162 ${102+sw},190 ${116+sw},222`,2.4]],.6); }
  h.restore(); }

function body(br){ // thân áo vest, br: nhịp thở
  P("M-42,-70 L-46,4 C-20,40 20,40 46,4 L42,-70 Z",lg(0,-70,0,30,"#dd9a7c",SK.b,"#f9d2ba")); 
  P(`M-62,${-14-br} L-62,70 L0,240 L62,70 L62,${-14-br} C30,6 -30,6 -62,${-14-br} Z`,lg(0,0,0,110,"#f9d2ba",SK.a)); P("M-34,24 C-20,30 -10,32 -6,38 M34,24 C20,30 10,32 6,38",null,"#d9977a",2.4);
  P("M-60,82 C-30,104 30,104 60,82 L40,260 L-40,260 Z",lg(0,90,0,260,"#ffffff","#cfd9f2")); P("M-46,92 C-20,107 20,107 46,92",null,"#b9c6e6",2);
  const J=`M-50,${-18-br} C-80,${4-br} -128,${10-br} -160,${40-br} C-188,80 -136,250 -146,440 L146,440 C136,250 188,80 160,${40-br} C128,${10-br} 80,${4-br} 50,${-18-br} L52,60 L4,262 L-4,262 L-52,60 Z`;
  P(J,lg(-190,0,190,0,BL.c,BL.b,BL.a,BL.b,BL.c),BL.d,3); soft(-130,60-br,60,30,BL.f,.35); soft(130,60-br,60,30,BL.f,.35);
  P("M0,262 L4,440",null,BL.d,3); P("M-100,330 L-52,322 M100,330 L52,322",null,BL.d,3);
  [-1,1].forEach(s=>{h.save();h.scale(s,1); P(`M44,${-24-br} C62,${-12-br} 70,10 82,34 L122,92 L92,104 L110,126 C84,182 40,230 0,266 C22,190 46,110 48,40 Z`,lg(40,0,120,140,BL.e,BL.b),BL.d,2.6); P(`M82,34 L92,104`,null,BL.d+"aa",2); h.restore()});
  h.fillStyle="#d9b45a";h.beginPath();h.arc(3,286,7,0,TAU);h.fill();
  h.save();h.translate(66,150);h.rotate(-.35);h.fillStyle="#0c1020";h.beginPath();h.roundRect(-5,-13,10,26,5);h.fill();h.fillStyle="#59627c";h.fillRect(-9,3,18,4);h.restore(); }
