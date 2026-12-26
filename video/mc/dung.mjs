// node dung.mjs <thư mục làm việc> <thư mục có node_modules/playwright-core> <tổng giây> [giây,giây,...]  (do dung.py gọi)
import {createRequire} from "node:module"; import fs from "node:fs"; import path from "node:path"; import os from "node:os"; import {pathToFileURL} from "node:url";
const [dir,pw,tong,pick]=process.argv.slice(2), {chromium}=createRequire(path.resolve(pw,"package.json"))("playwright-core"), FPS=25;
const ts=pick?pick.split(",").map(Number):Array.from({length:Math.round(+tong*FPS)},(_,i)=>i/FPS), out=path.join(dir,pick?"xem":"khung"); fs.rmSync(out,{recursive:true,force:true}); fs.mkdirSync(out,{recursive:true});
const mo=async()=>{ for(const channel of ["chrome","msedge"])try{return await chromium.launch({channel})}catch(e){ if(!/not found|is not installed|doesn't exist/i.test(e.message))throw e } throw Error("cần Chrome hoặc Edge để vẽ khung hình"); };
const SO=pick?2:Math.max(2,Math.min(8,Math.floor(os.cpus().length/2))); let next=0,loi=0;
await Promise.all(Array.from({length:SO},async()=>{ const b=await mo(); try{ const p=await b.newPage(); p.on("pageerror",e=>{console.error("LỖI TRANG:",e.message);loi=1}); await p.goto(pathToFileURL(path.join(dir,"trang.html")).href); await p.evaluate(()=>window.SAN_SANG);
  while(next<ts.length&&!loi){ const i=next++, u=await p.evaluate(t=>{ve(t);return V.toDataURL("image/jpeg",.96)},ts[i]); fs.writeFileSync(path.join(out,String(i).padStart(5,"0")+".jpg"),Buffer.from(u.split(",")[1],"base64")); if(!pick&&i%25===0)console.log(`  ${i}/${ts.length}`); } }catch(e){console.error(e.message);loi=1} finally{await b.close()} }));
process.exit(loi);
