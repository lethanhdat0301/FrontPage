# AutoVTV chạy tin thật và ảnh từ bài gốc

Ngày 26/12/2026. Người dùng duyệt bằng câu "Làm luôn" sau hai lượt đề xuất trong phiên làm việc.

## Mục đích

Trang `web/autovtv/` phát và hiển thị tin thật của tuần (W52 là tuần đầu) thay cho bốn tin CES mẫu, kèm ảnh lấy từ chính bài gốc. Mỗi lần dựng số mới thì AutoVTV tự có tin mới.

## Mục tiêu

- AutoVTV đọc thẳng `web/issue.js`. Kỳ mẫu CES vẫn mở được bằng `?ky=mau`.
- Mỗi tin có ảnh đại diện của một bài gốc, ghi rõ nguồn ảnh. Tin không có ảnh hoặc ảnh tải lỗi hiện ô chữ ghi số nguồn đưa tin.
- Lời đọc ghép bằng code từ tiêu đề và nội dung, thêm câu "Tin do N nguồn đưa".

## Ngoài phạm vi

- Không tải ảnh về, không commit ảnh của báo vào repo. Chỉ lưu đường dẫn.
- Không có thư mục ảnh đệm cho lúc mất mạng (làm sau nếu cần).
- Không dùng mô hình ngôn ngữ để viết lời đọc.
- Không đổi trang FPT Tech Pulse.

## Điều không được xảy ra

- Thêm lại nhận định hay đề xuất cho FPT (góp ý 25/12): khối "Góc nhìn cho FPT" không xuất hiện với tin thật.
- Ảnh của tin này gắn vào tin khác, hoặc ảnh mẫu (chip NVIDIA, robot) gắn vào tin thật.
- Bước dựng trang cần mạng.

## Các cách đã cân nhắc

1. **Ô chữ thay ảnh cho mọi tin.** Nhanh, nhưng trang mất phần hình.
2. **Sáu ảnh AI theo lĩnh vực.** Giống ảnh tham chiếu, nhưng ảnh không đúng từng tin và phải tạo bằng dịch vụ ngoài.
3. **Ảnh đại diện (`og:image`) của bài gốc, chỉ lưu đường dẫn.** Đã chọn: ảnh đúng nội dung, không chép ảnh có bản quyền vào repo. Ô chữ ở cách 1 là phương án dự phòng cho từng tin.

## Thiết kế

- **Bước lấy ảnh** `python collector/images.py --week <tuần>`: dựng danh sách tin như bước `build`, với mỗi tin mở lần lượt tối đa bốn bài gốc, lấy `og:image` (hoặc `twitter:image`) đầu tiên dùng được. Bỏ ảnh SVG, ICO, ảnh có tên như logo hay placeholder, ảnh khai bề rộng dưới 300px, và các trang trong `agents/unreadable_sites.json`. Ghi `data/images/week-<tuần>.json`: mã tin, đường dẫn ảnh (https), tên nguồn, đường dẫn bài.
- **Bước dựng trang** đọc file ảnh nếu có và thêm `image: {url, source}` vào tin trong `web/issue.js`. Không có file thì trang vẫn dựng như cũ.
- **AutoVTV:** `web/autovtv/from-issue.js` mới (bộ chuyển) đổi `window.FRONT_PAGE` thành dạng dữ liệu của trang. Kỳ mẫu chuyển thành `window.AUTOVTV_SAMPLE`.
  - Hàng đợi phát cả kỳ theo thứ tự số nguồn. Mẫu A cuộn trong cột bên phải, mẫu B vuốt ngang.
  - Mẫu C: mỗi nút là một lĩnh vực, ghi số tin và tổng thời lượng; bấm thì phát tin nhiều nguồn nhất của lĩnh vực.
  - Màn hình đọc: lĩnh vực, số nguồn, tiêu đề, câu mở đầu, ảnh kèm "Ảnh: <nguồn>", nội dung, con số nổi bật kèm ý nghĩa, danh sách bài gốc.
  - Ảnh tải với `referrerpolicy="no-referrer"`; lỗi thì gỡ ảnh và để lộ ô chữ.

## Kiểm thử

- Test đơn vị cho việc đọc thẻ ảnh, chọn bài, bỏ ảnh không dùng được, và việc ghép ảnh vào tin khi dựng trang.
- Chạy thật cho W52, đếm số tin có ảnh.
- Mở trang ở 1366, 1024, 390, 320px cho ba mẫu và màn hình đọc; kiểm tra không tràn ngang, ảnh lỗi thì hiện ô chữ, `?ky=mau` vẫn như cũ.
