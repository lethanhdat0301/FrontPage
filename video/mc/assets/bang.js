// Nội dung bảng (1920x1080), dựng từ D.canh. Mỗi loại khối: xep() tính chỗ đặt một lần, ve() vẽ theo thời gian.
const c=document.getElementById("c"), g=c.getContext("2d",{alpha:false});
const BG="#050d2a",INK="#ffffff",MUTE="#b4c2e6",LINE="#3558a8",TILE="#0f2156",AMB="#ffa62b",TEAL="#7fe3ff",MAU={trang:INK,xam:MUTE,cam:AMB,xanh:TEAL};
const SANS='"Segoe UI Variable Display","Segoe UI","Noto Sans",sans-serif', MONO='"Cascadia Code",Consolas,monospace';
const cl=x=>Math.min(1,Math.max(0,x)), lerp=(a,b,k)=>a+(b-a)*k;
const out=x=>1-Math.pow(1-cl(x),4), io=x=>{x=cl(x);return x<.5?8*x**4:1-Math.pow(-2*x+2,4)/2}, inn=x=>cl(x)**3, back=x=>{x=cl(x);return 1+2.2*(x-1)**3+1.2*(x-1)**2};
let T=0; const s=(a,d,f=out)=>f((T-a)/d);
function txt(str,x,y,size,color,{a=1,w=700,al="center",f=SANS}={}){ if(a<=.003)return; g.save(); g.globalAlpha*=a; g.font=`${w} ${size}px ${f}`; g.textAlign=al; g.textBaseline="middle"; g.fillStyle=color;
  if(color===AMB&&size>54){g.shadowColor="#ff9a1f80";g.shadowBlur=size*.28} g.fillText(str,x,y-size*.03); g.restore(); }
function wid(str,size,w=700,f=SANS){ g.font=`${w} ${size}px ${f}`; return g.measureText(str).width; }
function box(x,y,w,h,r,fill,stroke,a=1,lw=3){ if(a<=.003||w<=0||h<=0)return; g.save(); g.globalAlpha*=a; g.beginPath(); g.roundRect(x,y,w,h,Math.min(r,w/2,h/2)); if(fill){g.fillStyle=fill;g.fill()} if(stroke){g.strokeStyle=stroke;g.lineWidth=lw;g.stroke()} g.restore(); }
function gap(str,size,max,w=700){ if(wid(str,size,w)<=max*1.25)return [String(str)]; const L=[]; let d=""; for(const u of String(str).split(/\s+/)){ const n=d?d+" "+u:u; if(d&&wid(n,size,w)>max){L.push(d);d=u}else d=n } L.push(d); return L; }   // ngắt dòng
const vua=(L,size,max,w=700)=>{const m=Math.max(...L.map(l=>wid(l,size,w)));return m>max?size*max/m:size};                                                                             // thu chữ cho vừa bề ngang
const so=(v,le=0)=>v.toLocaleString("vi-VN",{minimumFractionDigits:le,maximumFractionDigits:le}), leCua=v=>(String(v).split(".")[1]||"").length;
// Vùng nội dung: x 120..1600 (bên phải chừa cho bàn tay), y 180..940. Ở dưới y=740 chừa cho cánh tay khi phải chỉ mục nằm bên trái.
const X0=120,X1=1600,CX=860,RONG=X1-X0;
const dangNoi=(m,i,q)=>{ const n=q.muc.slice(i+1).find(u=>u.khi||u.chi); return s(m.t,.35)*(n?1-s(n.t,.35):1) };                                                                        // mục đang được nói tới

const KHOI={
  chu:{ xep(b){ const C={lon:190,vua:96,nho:62}; let k=1,H; for(;k>.4;k-=.05){ H=0; b.muc.forEach(m=>{ const z=(C[m.co]||C.vua)*k; m.L=gap(m.chu,z,RONG); m.z=vua(m.L,z,RONG); m.H=m.L.length*m.z*1.22; H+=m.H+34*k }); if(H<700)break }
      let y=550-H/2; b.muc.forEach(m=>{ m.y=y; y+=m.H+34*k; const w=Math.max(...m.L.map(l=>wid(l,m.z))),r=CX+w/2; m.d=r>1500?[r-160,m.y+m.H+50]:[r+45,m.y+m.H*.6] }) },
    ve(b){ b.muc.forEach(m=>{ const k=back((T-m.t)/.45),a=s(m.t,.15); if(a<=0)return; g.save(); g.translate(CX,m.y+m.H/2); g.scale(lerp(.8,1,k),lerp(.8,1,k)); m.L.forEach((l,i)=>txt(l,0,(i-(m.L.length-1)/2)*m.z*1.22,m.z,MAU[m.mau]||INK,{a,w:m.co==="nho"?600:700})); g.restore() }) } },
  the:{ xep(b){ const n=b.muc.length,kh=b.mui_ten?90:44,w=(RONG-kh*(n-1))/n; let H=0; b.muc.forEach((m,i)=>{ let z=n>3?60:n>2?80:92; m.L=gap(m.chu,z,w-56); m.z=vua(m.L,z,w-56); m.P=m.phu?gap(m.phu,46,w-56,500):[]; m.zp=m.P.length?vua(m.P,46,w-56,500):0; m.x=X0+i*(w+kh); m.w=w; H=Math.max(H,m.L.length*m.z*1.2+(m.P.length?24+m.P.length*m.zp*1.3:0)+100) });
      H=Math.max(300,Math.min(H,500)); b.muc.forEach(m=>{ m.H=H; m.y=470-H/2; m.d=[m.x+w/2,m.y+H+75] }) },
    ve(b){ b.muc.forEach((m,i)=>{ const a=s(m.t,.35),hi=dangNoi(m,i,b); if(a<=0)return; const y=m.y+30*(1-a),h1=m.L.length*m.z*1.2,h2=m.P.length?24+m.P.length*m.zp*1.3:0; let yy=y+(m.H-h1-h2)/2+m.z*.6;
        if(b.mui_ten&&i){ const p=b.muc[i-1],x0=p.x+p.w+14,x1=m.x-14,x=lerp(x0,x1,a),ym=m.y+m.H/2; g.save();g.globalAlpha*=a;g.strokeStyle=g.fillStyle=MUTE;g.lineWidth=6;g.beginPath();g.moveTo(x0,ym);g.lineTo(x-18,ym);g.stroke();g.beginPath();g.moveTo(x,ym);g.lineTo(x-24,ym-15);g.lineTo(x-24,ym+15);g.fill();g.restore() }
        box(m.x,y,m.w,m.H,28,TILE,LINE,a); box(m.x,y,m.w,m.H,28,null,AMB,a*hi,6); m.L.forEach((l,j)=>txt(l,m.x+m.w/2,yy+j*m.z*1.2,m.z,INK,{a})); yy+=h1-m.z*.6+24+m.zp*.65; m.P.forEach((l,j)=>txt(l,m.x+m.w/2,yy+j*m.zp*1.3,m.zp,MUTE,{a,w:500})) }) } },
  danh_sach:{ xep(b){ const n=b.muc.length,dy=Math.min(170,720/n); b.muc.forEach((m,i)=>{ const z0=Math.min(76,dy*.5); m.z=vua([m.chu],z0,1300); m.zp=m.phu?vua([m.phu],Math.min(42,dy*.27),1300,500):0; m.y=555+(i-(n-1)/2)*dy; m.dy=dy; m.d=[X0+150+Math.max(wid(m.chu,m.z),m.phu?wid(m.phu,m.zp,500):0)+50,m.y+10] }) },
    ve(b){ b.muc.forEach((m,i)=>{ const a=s(m.t,.35),hi=dangNoi(m,i,b),x=X0+150-50*(1-a),r=Math.min(46,m.dy*.33); if(a<=0)return; g.save();g.globalAlpha*=a;g.fillStyle=hi>.5?AMB:"#2a55c0";g.beginPath();g.arc(X0+60,m.y,r,0,7);g.fill();g.restore(); txt(i+1,X0+60,m.y,r*1.1,hi>.5?"#101a3c":INK,{a,w:800}); txt(m.chu,x,m.y-(m.phu?m.zp*.7:0),m.z,INK,{a,al:"left"}); if(m.phu)txt(m.phu,x,m.y+m.z*.62,m.zp,MUTE,{a,al:"left",w:500}) }) } },
  cot:{ noi:1, xep(b){ const n=b.muc.length,dy=Math.min(150,680/n),mx=Math.max(...b.muc.map(m=>m.so)); b.muc.forEach((m,i)=>{ m.y=540+(i-(n-1)/2)*dy; m.dy=dy; m.z=vua([m.ten],Math.min(60,dy*.52),400,700); m.w=Math.max(14,680*m.so/mx); m.hien=(b.truoc||"")+so(m.so,leCua(m.so))+(b.don_vi||""); m.d=[560+m.w+34+wid(m.hien,48,600,MONO)+50,m.y+8] }) },
    ve(b){ const any=Math.max(0,...b.muc.map(m=>m.noi?s(m.t,.4):0)); b.muc.forEach((m,i)=>{ const k=s(b.t+i*.13,.8),hi=m.noi?s(m.t,.4):0,a=k*(1-.4*any*(1-hi)),col=hi>.5?AMB:"#5b86e0"; txt(m.ten,520,m.y,m.z,hi>.5?AMB:INK,{al:"right",a}); box(560,m.y-m.dy*.2,680,m.dy*.4,12,"#13265e",null,a); box(560,m.y-m.dy*.2,m.w*k,m.dy*.4,12,col,null,a); txt((b.truoc||"")+so(m.so*k,leCua(m.so))+(b.don_vi||""),560+m.w*k+34,m.y,48,hi>.5?AMB:INK,{al:"left",a,f:MONO,w:600}) }) } },
  duong:{ noi:1, xep(b){ const n=b.muc.length,mx=Math.max(...b.muc.map(m=>m.so))*1.12; b.muc.forEach((m,i)=>{ m.x=n>1?lerp(230,1480,i/(n-1)):CX; m.y=800-560*m.so/mx; m.hien=(b.truoc||"")+so(m.so,leCua(m.so))+(b.don_vi||""); m.d=i===n-1?[m.x+60,m.y+30]:[m.x+50,m.y+75] }) },
    ve(b){ const k=s(b.t,1.5,io)*(b.muc.length-1)+.001,A=s(b.t,.3); g.save();g.globalAlpha*=A;g.strokeStyle=LINE;g.lineWidth=2;g.beginPath();for(let y=240;y<=800;y+=140){g.moveTo(170,y);g.lineTo(1540,y)}g.stroke();
      const q=[]; b.muc.forEach((m,i)=>{ if(i<=k)q.push([m.x,m.y]); else if(i-1<k){const p=b.muc[i-1],f=k-i+1;q.push([lerp(p.x,m.x,f),lerp(p.y,m.y,f)])} }); g.lineJoin=g.lineCap="round";
      const fl=g.createLinearGradient(0,240,0,800);fl.addColorStop(0,"#5b86e088");fl.addColorStop(1,"#5b86e000");g.fillStyle=fl;g.beginPath();g.moveTo(q[0][0],800);q.forEach(p=>g.lineTo(...p));g.lineTo(q.at(-1)[0],800);g.fill(); g.strokeStyle=TEAL;g.lineWidth=9;g.beginPath();q.forEach((p,i)=>i?g.lineTo(...p):g.moveTo(...p));g.stroke();g.restore();
      b.muc.forEach((m,i)=>{ txt(m.ten,m.x,855,44,MUTE,{a:A,w:600}); const a=cl((k-i+.15)*6),hi=m.noi?s(m.t,.35):0; g.save();g.globalAlpha*=a;g.fillStyle=hi>.5?AMB:INK;g.beginPath();g.arc(m.x,m.y,13+9*hi,0,7);g.fill();g.restore(); txt(m.hien,m.x,m.y-58,lerp(46,64,hi),hi>.5?AMB:INK,{a}) }) } },
  so:{ xep(b){ b.muc.forEach((m,i)=>{ const n=b.muc.length; m.x=X0+RONG*(i+.5)/n; const w=RONG/n-50; m.le=leCua(m.so); m.hien=(m.truoc||"")+so(m.so,m.le)+(m.don_vi||""); m.z=vua([m.hien],n>1?200:330,w,800); m.L=m.chu?gap(m.chu,n>1?50:66,w,600):[]; m.y=470; m.d=n>1&&i<n-1?[m.x,m.y+m.z*.6+m.L.length*66+90]:[m.x+wid(m.hien,m.z,800)/2+45,m.y+30] }) },
    ve(b){ b.muc.forEach(m=>{ const a=s(m.t,.2),k=s(m.t,1.1); txt((m.truoc||"")+so(m.so*k,m.le)+(m.don_vi||""),m.x,m.y,m.z,MAU[m.mau]||AMB,{a,w:800}); const z=b.muc.length>1?50:66; m.L.forEach((l,i)=>txt(l,m.x,m.y+m.z*.6+45+i*z*1.25,z,MUTE,{a:s(m.t+.3,.4),w:600})) }) } },
  so_sanh:{ xep(b){ const n=b.muc.length,w=(RONG-50*(n-1))/n; let H=0; b.muc.forEach((m,i)=>{ m.x=X0+i*(w+50); m.w=w; m.z=vua([m.ten],68,w-80); m.D=(m.dong||[]).map(l=>gap(l,46,w-130,500)); H=Math.max(H,150+m.D.reduce((q,l)=>q+l.length*58+20,0)+20) }); const k=Math.min(1,570/H); b.k=k; b.muc.forEach(m=>{ m.H=H*k; m.y=Math.max(180,470-m.H/2); m.d=[m.x+w/2,m.y+m.H+75] }) },
    ve(b){ b.muc.forEach((m,i)=>{ const a=s(m.t,.35),hi=dangNoi(m,i,b),k=b.k; if(a<=0)return; box(m.x,m.y,m.w,m.H,28,TILE,LINE,a); box(m.x,m.y,m.w,m.H,28,null,AMB,a*hi,6); txt(m.ten,m.x+m.w/2,m.y+72*k,m.z*k,hi>.5?AMB:INK,{a}); let y=m.y+165*k; m.D.forEach((L,j)=>{ const q=s(m.t+.25+j*.22,.35); g.save();g.globalAlpha*=q;g.fillStyle=TEAL;g.beginPath();g.arc(m.x+52,y,9*k,0,7);g.fill();g.restore(); L.forEach(l=>{txt(l,m.x+82,y,46*k,INK,{a:q,al:"left",w:500});y+=58*k}); y+=20*k }) }) } },
  anh:{ xep(b){ const m=b.muc[0],im=b.im,H=m.chu?600:700,k=Math.min(RONG/im.width,H/im.height); m.w=im.width*k; m.H=im.height*k; m.x=CX-m.w/2; m.y=180; m.d=m.x+m.w>1500?[1480,m.y+m.H*.6]:[m.x+m.w+45,m.y+m.H*.5] },
    ve(b){ const m=b.muc[0],a=s(m.t,.4); g.save();g.globalAlpha*=a;g.beginPath();g.roundRect(m.x,m.y,m.w,m.H,22);g.clip();g.imageSmoothingQuality="high";g.drawImage(b.im,m.x,m.y,m.w,m.H);g.restore(); box(m.x,m.y,m.w,m.H,22,null,LINE,a); if(m.chu)txt(m.chu,CX,m.y+m.H+62,vua([m.chu],54,RONG,600),INK,{a,w:600}) } },
  tu_ve:{ xep(b){ b.muc.forEach(m=>m.d=m.diem||[1500,560]); window.TU_VE?.[b.ten]?.xep?.(b) }, ve(b){ const f=window.TU_VE?.[b.ten]; if(!f)throw Error(`rieng.js chưa có TU_VE["${b.ten}"]`); (f.ve||f)(T,b) } }
};
const buoc=[...new Set(D.canh.map(q=>q.buoc).filter(Boolean))];
const xep=b=>{ KHOI[b.loai].xep(b); b.muc.forEach(m=>{ if(m.diem)m.d=m.diem }) };
D.canh.forEach(({bang:b})=>{ if(b.loai!=="anh")xep(b) });
window.SAN_SANG=Promise.all(D.canh.filter(q=>q.bang.loai==="anh").map(async({bang:b})=>{ b.im=new Image(); b.im.src=b.du_lieu; await b.im.decode(); xep(b) })).then(()=>1);
// Bảng chỉ tay: gộp các lần chỉ sát nhau trong một cảnh thành một cử chỉ, tay lướt từ mục này sang mục kia
const CHI_TAY=[]; D.canh.forEach(q=>{ let n; q.bang.muc.filter(m=>m.chi).sort((a,b)=>a.t-b.t).forEach(m=>{ const a=m.t-.45,b=Math.min(m.t+(m.giu||1.7),q.b-.45); if(n&&a<n.b+.7){n.b=Math.max(n.b,b);n.q.push(m)}else CHI_TAY.push(n={a,b:Math.max(b,a+.9),q:[m]}) }) });
CHI_TAY.forEach(n=>{ n.p=t=>{ let [x,y]=n.q[0].d; n.q.slice(1).forEach(m=>{ const k=io((t-m.t+.5)/.6); x=lerp(x,m.d[0],k); y=lerp(y,m.d[1],k)+70*Math.sin(Math.PI*k) }); return [x,y] } });

function draw(t){ T=t; g.globalAlpha=1; g.fillStyle=BG; g.fillRect(0,0,1920,1080);
  const gx=960+260*Math.sin(t*.22), gr=g.createRadialGradient(gx,470,0,gx,470,1250); gr.addColorStop(0,"#1c46b4"); gr.addColorStop(.5,"#0d2468"); gr.addColorStop(1,"#050d2a00"); g.fillStyle=gr; g.fillRect(0,0,1920,1080);
  g.save(); g.strokeStyle="#7fa8ff"; g.globalAlpha=.07; g.lineWidth=1; g.beginPath(); for(let x=(T*6)%80-80;x<1920;x+=80){g.moveTo(x,0);g.lineTo(x,1080)} for(let y=20;y<1080;y+=80){g.moveTo(0,y);g.lineTo(1920,y)} g.stroke(); g.restore();
  const q=D.canh.find(q=>t>=q.a&&t<q.b)||D.canh.at(-1), i=D.canh.indexOf(q), cuoi=i===D.canh.length-1;
  if(buoc.length>1){ const cs=D.canh.filter(u=>u.buoc), f=s(cs[0].a,.4), on=Math.max(-1,...D.canh.slice(0,i+1).map(u=>buoc.indexOf(u.buoc))); const tong=buoc.reduce((w,n)=>w+wid(n,44,600)+48,0), z=44*Math.min(1,1700/tong); let sx=100;
    buoc.forEach((n,j)=>{ const w=wid(n,z,600),d=j<on||(j===on&&!q.buoc&&i>0); txt(n,sx,84,z,j===on&&!d?AMB:d?INK:"#8fa2d4",{a:f,w:600,al:"left"}); box(sx,124,w,6,3,j<=on?(d?INK:AMB):LINE,null,f); sx+=w+48*z/44 }) }
  g.save(); g.globalAlpha=cuoi?1:1-s(q.b-.28,.26,inn); g.translate(0,-24*(cuoi?0:s(q.b-.28,.26,inn))); const b=q.bang; KHOI[b.loai].ve(b); if(b.ghi_chu)txt(b.ghi_chu,X1,945,36,MUTE,{al:"right",w:500,a:s(b.t+.3,.4)}); g.restore(); }
