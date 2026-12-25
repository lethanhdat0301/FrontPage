# AutoVTV: dựng lại giao diện trong repo

Ngày 25/12/2026. Người dùng duyệt bằng câu "Làm theo đề xuất".

## Mục đích

Có một trang AutoVTV nằm trong repo để trình diễn ở hackathon: bản tin công nghệ do phóng viên AI dẫn cho lãnh đạo FPT trong giao ban sáng thứ Hai. Xem ngay, nghe khi di chuyển, đọc sâu khi cần. Nguồn yêu cầu: `AutoVTV-Prompt.md`, `AutoVTV-UI.pdf` và gói `AutoVTV-Handoff` (bản demo, `styles.css`, ảnh mẫu trong `screens`).

## Mục tiêu

- Ba mẫu A (Bản tin và hàng đợi), B (Phòng giao ban), C (Chọn nhanh chủ đề) với bộ chuyển trên header, vì chưa mẫu nào được chọn.
- Màn hình đọc chi tiết D dùng chung cho cả ba.
- Chạy được trên laptop và điện thoại, giống ảnh tham chiếu ở 1366 và 390px, không vỡ ở 1024 và 320px.
- Số đo (màu, cỡ chữ, tỉ lệ khung, vị trí ảnh) lấy theo bảng trong yêu cầu và `styles.css` của gói handoff.

## Ngoài phạm vi

- Không nối với tin thật W52. Kỳ mẫu 19/01/2026 với bốn tin CES được giữ nguyên.
- Không đụng tới trang FPT Tech Pulse trong `web/`.
- Không tạo ảnh mới. Dùng `host.jpg` và `news.jpg` có sẵn.
- Không đổi màu cam thương hiệu. Chỉ đo tương phản và báo lại.

## Điều không được xảy ra

- Trang tự bật tiếng khi vừa mở.
- Chữ che mắt MC, nút phát chồng tiêu đề, trang tràn ngang.
- Người đọc mở bài rồi không quay lại được, hoặc quay lại mà mất vị trí cuộn.

## Các cách đã cân nhắc

1. **Chép nguyên bản demo vào repo.** Nhanh nhất, nhưng mã viết nén, dữ liệu trộn trong mã, vùng chạm nhỏ, không dùng được bằng bàn phím. Không thêm được gì so với gói handoff.
2. **Viết lại thành mã đọc được trong `web/autovtv/`, dữ liệu tách file riêng.** Đã chọn. Giữ đúng diện mạo, sửa được các điểm yêu cầu ghi ở mục "khi hoàn thiện sản phẩm", và để sẵn chỗ cho tin thật.
3. **Thay trang `web/` và chạy bằng tin thật W52.** Cho thấy cả chuỗi tự động, nhưng 12 tin không có ảnh riêng (bộ ảnh chỉ có bốn ảnh) và hàng đợi sẽ khác ảnh mẫu. Để lại cho bước sau.

## Thiết kế

- **Vị trí:** `web/autovtv/` gồm `index.html`, `styles.css`, `data.js`, `app.js`, thư mục `assets` (ảnh, font Inter, giấy phép OFL). Không cần build. Mở qua máy chủ tĩnh sẵn có ở `web/`: `http://localhost:5173/autovtv/`.
- **Dữ liệu:** `data.js` đặt `window.AUTOVTV` gồm thông tin kỳ (ngày, nhãn) và danh sách tin; mỗi tin có chủ đề, tiêu đề ngắn, tiêu đề đầy đủ, tóm tắt, nguồn, ngày, hai đoạn nội dung, góc nhìn cho FPT, đường dẫn gốc, tên chủ đề ngắn và vị trí ảnh. Giao diện chỉ đọc file này.
- **Trình phát:** phát/dừng, chuyển tin, âm lượng, tua, thời gian, tốc độ, phụ đề, phóng to, Chỉ nghe, công tắc Tự động phát. Thời lượng tính từ độ dài lời đọc như bản demo. Giọng đọc dùng giọng tiếng Việt của thiết bị; không có thì bật phụ đề.
- **Khác bản demo:** vùng chạm tối thiểu 44 × 44px mà icon giữ nguyên cỡ; mọi điều khiển là nút thật có nhãn và viền focus; phím Space, mũi tên, Esc trong khung phát; đóng bài đọc trả về đúng vị trí cuộn và nút vừa bấm; nội dung chèn vào trang được thoát ký tự.
- **Mẫu được chọn** lưu trong địa chỉ trang (`#A`, `#B`, `#C`) như bản demo.

## Kiểm thử

Mở trang ở 1366 × 940, 1024, 390 × 844 và 320px cho từng mẫu và màn hình đọc. Đối chiếu với ảnh trong `screens`: vị trí khuôn mặt, ngắt dòng tiêu đề, chiều cao khung phát, số tin nhìn thấy. Kiểm tra không tràn ngang và không có lỗi trong console.

## Để người dựng quyết

Tên lớp CSS, cách chia hàm trong `app.js`, cách mở rộng vùng chạm.
