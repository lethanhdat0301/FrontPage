# AutoVTV UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trang AutoVTV chạy được trong `web/autovtv/` với ba mẫu A, B, C, màn hình đọc chi tiết và trình phát mô phỏng, giống ảnh tham chiếu ở laptop và điện thoại.

**Architecture:** Trang tĩnh không build. `data.js` đặt `window.AUTOVTV`; `app.js` đọc dữ liệu, dựng HTML theo mẫu đang chọn và giữ trạng thái trình phát; `styles.css` mang toàn bộ số đo, mẫu được chọn là lớp `A`/`B`/`C` trên `<body>`. Sự kiện bắt qua `data-act` trên `#app`, không dùng `onclick` trong HTML.

**Tech Stack:** HTML, CSS (container query units), JavaScript thuần, Web Speech API. Máy chủ tĩnh `front-page` trong `.claude/launch.json` (cổng 5173, thư mục `web`).

**Spec:** `docs/superpowers/specs/2026-12-25-autovtv-ui-design.md`. Nguồn số đo: `AutoVTV-Handoff/styles.css`, `AutoVTV-Handoff/app.js`, `AutoVTV-Handoff/screens/*.png`, `AutoVTV-Prompt.md`.

## Global Constraints

- Màu: nền A `#FFFFFF`, C `#F3F7FB`, B `#061226`; chữ chính `#102340` / B `#FFFFFF`; chữ phụ `#54657B` / B `#B0BFD4`; đường kẻ `#DCE4ED` / B `#25344A`; nền điều khiển `#EFF5FB` / B `#172943`; link `#0066B3` / B `#71BAFF`; cam `#F37021`; xanh lá `#0DB14B`; nhãn trên ảnh `#FF8A40`.
- Font Inter từ `assets`, Regular 400 và Bold cho 700 đến 900; dự phòng Arial, sans-serif. Tiêu đề line-height 1.22, tracking -0.035em; chữ trong khung phát 1.05 và -0.045em; nội dung 1.5.
- Nội dung rộng `min(92%, 1312px)`, từ 650px trở xuống 91%. Header 76px / 60px. Điểm đổi bố cục 980px và 650px.
- Không dùng `100vw` cho phần tử tràn mép (thanh cuộn gây tràn ngang). Phần tử tràn mép nằm ngoài khối giới hạn bề rộng.
- Không phát tiếng trước khi người dùng bấm. Kỳ mẫu giữ ngày 19/01/2026.
- Mọi chữ lấy từ `data.js` phải thoát ký tự trước khi chèn. Liên kết nguồn chỉ nhận `http(s)`.
- Không sửa gì trong `web/` ngoài thư mục `web/autovtv/`.

## Review Focus

- Bề rộng 320px: hàng điều khiển trong khung phát có 6 đến 7 nút, không được tràn hay chồng lên nhau.
- Thiết bị không có giọng tiếng Việt: bấm phát phải hiện phụ đề thay vì im lặng.
- Đang phát thì đổi mẫu, mở bài đọc hoặc chọn tin khác: tiếng cũ phải dừng, không đọc chồng.
- Mở bài đọc khi đã cuộn sâu rồi đóng bằng Esc, nút quay lại hoặc bấm nền tối: về đúng vị trí cuộn.
- `data.js` thiếu hoặc rỗng: trang hiện một dòng báo thay vì màn hình trắng.

---

### Task 1: Ảnh, font và dữ liệu

**Files:**
- Create: `web/autovtv/assets/` (chép `host.jpg`, `news.jpg`, `Inter-Regular.woff`, `Inter-Bold.woff`, `OFL.txt` từ gói handoff)
- Create: `web/autovtv/data.js`

**Interfaces:**
- Produces: `window.AUTOVTV = { issue, overview, stories }`.
  - `issue`: `{ date, dateStage, event, note }`.
  - `overview`: `{ title, summary, kicker, stageTitle: string[], wideTitle: string[], script: string[] }`.
  - `stories[]`: `{ topic, short, title, summary, source, date, body: string[], fpt, url, chip, image }`, `image` từ 1 đến 4 theo thứ tự chip, robot, xe tự lái, máy chủ.

- [ ] Chép năm tệp trong `assets`.
- [ ] Viết `data.js` với đúng chữ của bốn tin CES và lời dẫn tổng hợp trong `AutoVTV-Handoff/app.js`.
- [ ] Kiểm tra sau Task 2: trong trang, `AUTOVTV.stories.length === 4`.

### Task 2: Khung trang, trình phát và ba mẫu

**Files:**
- Create: `web/autovtv/index.html`, `web/autovtv/styles.css`, `web/autovtv/app.js`

**Interfaces:**
- Consumes: `window.AUTOVTV` (Task 1).
- Produces: `#app` chứa header, khung phát `.stage`, hàng đợi `.queue` (A, B) hoặc khối giới thiệu `.brief` cùng `.chapters` (C), danh sách `.feed`; mỗi hàng tin là `button.story[data-act="read"][data-arg="<1..4>"]`. `<dialog id="detail">` để trống cho Task 3. Mẫu đọc từ `location.hash` (`#A`, `#B`, `#C`).

- [ ] Viết `index.html`: `lang="vi"`, viewport, `#app`, `<dialog id="detail">`, nạp `data.js` rồi `app.js`.
- [ ] Viết `styles.css` theo `AutoVTV-Handoff/styles.css`, đổi ba điểm: phần tử tràn mép không dùng `100vw`; mọi nút có vùng chạm 44 × 44px mà icon giữ cỡ (hàng điều khiển co lại được khi hẹp); thêm viền `:focus-visible` và tắt hiệu ứng phóng ảnh khi `prefers-reduced-motion`.
- [ ] Viết `app.js`: trạng thái trình phát; thời lượng mỗi câu `ceil(số từ / 3.7) + 1` giây; phát/dừng, tin kế, âm lượng, tua, tốc độ 1 đến 1.5 bước 0.25, phụ đề, phóng to, Chỉ nghe, Tự động phát; hết tin thì sang tin kế nếu công tắc bật và chưa phải tin cuối. Giữ focus qua mỗi lần dựng lại bằng `data-k`. Phím trong khung phát: Space phát/dừng, mũi tên trái/phải tua 5 giây, M tắt tiếng, C phụ đề, F phóng to, Esc thoát phóng to.
- [ ] Kiểm tra ở `http://localhost:5173/autovtv/`: đồng hồ các tin là 00:22, 00:44, 00:40, 00:42, 00:41 như ảnh mẫu; bấm phát thì đồng hồ chạy và tiêu đề trên hình ẩn; chưa bấm thì `speechSynthesis.speaking === false`; console không có lỗi.
- [ ] Kiểm tra `document.documentElement.scrollWidth <= clientWidth` ở 1366, 1024, 390, 320px cho cả ba mẫu.

### Task 3: Màn hình đọc chi tiết

**Files:**
- Modify: `web/autovtv/app.js`, `web/autovtv/styles.css`

**Interfaces:**
- Consumes: `button.story[data-act="read"]`, `<dialog id="detail">` (Task 2).

- [ ] Dựng nội dung hộp thoại theo thứ tự: hàng ghim (quay lại, Nghe tin), chủ đề, nguồn và ngày, tiêu đề, tóm tắt, ảnh có chú thích, hai đoạn nội dung, Góc nhìn cho FPT, liên kết nguồn.
- [ ] Laptop: rộng `min(94%, 740px)`, cao tối đa `93dvh`, nền sau `#020D24BB`. Từ 650px trở xuống: toàn màn hình.
- [ ] Đóng bằng nút quay lại, Esc hoặc bấm nền tối: trả về đúng `scrollY` lúc mở và focus về hàng tin vừa bấm. Nghe tin: đóng, bật Chỉ nghe, phát tin đó, cuộn lên khung phát.
- [ ] Kiểm tra: cuộn tới tin thứ ba, mở, đóng bằng từng cách; `scrollY` trước và sau bằng nhau.

### Task 4: Đối chiếu và đo

- [ ] Chụp từng mẫu ở 1366 × 940 và 390 × 844, đặt cạnh ảnh trong `AutoVTV-Handoff/screens`: vị trí khuôn mặt, ngắt dòng tiêu đề, chiều cao khung phát, số tin nhìn thấy.
- [ ] Chạy lại năm dòng trong Review Focus.
- [ ] Đo tương phản chữ trắng trên `#F37021` và ghi số vào báo cáo cuối, không đổi màu.
