# AutoVTV · Yêu cầu tái tạo UI/UX

Bạn là Product Designer kiêm Frontend Engineer. Hãy dựng lại AutoVTV, bản tin công nghệ tiếng Việt do phóng viên AI dẫn cho lãnh đạo FPT trong giao ban sáng thứ Hai. Ưu tiên xem ngay, nghe khi di chuyển, đọc sâu theo nhu cầu. Hãy tạo giao diện hoạt động được và kiểm thử cả laptop lẫn điện thoại.

Nếu nhận được gói AutoVTV-Handoff.zip, giải nén và mở index.html trước. Dùng styles.css để lấy thông số chính xác. Đối chiếu thư mục screens với màn hình thực tế. Dùng ảnh và font trong assets để giữ đúng diện mạo. A, B, C là ba phương án riêng. D là màn hình đọc chung, minh họa trên nền A. Nếu chỉ được yêu cầu một mẫu, triển khai mẫu đó và màn hình đọc. Nếu chưa chọn, dựng cả ba và dùng bộ chuyển A/B/C như bản demo. Ẩn bộ chuyển khi chốt sản phẩm.

## 1. Ngôn ngữ hình ảnh

Kết hợp cách tổ chức tin video của VTV và The Guardian Video với nhận diện FPT. Lấy khuôn mặt MC, tiêu đề và nút phát làm ba điểm nhìn chính. Dùng lề thoáng, đường phân cách 1px, ít bóng đổ. Tránh thanh bên quản trị, biểu đồ KPI và quá nhiều thẻ nền màu. Chỉ phủ gradient tối trên hình để đọc rõ chữ.

| Vai trò | A và C | B |
|---|---|---|
| Nền trang | A #FFFFFF, C #F3F7FB | #061226 |
| Chữ chính | #102340 | #FFFFFF |
| Chữ phụ | #54657B | #B0BFD4 |
| Đường kẻ | #DCE4ED | #25344A |
| Nền điều khiển | #EFF5FB | #172943 |
| Link và chủ đề | #0066B3 | #71BAFF |

Xanh FPT #0066B3 cho nút chính. Cam #F37021 cho nút phát trên hình, chữ VTV, gạch dưới tab đang chọn và vạch đầu mục. Xanh lá #0DB14B cho chấm trạng thái. Giữ màu nhãn nhỏ trên ảnh #FF8A40. Chấm xanh bên cạnh “Phóng viên AI” chỉ nhận diện người dẫn. Không gắn nhãn trực tiếp cho bản ghi.

## 2. Chữ và khoảng cách

Dùng Inter hỗ trợ tiếng Việt, dự phòng Arial, sans-serif. Hai tệp font thật là Regular 400 và Bold 700. Bản mẫu gọi weight 900 cho một số tiêu đề nhưng vẫn ánh xạ tới Bold. Khi dựng trong Figma hãy dùng Inter Bold. Tiêu đề có line-height 1.22 và tracking -3.5%. Chữ lớn trong khung phát dùng 1.05 và -4.5%. Nội dung thường dùng line-height 1.5.

| Thành phần | Laptop | Điện thoại |
|---|---:|---:|
| Wordmark AutoVTV | 27px | 22px |
| Tiêu đề trang A | 30px | 21px |
| Tiêu đề Tin nổi bật | 26px | 20px |
| Tiêu đề bài trong danh sách | 24px | 16px |
| Tóm tắt | 16px | 13px, tối đa 2 dòng |
| Nhãn chủ đề | 12px | 11px |
| Tiêu đề bài chi tiết | 32px | 24px |
| Nội dung bài chi tiết | 17px | 16px |

Dựng khung laptop 1366 × 940 và điện thoại 390 × 844 theo ảnh mẫu. Nội dung căn giữa, rộng min(92%, 1312px), mobile 91%. Header cao 76/60px. Logo FPT bên trái, vạch dọc, chữ AutoVTV. Tab đang chọn có gạch cam 3px. Nút và thumbnail bo 8px. Icon SVG nét 1.8, khung 21px. Bố cục đổi ở 980px và 650px. Từ 980px trở xuống ẩn nav, chuyển sang một cột. Từ 650px trở xuống khung phát sát hai mép, căn lại ảnh riêng theo mẫu.

## 3. Bố cục

### A · Bản tin và hàng đợi

Trên laptop đặt tiêu đề, ngày và nút Chỉ nghe cùng hàng. Bên dưới là grid 2.08fr và minmax(345px,1fr), cách 30px. Video 16:9 bo 14px. Hàng đợi bên phải gồm tiêu đề Tiếp theo, công tắc Tự động phát và 4 hàng có ảnh, thời lượng, chủ đề, tiêu đề. Danh sách bài dưới video có ảnh bên phải. Khung phát đặt chữ cách trái 5%, cách trên 34%, cỡ chữ bằng 5.7% chiều rộng khung.

Trên điện thoại đưa ngày xuống dưới tiêu đề. Video có tỉ lệ rộng/cao 1.65, ảnh căn 64% center. Chữ cách trên 26%, cỡ 6% chiều rộng khung. Hàng đợi vuốt ngang, mỗi mục rộng 45%, cách 14px, để lộ một phần mục kế tiếp.

### B · Phòng giao ban

Nền navy. Khung phát phủ toàn chiều rộng, tỉ lệ 2.65 trên laptop và 2.1 trên tablet. Ảnh cover căn center 29%. Chữ trắng nằm bên trái, cỡ 4.15% chiều rộng khung. Đặt ngày màu cam phía trên chữ lớn, nút phát cam phía dưới. Bốn video xếp ngang bên dưới, cách 20px.

Trên điện thoại dùng khung dọc rộng/cao 0.85. Ảnh cover căn 83% center để giữ khuôn mặt MC. Phủ gradient từ dưới lên, tiêu đề bắt đầu ở 49% chiều cao, cỡ 8.5% chiều rộng khung. Nút phát ở 74% chiều cao. Bốn video xếp thành danh sách dọc có ảnh bên trái.

### C · Chọn nhanh chủ đề

Nền xám xanh nhạt. Khối đầu trắng bo 18px, phần text bên trái 42%, hình MC bên phải 58%, khung hình rộng/cao 1.52. Tiêu đề co giãn 26–44px. Đặt Phát tin và Chỉ nghe cạnh nhau. Dưới đó là 4 nút chủ đề có số thứ tự và thời lượng.

Trên điện thoại đưa hình MC lên trước, tỉ lệ rộng/cao 1.28. Tiêu đề 25px, hai nút hành động ngang nhau. Chủ đề chia thành lưới 2 × 2. Chạm chủ đề để đổi nội dung, thời lượng và nhận định tương ứng.

### D · Đọc chi tiết

Toàn hàng tin có thể bấm. Laptop mở hộp thoại rộng tối đa 740px, cao tối đa 93dvh, nền phía sau tối. Điện thoại mở toàn màn hình. Ghim hàng quay lại và Nghe tin ở đầu. Bên dưới lần lượt hiển thị chủ đề, nguồn, ngày, tiêu đề, tóm tắt, ảnh có chú thích, nội dung, Góc nhìn cho FPT và liên kết nguồn. Phân biệt nhận định biên tập với sự kiện do nguồn công bố. Khi đóng, giữ vị trí cuộn.

## 4. Ảnh và tương tác

Dùng host.jpg cho khung phát. Nếu cần tạo lại, chọn nữ MC Việt Nam mặc blazer xanh cobalt, nhìn thẳng, ngồi ở khoảng 65% chiều ngang, hậu cảnh trường quay navy có địa cầu số bên trái và vệt sáng cam. Chừa chỗ cho chữ bên trái. Dùng lớp chữ HTML để giữ dấu tiếng Việt rõ nét. news.jpg gồm bốn ảnh trong lưới 2 × 2 theo thứ tự chip, robot, xe tự lái, máy chủ. Xem .art và .p1 đến .p4 trong CSS để cắt bằng background-position.

Thanh phát gồm phát/dừng, chuyển tin, âm lượng, tiến trình, thời gian, tốc độ, phụ đề và phóng to. Chỉ nghe ẩn hình và giữ điều khiển. Không tự bật tiếng khi vừa mở trang. Cho phép tắt tự chuyển tin. Khi hoàn thiện sản phẩm, mở rộng vùng chạm lên tối thiểu 44 × 44px, giữ nguyên kích thước icon, hỗ trợ bàn phím và kiểm tra độ tương phản của chữ trắng trên cam.

Mẫu minh họa dùng kỳ 19/01/2026 với bốn tin CES có đường dẫn gốc trong app.js. Giữ ngày này nếu dùng lại dữ liệu. Ảnh do AI tạo, thời lượng và video mô phỏng, giọng đọc tùy thiết bị. Logo FPT được dựng lại, thay bằng tệp thương hiệu chính thức khi đưa vào sử dụng.

## 5. Tiêu chí bàn giao

Xuất từng cặp laptop và điện thoại, kèm luồng đọc chi tiết. Kiểm tra thêm ở 320px và 1024px. Đảm bảo chữ không che mắt MC, nút phát không chồng tiêu đề, trang không tràn ngang và người dùng có thể quay lại từ bài đọc. Đối chiếu vị trí khuôn mặt, ngắt dòng tiêu đề, chiều cao khung phát và số tin nhìn thấy với ảnh tham chiếu trước khi bàn giao.
