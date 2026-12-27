// Khung hình kiểu bản tin thời sự: cảnh mở đầu, rồi người dẫn trong trường quay với ảnh bài báo, thanh tiêu đề và chữ chạy.
// ve(t) vẽ một khung hình 1920x1080 lên V. dung.mjs đặt NGUOI (hình người dẫn của khung đó) trước mỗi lần gọi.
const V = document.getElementById("v"), RONG = 1920, CAO = 1080, FONT = "BVN";
let g = V.getContext("2d", { alpha: false }), NGUOI;
const kep = (x) => Math.min(1, Math.max(0, x)), tron = (a, b, k) => a + (b - a) * k;
const cham = (x) => 1 - Math.pow(1 - kep(x), 4), em = (x) => { x = kep(x); return x * x * x * (x * (x * 6 - 15) + 10); };
const CAM = "#F27023", MO = D.mo, LUOT = 1.0, ANH_THU = 1.0;          // MO: lúc bắt đầu lướt từ cảnh mở đầu sang trường quay
const NEN_RONG = 1672, NEN_CAO = 941;                  // khung tọa độ của trường quay; ảnh lớn hơn thì thu về cỡ này
const GAN = { s: 2210 / NEN_RONG, x: 0, y: -62 }, XA = { s: RONG / NEN_RONG, x: 0, y: 0 };

const lop = (w = RONG, h = CAO) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; };
const taiAnh = async (src) => { const im = new Image(); im.src = src; await im.decode(); return createImageBitmap(im); };
let nen;
window.SAN_SANG = (async () => {
  const f = await Promise.all([500, 600, 700].map((w) => document.fonts.load(`${w} 40px ${FONT}`, "Bản tin công nghệ")));
  if (f.some((x) => !x.length)) throw Error("không nạp được font Be Vietnam Pro");
  nen = await taiAnh(D.nen);
  for (const c of D.canh) if (c.bang.anh) c.im = await taiAnh(c.bang.anh);
  boTri();
  return 1;
})();

// ---- chữ và hình cơ bản ----
function kieu(size, w = 700, gian = 0) { g.font = `${w} ${size}px ${FONT}`; g.letterSpacing = `${gian * size}px`; }
function chu(s, x, y, size, { w = 700, mau = "#fff", gian = 0, al = "left", a = 1 } = {}) {
  if (a <= .003) return;
  g.save(); g.globalAlpha *= a; kieu(size, w, gian); g.textAlign = al; g.textBaseline = "alphabetic"; g.fillStyle = mau; g.fillText(s, x, y); g.restore();
}
function rongChu(s, size, w = 700, gian = 0) { g.save(); kieu(size, w, gian); const r = g.measureText(s).width; g.restore(); return r; }
function vua(s, size, max, w = 700, gian = 0) { const r = rongChu(s, size, w, gian); return r > max ? size * max / r : size; }
const bo = (x, y, w, h, r) => { g.beginPath(); g.roundRect(x, y, w, h, r); };
function doc(y0, y1, ...m) { const q = g.createLinearGradient(0, y0, 0, y1); m.forEach(([k, c]) => q.addColorStop(k, c)); return q; }
function ngang(x0, x1, ...m) { const q = g.createLinearGradient(x0, 0, x1, 0); m.forEach(([k, c]) => q.addColorStop(k, c)); return q; }
function quang(x, y, rx, ry, ...m) { g.save(); g.translate(x, y); g.scale(rx, ry); const q = g.createRadialGradient(0, 0, 0, 0, 0, 1); m.forEach(([k, c]) => q.addColorStop(k, c)); g.fillStyle = q; g.fillRect(-9, -9, 18, 18); g.restore(); }
function vach(x, y, h, mau) { g.save(); g.transform(1, 0, -.21, 1, x + .21 * h / 2, y); g.fillStyle = mau; bo(0, 0, h * .52, h, h * .14); g.fill(); g.restore(); }
function logo(x, y, h) { ["#1B84DA", CAM, "#0DB04B"].forEach((m, i) => vach(x + i * h * .67, y, h, m)); }

// ---- nền ----
const xanh = lop();                                    // lớp xanh chuyển sắc che nửa phải của cảnh mở đầu
function boTri() {
  const cu = g; g = xanh.getContext("2d");
  g.fillStyle = "#030a1f"; g.fillRect(0, 0, RONG, CAO);
  quang(883, 540, 1200, 900, [0, "#0f4aa3"], [.38, "#0a2a6b"], [.72, "#051337"], [1, "#030a1f"]);
  quang(1300, 1120, 700, 240, [0, "#1b84da66"], [1, "#1b84da00"]);
  g.globalCompositeOperation = "destination-in";
  g.fillStyle = ngang(690, 930, [0, "#0000"], [.5, "#0008"], [1, "#000"]); g.fillRect(0, 0, RONG, CAO);
  g = cu;
  let x = 0; tin.forEach((q) => { q.x = x; q.w = rongChu(q.s, 28, 500); x += q.w + 100; }); dai = x;
}
function vaoCam(k) { g.translate(tron(GAN.x, XA.x, k), tron(GAN.y, XA.y, k)); const s = tron(GAN.s, XA.s, k); g.scale(s, s); }

// ---- chữ chạy: mọi tin trong tuần, chạy đều một tốc độ suốt video ----
const tin = D.chay.map((s) => ({ s })); let dai = 1;
const THANH = { x: 72, y: 801, w: 1776, h: 231, r: 32 }, CHAY_Y = 964, TOC = 105;
const RAY = { x: 344, w: THANH.x + THANH.w - 344 }, ray = lop(RAY.w, 68);
function chuChay(t) {
  const cu = g; g = ray.getContext("2d"); g.clearRect(0, 0, ray.width, 68);
  let x = 56 - Math.max(0, t - MO - 1.6) * TOC % dai;
  while (x < RAY.w) { for (const q of tin) { const a = x + q.x; if (a < RAY.w && a + q.w + 100 > 0) { chu(q.s, a, 44, 28, { w: 500 }); logo(a + q.w + 32, 25, 18); } } x += dai; }
  g.globalCompositeOperation = "destination-in"; g.fillStyle = ngang(0, RAY.w, [0, "#0000"], [60 / RAY.w, "#000"], [1 - 140 / RAY.w, "#000"], [1, "#0000"]); g.fillRect(0, 0, RAY.w, 68);
  g.globalCompositeOperation = "source-over"; g = cu; g.drawImage(ray, RAY.x, CHAY_Y);
}

// ---- thanh tiêu đề ----
const nho = lop(THANH.w / 12, Math.round(THANH.h / 12));
function noiDung(c, a, dy) {                            // chữ của một cảnh; a: độ rõ, dy: đang trượt
  if (a <= .003) return;
  const b = c.bang, x = 116, y = 853;
  g.save(); g.globalAlpha *= a; g.translate(0, dy);
  vach(x, y - 22, 26, CAM); chu(b.nhan, x + 26, y, 27, { w: 600 });
  if (b.phu) chu(b.phu, x + 26 + rongChu(b.nhan, 27, 600) + 16, y, 27, { w: 500, mau: "#d6e6ff" });
  if (b.dem) chu(b.dem, THANH.x + THANH.w - 44, y, 27, { w: 500, mau: "#d6e6ff", al: "right" });
  chu(b.tieu_de, x, 925, vua(b.tieu_de, 54, THANH.w - 88, 700, -.03), { gian: -.03 });
  g.restore();
}
function thanh(t, hien) {
  const k = cham((t - MO - .75) / .8); if (k <= 0) return;
  const { x, y, w, h, r } = THANH, dy = 110 * (1 - k);
  nho.getContext("2d").drawImage(V, x, y, w, h, 0, 0, nho.width, nho.height);
  g.save(); g.globalAlpha = k; g.translate(0, dy);
  g.save(); g.shadowColor = "#0009"; g.shadowBlur = 80; g.shadowOffsetY = 30; g.fillStyle = "#08276b"; bo(x, y, w, h, r); g.fill(); g.restore();
  g.save(); bo(x, y, w, h, r); g.clip(); g.imageSmoothingQuality = "high"; g.drawImage(nho, x, y, w, h);
  g.fillStyle = ngang(x, x + w, [0, "#0b67b1f2"], [.45, "#0a4b96e0"], [1, "#08276bc7"]); g.fillRect(x, y, w, h);
  g.fillStyle = "#04102eb8"; g.fillRect(x, CHAY_Y, w, 68);
  chu(D.nhan_chay, 116, CHAY_Y + 44, 28, { mau: "#FF9A5C" }); chuChay(t);
  hien.forEach(([c, a, d]) => noiDung(c, a, d * 26)); g.restore();
  g.strokeStyle = "#ffffff3d"; g.lineWidth = 1.5; bo(x + .75, y + .75, w - 1.5, h - 1.5, r); g.stroke(); g.restore();
}

// ---- ảnh bài báo ----
function anhBao(c, a, t) {
  if (!c.im || a <= .003) return;
  const W = 830, H = 500, k = Math.max(W / c.im.width, H / c.im.height) * (1.005 + .035 * kep((t - c.a) / (c.b - c.a)));   // phóng rất chậm cho ảnh đỡ đứng im
  const iw = c.im.width * k, ih = c.im.height * k, s = tron(.95, 1, a);
  g.save(); g.globalAlpha = a; g.translate(72 + W / 2, 178 + H / 2 + 24 * (1 - a)); g.scale(s, s); g.translate(-W / 2, -H / 2);
  for (const [m, b, y] of [["#1b84da59", 90, 0], ["#000a", 80, 30]]) { g.save(); g.shadowColor = m; g.shadowBlur = b; g.shadowOffsetY = y; g.fillStyle = "#04102e"; bo(0, 0, W, H, 32); g.fill(); g.restore(); }
  g.save(); bo(0, 0, W, H, 32); g.clip(); g.imageSmoothingQuality = "high"; g.drawImage(c.im, (W - iw) / 2, (H - ih) * .3, iw, ih);
  g.fillStyle = doc(H * .76, H, [0, "#030a1f00"], [1, "#030a1fb3"]); g.fillRect(0, 0, W, H); chu(c.bang.nguon_anh, W - 28, H - 27, 22, { w: 500, al: "right" }); g.restore();
  g.strokeStyle = "#ffffff40"; g.lineWidth = 2; bo(1, 1, W - 2, H - 2, 31); g.stroke(); g.restore();
}

// Đầu mỗi tin: ảnh phủ kín màn hình trong lúc đọc tiêu đề, tới c.thu thì thu về chỗ của khung ảnh và lộ người dẫn ra.
function anhMo(c, t) {
  if (!c.im) return;
  const vao = em((t - c.a) / .6), k = em((t - c.thu) / ANH_THU); if (vao <= 0) return; if (k >= 1) return anhBao(c, 1, t);
  const x = tron(0, 72, k), y = tron(0, 178, k), W = tron(RONG, 830, k), H = tron(CAO, 500, k), r = 32 * k;
  const z = tron(1.07 - .05 * kep((t - c.a) / (c.thu + ANH_THU - c.a)), 1.005 + .035 * kep((t - c.a) / (c.b - c.a)), k), m = Math.max(W / c.im.width, H / c.im.height) * z, iw = c.im.width * m, ih = c.im.height * m;
  g.save(); g.globalAlpha = vao;
  g.save(); g.shadowColor = "#000a"; g.shadowBlur = 80 * k; g.shadowOffsetY = 30 * k; g.fillStyle = "#04102e"; bo(x, y, W, H, r); g.fill(); g.restore();
  g.save(); bo(x, y, W, H, r); g.clip(); g.imageSmoothingQuality = "high"; g.drawImage(c.im, x + (W - iw) / 2, y + (H - ih) * .3, iw, ih);
  g.fillStyle = doc(y, y + H * .2, [0, `rgba(3,10,31,${.55 * (1 - k)})`], [1, "#030a1f00"]); g.fillRect(x, y, W, H);
  g.fillStyle = doc(y + H * .76, y + H, [0, "#030a1f00"], [1, "#030a1fb3"]); g.fillRect(x, y, W, H);
  chu(c.bang.nguon_anh, x + W - tron(72, 28, k), y + tron(772, H - 27, k), 22, { w: 500, al: "right" }); g.restore();
  g.strokeStyle = `rgba(255,255,255,${.25 * k})`; g.lineWidth = 2; bo(x + 1, y + 1, W - 2, H - 2, r); g.stroke(); g.restore();
}

// ---- cảnh mở đầu ----
const dongTieuDe = (() => { const u = D.ten.split(" "), L = [""]; g.font = `700 140px ${FONT}`; return () => { if (L[0]) return L; L.length = 0; let d = ""; for (const w of u) { const n = d ? d + " " + w : w; if (d && rongChu(n, 140, 700, -.04) > 720) { L.push(d); d = w; } else d = n; } L.push(d); return L; }; })();
function moDau(t, ra) {
  const L = dongTieuDe(), z = Math.min(140, 340 / L.length, ...L.map((l) => vua(l, 140, 880, 700, -.04))), y0 = 636 - L.length * z * 1.14, di = -60 * ra, ro = 1 - kep(ra * 1.6);
  L.forEach((l, i) => { const k = cham((t - .35 - i * .16) / .9); g.save(); g.shadowColor = "#0b67b1aa"; g.shadowBlur = 50; g.shadowOffsetY = 8; chu(l, 950 + di, y0 + (i + .82) * z * 1.14 + 60 * (1 - k), z, { gian: -.04, a: k * ro }); g.restore(); });
  const k = cham((t - .95) / .9); if (k * ro <= .003) return;
  const wt = rongChu(D.tuan, 40) + 64, wn = rongChu(D.ngay, 36, 500), w = 10 + wt + 28 + wn + 40, y = 681 + 50 * (1 - k);
  g.save(); g.globalAlpha = k * ro; g.translate(di, 0);
  g.save(); g.fillStyle = "#ffffff1c"; bo(950, y, w, 98, 49); g.fill(); g.restore(); g.strokeStyle = "#ffffff38"; g.lineWidth = 1; bo(950.5, y + .5, w - 1, 97, 48); g.stroke();
  g.fillStyle = doc(y + 10, y + 88, [0, "#ff8b45"], [1, CAM]); bo(960, y + 10, wt, 78, 39); g.fill(); chu(D.tuan, 992, y + 63, 40, { mau: "#1A1A2E" }); chu(D.ngay, 960 + wt + 28, y + 62, 36, { w: 500 }); g.restore();
}

// ---- người dẫn ----
function nguoiDan() {
  if (!NGUOI) return;
  if (D.o) { const [x, y, w, h] = D.o; g.drawImage(NGUOI, x, y, w, h); return; }             // vùng quanh người, ghép lại đúng chỗ trong ảnh trường quay
}
function nguoiRoi(a) {                                 // người tách khỏi nền, phần dưới khuất sau thanh tiêu đề
  if (D.o || !NGUOI || a <= 0) return;
  const H = 960, W = NGUOI.width * H / NGUOI.height; g.save(); g.globalAlpha = a; g.shadowColor = "#5fa8ff70"; g.shadowBlur = 18; g.imageSmoothingQuality = "high"; g.drawImage(NGUOI, 1400 - W / 2, 1090 - H, W, H); g.restore();
}

function ve(t) {
  const luot = em((t - MO) / LUOT), v = V.getContext("2d", { alpha: false });
  g = v; g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.filter = "none"; g.imageSmoothingQuality = "high";
  g.save(); if (t < MO + LUOT) { const z = 1.04 - .04 * em(t / (MO + LUOT)); g.translate(330, 540); g.scale(z, z); g.translate(-330, -540); }
  vaoCam(D.o ? luot : 0); g.drawImage(nen, 0, 0, NEN_RONG, NEN_CAO); nguoiDan(); g.restore();
  const che = D.o ? 1 - luot : 1; if (che > 0) { g.save(); g.globalAlpha = che; g.drawImage(xanh, 0, 0); g.restore(); }
  nguoiRoi(luot);
  g.fillStyle = doc(0, CAO, [0, `rgba(3,10,31,${.6 * luot})`], [.15, "rgba(3,10,31,0)"], [.6, "rgba(3,10,31,0)"], [.86, `rgba(3,10,31,${.65 * luot})`], [1, `rgba(3,10,31,${tron(.8, .95, luot)})`]); g.fillRect(0, 0, RONG, CAO);
  if (luot > 0) { g.fillStyle = ngang(0, RONG / 2, [0, `rgba(3,10,31,${.5 * luot})`], [1, "rgba(3,10,31,0)"]); g.fillRect(0, 0, RONG / 2, CAO); }
  // cảnh đang nói và cảnh vừa xong chồng nhau trong lúc đổi tin
  const i = Math.max(0, D.canh.findLastIndex((c) => t >= c.a)), c = D.canh[i], truoc = D.canh[i - 1], q = t - c.a, vao = i ? cham((q - .22) / .6) : 1, het = truoc ? 1 - kep(q / .28) : 0;
  const vaoAnh = i ? cham((q - .15) / .8) : cham((t - MO - 1) / .8);
  if (truoc) anhBao(truoc, het, t); c.thu ? anhMo(c, t) : anhBao(c, vaoAnh, t);
  thanh(t, [...(truoc && !(truoc.bang.tieu_de === c.bang.tieu_de) ? [[truoc, het, het - 1]] : []), [c, truoc && truoc.bang.tieu_de === c.bang.tieu_de ? 1 : vao, 1 - vao]]);
  if (luot < 1) moDau(t, luot);
  const bx = tron(950, 72, luot), hien = cham(t / .8); g.save(); g.globalAlpha = hien; g.shadowColor = "#000c"; g.shadowBlur = 16; g.shadowOffsetY = 2; logo(bx, 60, 25.6); chu("FPT Tech Pulse", bx + 64, 84, 32, { gian: -.02 }); g.restore();
  const s = "Nội dung tạo bởi AI", w = rongChu(s, 22, 500) + 44, x = 1848 - w; g.save(); g.fillStyle = "#0a1c4a99"; bo(x, 50, w, 48, 24); g.fill(); g.strokeStyle = "#ffffff2e"; g.lineWidth = 1; bo(x + .5, 50.5, w - 1, 47, 23.5); g.stroke(); chu(s, x + 22, 82, 22, { w: 500, mau: "#e3ecff" }); g.restore();
  if (t < .4) { g.fillStyle = `rgba(3,10,31,${1 - t / .4})`; g.fillRect(0, 0, RONG, CAO); }
}
