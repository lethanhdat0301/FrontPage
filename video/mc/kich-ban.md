# Định dạng kich-ban.json

```json
{
  "tieu_de": "hiện ở góc dưới 4 giây đầu", "phu_de": "dòng nhỏ, có thể bỏ",
  "giong": "Mai Anh", "cao_do": 1.09, "nhan": "Phóng viên AI", "ket": 1.8,
  "nguoi": { "ao": "xanh", "toc": "nau" },
  "canh": [ { "buoc": "tên bước", "loi": ["Câu một.", "Câu hai."], "nghi": 0.6, "bang": { "loai": "...", "muc": [] } } ]
}
```

- `ao`: xanh, do, xanh-la, tim, trang, den. `toc`: nau, den, hat-de.
- `giong`: MC là nữ nên dùng giọng nữ: Mai Anh (Bắc), Thùy Dung (Nam). `cao_do`: 1 = giọng gốc, 1.09 = trẻ hơn (mặc định), 1.16 = trẻ hơn nữa.
- `buoc`: nhãn trên thanh tiến trình đầu bảng. Các cảnh cùng nhãn gộp làm một; bỏ ở cảnh mở đầu và kết.
- `nghi`: giây nghỉ sau cảnh. `ket`: giây giữ hình cuối.
- Trong `loi`, `{hiện|đọc}` tách chữ trên phụ đề khỏi cách đọc.

## Thuộc tính chung của mỗi mục trong `muc`

| Tên | Nghĩa |
|---|---|
| `khi` | Từ hoặc cụm từ trong `loi` của **chính cảnh đó**; mục hiện đúng lúc từ ấy được đọc. Tìm lần xuất hiện kế tiếp sau mục trước, nên xếp các mục theo thứ tự nói. Có thể là số giây tính từ đầu cảnh. Bỏ trống: các mục hiện lần lượt từ đầu cảnh. |
| `chi` | `true`: MC chỉ tay vào mục đó. |
| `giu` | Giữ tay bao nhiêu giây (mặc định 1.7). |
| `diem` | `[x, y]` trên bảng 1920x1080, khi muốn tự đặt chỗ ngón tay chạm. |

Tay với tới khoảng x ≥ 1260. Mục nằm bên trái hơn thì MC chỉ về hướng đó và mục được viền cam. Các lần chỉ cách nhau dưới khoảng 0,7 giây nối thành một cử chỉ lướt.

`ghi_chu` đặt ở cấp `bang`: dòng nhỏ góc dưới phải, dùng cho nguồn số liệu.

## Các loại bảng

| `loai` | Mục | Ghi chú |
|---|---|---|
| `chu` | `chu`, `co` (lon/vua/nho), `mau` (trang/cam/xam/xanh) | Chữ lớn giữa bảng, 1-3 mục. Hợp để mở và kết. |
| `the` | `chu`, `phu` | 2-4 thẻ ngang. `"mui_ten": true` ở cấp bang nối thành quy trình. |
| `danh_sach` | `chu`, `phu` | 2-5 dòng đánh số. |
| `cot` | `ten`, `so` | Thanh ngang, 2-6 dòng. Cấp bang: `don_vi`, `truoc` (ví dụ "$"). Tất cả hiện từ đầu; `khi` ở mục là lúc **làm nổi**, `khi` ở cấp bang là lúc biểu đồ hiện. |
| `duong` | `ten`, `so` | Biểu đồ đường, 3-7 mốc, trục từ 0, số không âm. Cách dùng `khi` như `cot`. |
| `so` | `so`, `don_vi`, `truoc`, `chu`, `mau` | 1-3 con số lớn chạy đếm lên. |
| `so_sanh` | `ten`, `dong` (danh sách chữ) | 2-3 cột, mỗi cột 2-4 dòng. |
| `anh` | `tep`, `chu` | Một ảnh trong thư mục video (`tep` tính từ thư mục đó). |
| `tu_ve` | `khi`, `chi`, `diem` | Cấp bang: `ten`. Vẽ bằng `rieng.js`. |

`so` là số JSON (`37.6`), màn hình tự ghi kiểu Việt Nam (`37,6`).

## tu_ve

`rieng.js` cùng thư mục với `kich-ban.json`. Vẽ là hàm thuần của thời gian `t`: không giữ trạng thái, không dùng `Math.random()` hay `Date`, vì các khung hình được dựng song song, không theo thứ tự.

```js
window.TU_VE = {
  song(t, b) {                                 // b = bang, b.muc[i].t = lúc từ khóa được đọc (giây)
    const a = s(b.muc[0].t, .4);               // 0→1 trong .4 giây
    g.save(); g.globalAlpha *= a; g.strokeStyle = TEAL; g.lineWidth = 8; g.beginPath();
    for (let x = X0; x <= X1; x += 8) g.lineTo(x, 520 + 120 * Math.sin(x / 90 + t * 3));
    g.stroke(); g.restore();
    txt("nhãn", CX, 800, 70, INK, { a });
  }
};
```

Có sẵn (xem đầu `assets/bang.js`): `g`, `txt(chữ,x,y,cỡ,màu,{a,w,al})`, `box(x,y,w,h,bo,nền,viền,a)`, `wid`, `s(lúc,dài,hàm)`, `lerp`, `io`, `out`, `back`, màu `INK MUTE AMB TEAL TILE LINE`, vùng `X0`=120, `X1`=1600, `CX`=860. Giữ nội dung trong x 120-1600, y 180-940; khi MC phải chỉ sang trái thì chừa trống phần dưới y=740.
