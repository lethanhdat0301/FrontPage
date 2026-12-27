# FPT Tech Pulse

Front Page công nghệ cho giao ban tập đoàn sáng thứ 2. Gồm phần thu thập tin từ 30 nguồn ưu tiên, ba agent làm bản nháp có kiểm chứng, và trang web.

## Trang bản tin

Trang web nằm ở `web/`, không cần cài đặt hay build. Chạy thử:

```powershell
python -m http.server 5173 --directory web
```

Rồi mở `http://localhost:5173`. Trang có ba tab (Bản tin, Tín hiệu, Con số) và tự co giãn từ laptop xuống điện thoại.

Nội dung trang nằm trong `web/issue.js`. File này được dựng từ tin đã thu thập, đừng sửa tay.

### AutoVTV: bản tin có người dẫn

`http://localhost:5173/autovtv/` là bản tin phát thanh của cùng số bản tin đó: trình phát có phóng viên ảo đọc từng tin, ba mẫu giao diện (thêm `#A`, `#B` hoặc `#C` vào địa chỉ) và màn hình đọc chi tiết. Trang đọc thẳng `web/issue.js` qua `web/autovtv/from-issue.js`, nên dựng số mới là AutoVTV có tin mới.

- Tin phát theo thứ tự số nguồn. Lời đọc ghép từ tiêu đề và phần "chuyện gì", thêm câu "Tin do N nguồn đưa"; không có nhận định hay đề xuất.
- Mẫu C chia theo lĩnh vực: bấm một lĩnh vực thì phát tin nhiều nguồn nhất của lĩnh vực đó.
- Mỗi tin dùng ảnh của bài gốc, kèm dòng "Ảnh: <nguồn>" (xem bước lấy ảnh bên dưới). Tin không có ảnh, hoặc ảnh không tải được, hiện ô chữ ghi số nguồn.
- Kỳ mẫu CES của bản thiết kế vẫn xem được ở `/autovtv/?ky=mau`.

### Tạo video bản tin

```powershell
video\run.bat
```

Linux, macOS: `bash video/run.sh`. Lệnh này thay cho `python -m http.server`: mở cả bản tin và trang thiết lập video ở `http://localhost:5173/video/`. Cần Python 3.10 trở lên, Node.js, và Chrome hoặc Edge; lần đầu tự cài thư viện và tải model giọng đọc. Máy chủ chỉ nghe trên máy đang chạy.

Trên trang: chọn tin, sửa lời đọc, chọn giọng và hình, rồi **Đọc thử giọng**, **Xem trước hình** và **Dựng video**.

Có `web/issue-ngay.js` thì trang mở bản tin ngày trước, chọn sẵn mọi tin; nút "Tuần ..." chuyển sang bản tin tuần. File này nhập tay: tin, nguồn, ảnh và lời đọc (`opening`, `lines`, `closing`) lấy từ https://pulse.omelet.tech/#ban-tin. Xóa file thì trang chỉ còn bản tin tuần.

Bản tin tuần lấy từ `web/issue-tuan.js` và chọn sẵn mọi tin. Dữ liệu tin chép từ `https://pulse.omelet.tech/w/<năm>-w<tuần>/issue.js`, thêm lời đọc rút gọn (`opening`, `lines`, `closing`) vì đọc nguyên văn thì quá dài; câu đầu của mỗi tin là tiêu đề. Không có file này, hoặc `web/issue.js` là tuần mới hơn, thì trang dùng `web/issue.js` và chọn sẵn 3 tin nhiều nguồn nhất.

Có hai kiểu video:

- **Bản tin thời sự** (`video/mc/assets/thoi-su.js`): cảnh mở đầu có số tuần và ngày, rồi người dẫn trong trường quay. Người dẫn đọc đủ tóm tắt; trên hình chỉ có tiêu đề, ảnh bài báo và chữ chạy gồm mọi tin trong tuần. Sang tin mới, ảnh phủ kín màn hình trong lúc đọc tiêu đề rồi thu về khung bên trái; tin không có ảnh thì chữ mờ dần sang tin mới. InfiniteTalk trên server GPU tạo khẩu hình và nét mặt theo giọng đọc. Ảnh người dẫn đầu tiên ngồi sẵn trong trường quay nên chỉ vùng quanh người được tạo rồi ghép lại đúng chỗ; ảnh khác thì máy này tách nền. Ảnh có sẵn là nhân vật do AI tạo; chỉ thêm ảnh nhân vật AI hoặc người đã đồng ý.
- **Hoạt hình** (`canh.js`, `bang.js`): người dẫn và bảng số liệu vẽ bằng code, không cần GPU.

Giọng đọc dùng VieNeu, chạy miễn phí trên máy. Mặc định là Trúc Ly (nữ, miền Bắc).

#### Nối với server GPU

1. Server cần Linux x86_64, GPU NVIDIA từ 40 GB, khoảng 120 GB đĩa và 120 GB RAM trống cho mỗi GPU đang chạy (ước tính).
2. Chọn một trong hai cách nối. Có SSH thì làm tiếp bước 3; không có thì xem "Không SSH được" bên dưới.
   Với SSH, máy này phải vào server được bằng khóa, không hỏi mật khẩu.
3. Chép `video/.env.example` thành `video/.env`, điền `GPU_HOST`. Đã có sẵn model thì điền thêm `GPU_MODELS_DIR`.
4. Kiểm tra: `video\.venv\Scripts\python video\mc\gpu_tu_xa.py kiem-tra`

**Không SSH được, chỉ dùng GitHub:**

1. Trên máy này, đặt `GPU_GIT=origin` trong `video/.env`, rồi bấm Dựng video. Máy tự đẩy ảnh và giọng đọc lên nhánh tạm `gpu-viec-...` rồi chờ.
2. Trên server, trong bản clone của dự án, chạy trong `tmux` để không bị tắt khi mất kết nối:

   ```bash
   git pull
   python3 video/gpu/nhan_viec.py --kiem-tra      # xem GPU, RAM, đĩa và quyền đẩy; không cài gì
   python3 video/gpu/nhan_viec.py --gpu 3 2 --cho # làm việc đang có rồi chờ việc mới
   ```

3. Server đẩy hình lên `gpu-xong-...`; máy này tự lấy về, ghép video và xóa nhánh tạm.

Thêm `--chung` để chạy chung GPU đang bận. Repo công khai thì ai cũng xem được ảnh và giọng trong lúc chờ, nên chỉ dùng ảnh nhân vật AI, hoặc đặt `GPU_GIT` (và `--kho` trên server) là địa chỉ một repo riêng tư.

Lần đầu server tự cài môi trường và tải khoảng 93 GB model vào `GPU_DIR`. Mặc định chỉ dùng GPU không có tiến trình nào, chưa có thì chờ. Đặt `GPU_SHARE=1` để chạy chung trên GPU còn trống từ 45 GB VRAM, có trần bộ nhớ. Mất kết nối thì server vẫn làm; bấm dựng lại với đúng thiết lập cũ để theo dõi tiếp. Nút Dừng dừng cả việc trên server. Hình lấy về được giữ lại, nên dựng lại cùng video không tốn GPU lần nữa.

- Khi không có `issue-tuan.js`, lời đọc gốc giống AutoVTV, nhưng bỏ câu "Tin do N nguồn đưa": đọc tiêu đề, đọc tóm tắt rồi sang tin tiếp theo. Tiêu đề, con số, ảnh và số nguồn trên hình lấy từ file bản tin; sửa lời đọc không làm đổi hình.
- Từ tiếng Anh cứ để nguyên, VieNeu tự đọc giọng Anh; đừng phiên âm kiểu "an thờ rốp pích". Từ viết tắt và từ đọc sai thì thêm vào `video/phat-am.json`, sửa được ngay trên trang: chữ hoa cách nhau (`ASML = A S M L`) là đánh vần kiểu Anh. Một chỗ cụ thể thì viết `{chữ hiện|cách đọc}` trong lời đọc.
- Whisper nghe lại giọng và ghi các chỗ nghi đọc sai vào Nhật ký. Whisper cũng hay nghe nhầm, nên hãy tự nghe lại.
- Mọi video đều có nhãn "Nội dung tạo bởi AI". Video nằm trong `video/output/`, không đưa lên git.
- Test: `video\.venv\Scripts\python -m unittest discover video`.

### Tin nóng xếp theo số nguồn

Tin nóng là tin được nhiều nguồn cùng đưa. Điểm của một tin là số tổ chức khác nhau, trong các nguồn đang thu thập, đã đưa tin đó; nhiều chuyên mục của cùng một tổ chức (ví dụ các mục của arXiv) tính là một nguồn. Hạng uy tín A đến E không cộng vào điểm, chỉ dùng để xếp các cụm bằng điểm trong danh sách gợi ý. Cả ba nơi dùng chung một cách đếm (`source_count` trong `collector/build_issue.py`):

- Danh sách gợi ý (`shortlist`) xếp cụm tin theo số nguồn.
- Agent xếp sự kiện theo số nguồn trước khi chọn và viết, rồi xếp bản nháp theo số nguồn.
- Bước `build` xếp lại các tin trên trang theo số nguồn. Tin nhiều nguồn nhất là tin chính; bằng nhau thì giữ thứ tự trong bản biên tập. Trường `lead` trong bản biên tập không còn tác dụng.

Bài tìm thêm trên web không được đếm, vì bước đó chỉ chạy cho sự kiện có một nơi đưa nên đếm vào sẽ không công bằng giữa các sự kiện.

Trang chỉ đưa tin: không có mức ưu tiên ("Hành động ngay", "Theo dõi sát", "Quan sát"), không có phần nhận định "Vì sao quan trọng" và không có phần đề xuất "FPT nên làm gì". Màu trên trang chỉ nói thứ hạng theo số nguồn: tin nóng nhất, ba tin nóng tiếp theo, các tin còn lại. Bản biên tập cũ còn `priorities`, `priority`, `why`, `todo` vẫn dựng được, các trường đó bị bỏ qua.

### Làm số bản tin hàng tuần

1. Thu thập tin: `python collector/collect.py` (xem mục dưới).
2. Xem gợi ý: `python collector/build_issue.py shortlist` ghi ra `data/shortlist/week-<tuần>.json` các cụm tin xếp theo số nguồn cùng đưa, paper được bình chọn nhiều và lỗ hổng đang bị khai thác.
3. Viết bản biên tập `data/editorial/week-<tuần>.json`: chọn tin, xếp lĩnh vực, viết "chuyện gì". Mỗi tin ghi mã mọi bài gốc về sự kiện đó trong `items`, vì số nguồn được đếm từ danh sách này. Lấy file của tuần trước làm mẫu.
4. Lấy ảnh (không bắt buộc, cần mạng): `python collector/images.py`. Với mỗi tin trong bản biên tập, script mở lần lượt tối đa bốn bài gốc và lấy ảnh đại diện mà trang báo khai trong thẻ `og:image`, rồi ghi `data/images/week-<tuần>.json`. File chỉ chứa đường dẫn ảnh và tên nguồn: ảnh thuộc về tòa soạn nên không tải về và không đưa vào repo, trang web tải ảnh thẳng từ báo. Sửa `items` của bản biên tập thì chạy lại bước này.
5. Dựng trang: `python collector/build_issue.py build`. Bước này lấy số nguồn, tên nguồn và link bài từ tin gốc, gắn ảnh nếu đã có file ảnh, xếp tin theo số nguồn rồi ghi ra `web/issue.js`. Nếu bản biên tập sai (mã bài không có, thiếu chữ, con số quá dài), lệnh báo hết các lỗi và không ghi file.

Thêm `--week 2026-W52` vào bước 2, 4 và 5 để làm cho tuần khác tuần hiện tại.

Hai script trong `collector/` chỉ gợi ý và kiểm tra, không tự viết. Muốn có bản nháp viết sẵn cho bước 3 thì dùng ba agent ở mục dưới. Dù cách nào, người biên tập vẫn là người quyết định bản cuối.

## Làm bản nháp bằng agent

Ba agent trong `agents/` đọc tin đã thu thập, kiểm chứng rồi viết bản nháp:

| Agent | Việc làm | Kết quả |
| --- | --- | --- |
| Crawl | Chọn khoảng 50 sự kiện đáng chú ý, tìm thêm nguồn ở các trang tin cậy cho tin chỉ có một nơi đưa, lấy toàn văn | `data/evidence/week-<tuần>.json` |
| Verify | Rút từng khẳng định kèm câu trích. Code dò lại câu trích trong bài gốc, đếm nguồn độc lập và gắn nhãn | `data/verification/week-<tuần>.json` |
| Tổng hợp | Viết 10 đến 12 tin, lấy sự kiện nhiều nguồn đưa trước. Code kiểm lại từng câu và từng con số, rồi xếp tin theo số nguồn | `data/editorial/week-<tuần>.draft.json` và `data/review/week-<tuần>.md` |

Cài một lần:

```powershell
python -m pip install -r requirements.txt
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Mỗi tuần:

1. Thu thập tin: `python collector/collect.py`.
2. Chạy ba agent: `python agents/run_week.py all --week 2026-W52`.
3. Đọc báo cáo `data/review/week-<tuần>.md`. Mỗi câu của bản nháp nằm cạnh câu trích và link bài gốc.
4. Sửa bản nháp, rồi lưu thành `data/editorial/week-<tuần>.json`.
5. Dựng trang: `python collector/build_issue.py build --week 2026-W52`.

Không ghi `--week` thì máy lấy tuần hiện tại. Sáng thứ 2 đã sang tuần mới, nên lúc đó phải ghi rõ tuần vừa qua.

Các agent không bao giờ ghi vào bản biên tập chính thức hay trang web. Nếu bản nháp cũ đã được sửa tay, lần chạy sau giữ nó lại dưới tên `week-<tuần>.draft.<giờ>.json`.

| Lệnh | Tác dụng |
| --- | --- |
| `python agents/run_week.py crawl` (hoặc `verify`, `summarize`) | Chạy riêng một agent |
| `... --add <mã tin> <mã tin>` | Thêm tay tin trong `data/raw` vào danh sách cần kiểm chứng |
| `... --limit 30` | Giảm số sự kiện để chạy rẻ hơn. Máy giữ các sự kiện nhiều nguồn đưa nhất, chia đều cho các lĩnh vực |
| `... --budget-usd 10` | Đổi trần chi phí. Mặc định 20 USD |
| `... --replay` | Phát lại lần chạy trọn gần nhất từ bản lưu, không cần mạng hay key |
| `... --force` | Hỏi Claude và tải trang lại từ đầu |
| `python agents/run_week.py relabel` | Gắn nhãn lại kết quả kiểm chứng đã lưu bằng code hiện tại. Không gọi Claude |
| `python agents/evaluate.py` | In bảng điểm của tuần từ các file đã lưu. Không gọi Claude |
| `python -m unittest discover agents` | Chạy test, không cần mạng hay key |

### Nhãn kiểm chứng

| Nhãn | Nghĩa |
| --- | --- |
| Đã xác minh | Có câu trích từ ít nhất hai tổ chức độc lập, hoặc từ một nguồn hạng A |
| Một nguồn | Chỉ một tổ chức tự xác nhận |
| Theo công bố | Chỉ có lời của chính bên liên quan, do họ tự đăng hoặc được báo thuật lại. Bản nháp phải ghi rõ "theo ..." |
| Mâu thuẫn | Các nguồn nói trái nhau, không đưa vào bản nháp |
| Không có nguồn | Câu trích hoặc con số không khớp bài gốc, hoặc chỉ có trên trang ngoài danh sách tin cậy. Không đưa vào bản nháp |

Bài dẫn lại nhau, bài cùng tổ chức, và cùng một paper trên arXiv với Hugging Face chỉ tính là một nguồn. Nhiều báo cùng thuật lại lời một công ty thì vẫn là lời của công ty đó, không phải nhiều nguồn. Bước tìm thêm trên web chỉ nhận bài ở các trang trong `agents/trusted_publishers.json`; muốn thêm bớt trang thì sửa file đó, prompt tự dùng theo. Ba file danh sách theo bảng "Nguồn tin theo lab" của QACI:

| File | Gồm | Bài ở đây được dùng thế nào |
| --- | --- | --- |
| `agents/trusted_publishers.json` | Hạng A, B, C: báo, cơ quan nhà nước, tạp chí bình duyệt | Tính là một nguồn độc lập |
| `agents/official_sources.json` | Hạng D: trang của hãng, hiệp hội, quỹ đầu tư, công ty tư vấn, kho paper | Lấy công bố gốc để trích nguyên văn, luôn ghi "Theo công bố", không bao giờ tính là nguồn độc lập |
| `agents/community_sources.json` | Hạng E: bản tin, blog cá nhân, cộng đồng, bảng xếp hạng | Như hạng D, và báo cáo duyệt ghi thêm "nguồn hạng E, chỉ nên dùng để phát hiện tin" cạnh câu trích |

`agents/unreadable_sites.json` ghi các trang tin cậy mà chương trình không mở được (Bloomberg trả lỗi 403, VietnamPlus trả trang báo lỗi). Bước tìm thêm nguồn không lấy bài ở đó, vì bài không mở được thì không trích được câu nào. Bài do bộ thu thập lấy về từ các trang này vẫn được tính.

Mỗi sự kiện lấy tối đa một bài hạng D và một bài hạng E, xếp sau các bài của báo. Một mục trong danh sách có thể ghi kèm đường dẫn, ví dụ `github.com/trending`: khi đó chỉ phần đó của trang được nhận.

**Con số chỉ được trích, không được tính.** Bài viết "tăng 3,000%" thì bản nháp viết "tăng 3.000%", không viết "31 lần". Tin nào có số không nằm trong câu trích, kể cả số viết bằng chữ, được trả lại cho Claude sửa một lần. Vẫn sai thì tin đó nằm ở mục "Cần người sửa" của báo cáo.

Ngày tháng và số trong tên sản phẩm cũng được dò như con số. Chữ số dính liền trong tên như "W3C", "5G" thì không. Câu trích tiếng Nhật, tiếng Trung được đọc theo cách viết của chúng: "約6万件" là khoảng 60.000, "10月" là tháng 10.

Code chỉ biết câu trích có thật và con số có khớp. Câu tiếng Việt có nói đúng ý câu trích không thì người duyệt phải đọc. Bản nháp không có câu nhận định nào: mọi câu đều phải dẫn khẳng định có câu trích. Máy cũng không xếp mức ưu tiên và không được cho biết gì về FPT; thứ tự tin do số nguồn quyết định. Việc duy nhất máy tự chọn là xếp tin vào lĩnh vực nào.

Mỗi trường có giới hạn độ dài, ghi ở `LIMITS` trong `agents/summarize.py`. Tin dài quá được trả lại cho Claude viết gọn một lần. Vẫn dài thì tin ở lại bản nháp và báo cáo có cảnh báo để người duyệt cắt.

### Chấm điểm sau khi sửa prompt hoặc code

`agents/evaluate.py` đếm từ các file đã lưu: tin bị báo thiếu số, câu trích không khớp, bài tìm thêm dùng được, số tin mỗi lĩnh vực, sự kiện nhiều nguồn hơn mà bị bỏ khỏi bản nháp, tin của bản viết tay có trong bản nháp, chi phí từng bước. Cách dùng:

```powershell
python agents/evaluate.py --week 2026-W52 --save data/review/week-2026-W52.scores-truoc.json
```

Sửa prompt, chạy lại tuần đó, rồi so:

```powershell
python agents/evaluate.py --week 2026-W52 --against data/review/week-2026-W52.scores-truoc.json
```

Sửa prompt của bước nào thì lần chạy sau trả tiền lại cho bước đó. Chỉ sửa code kiểm tra (đọc số, dò câu trích, đếm nguồn) thì chạy `relabel` rồi `summarize`, chỉ tốn tiền viết lại bản nháp.

### Chi phí, demo và hẹn giờ

- **Chi phí:** hai lần chạy thật tuần 2026-W52 hết 13,07 và 14,10 USD. Lần sau: chọn tin 1,02; tìm thêm nguồn 7,17; kiểm chứng 4,53; viết 1,38. Bước tìm thêm nguồn tốn nhất mà chỉ mang về 9 bài. Chạm trần thì dừng và giữ phần đã xong, chạy lại sẽ làm tiếp và không trả tiền lại cho phần cũ.
- **Demo không cần mạng:** sau một lần chạy thật ra được bản nháp, `python agents/run_week.py all --replay` phát lại lần đó từ `data/recording/` và `data/llm-cache/`. Bước chọn tin và tải trang lấy từ bản ghi, bước kiểm chứng và viết bài chạy lại bằng câu trả lời đã lưu. Sau khi sửa prompt hoặc chạy `--force`, hãy chạy trọn `all` một lần rồi mới demo.
- **Hẹn giờ:** dùng Task Scheduler của Windows chạy `collect.py` mỗi ngày và `run_week.py all` tối chủ nhật, để sáng thứ 2 còn thời gian duyệt.
- **Nguồn không lấy được toàn văn** (thử ngày 24/12/2026): BBC, New York Times, PRX Quantum và Nature. Các bài này được kiểm bằng tiêu đề và tóm tắt trong feed. Danh sách từng tuần có trong báo cáo duyệt.

## Thu thập tin

Cần Python 3.10 trở lên. Riêng phần thu thập không cần cài thêm thư viện.

```powershell
python collector/collect.py
```

Kết quả nằm ở `data/raw/week-<năm>-W<tuần>.json`. Tuần tính từ thứ 2 đến chủ nhật theo giờ Việt Nam.

- **Nên chạy mỗi ngày một lần.** Feed của arXiv chỉ chứa paper của ngày hôm đó, nên chạy thưa hơn sẽ sót paper. Tin mới được gộp vào file của tuần, không tạo tin trùng.
- **Một nguồn lỗi không làm dừng các nguồn khác.** Bảng in ra cuối lần chạy cho biết nguồn nào lỗi; tin đã lấy trước đó vẫn được giữ.

Tùy chọn:

| Lệnh | Tác dụng |
| --- | --- |
| `python collector/collect.py --week 2026-W51` | Lấy cho một tuần khác (chỉ lấy được tin mà feed còn giữ) |
| `python collector/collect.py --only arxiv` | Chỉ chạy các nguồn có tên chứa "arxiv", để thử một nguồn |
| `python -m unittest discover collector` | Chạy test, không cần mạng |

## Cấu trúc một tin

| Trường | Ý nghĩa |
| --- | --- |
| `id` | Mã tin, tính từ link |
| `title`, `summary` | Tiêu đề và tóm tắt gốc của nguồn, đã bỏ HTML; tóm tắt tối đa 600 ký tự |
| `source_url` | Link bài gốc |
| `published_date` | Ngày đăng, giờ Việt Nam |
| `source`, `group`, `org`, `rank` | Tên nguồn, nhóm (lab), tổ chức đứng sau, hạng uy tín A–E |
| `collected_at` | Thời điểm script lấy tin |
| `extra` | Thông tin riêng của nguồn: lượt vote (Hugging Face), hãng và sản phẩm (CISA KEV) |

## Thêm hoặc bớt nguồn

Sửa `collector/sources.json`. Mỗi nguồn cần `name`, `group`, `org`, `rank`, `url` và `type`:

- `feed`: RSS, Atom hoặc RDF (gồm cả API của arXiv)
- `hf_papers`: API Daily Papers của Hugging Face
- `cisa_kev`: danh sách lỗ hổng đang bị khai thác của CISA

## Hạn chế đã biết

- **Các feed của nature.com không dùng được:** trang chặn truy cập tự động (lần tải đầu được, các lần sau trả về trang kiểm tra trình duyệt). Vì vậy Nature – Quantum information đã được thay bằng PRX Quantum và Quantum Journal, hai tạp chí quantum có bình duyệt.
- **Ảnh tin cần mạng lúc trình chiếu:** AutoVTV tải ảnh thẳng từ trang báo. Mất mạng, hoặc báo chặn (CNBC từ chối một số trình duyệt nhúng, Chrome thường thì tải được), thì tin đó hiện ô chữ ghi số nguồn. Các trang trong `agents/unreadable_sites.json` không lấy được ảnh.
- `collect.py` chỉ thu thập. Gộp tin trùng giữa các báo và chấm điểm chỉ có ở mức gợi ý (`build_issue.py shortlist`, so tiêu đề nên còn sót); phần "So what" do người biên tập viết, hoặc sửa từ bản nháp của agent.
