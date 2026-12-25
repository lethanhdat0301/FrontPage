# Thiết kế: 3 agent crawl → verify → tổng hợp cho FPT Tech Pulse

Ngày: 24/12/2026. Trạng thái: đã duyệt 24/12/2026. Kế hoạch: `docs/superpowers/plans/2026-12-24-agent-pipeline.md`.

## 1. Mục đích và lý do

FPT Tech Pulse là Front Page công nghệ trình giao ban tập đoàn sáng thứ 2. Hiện tại:

- `collector/collect.py` lấy khoảng 1.000 tin/tuần từ 25 nguồn (RSS, API), chỉ giữ tiêu đề + tóm tắt 600 ký tự của feed.
- `collector/build_issue.py shortlist` gợi ý các cụm tin (gom theo tiêu đề, chấm theo số nguồn × hạng uy tín A–E), paper nhiều vote, lỗ hổng CISA KEV.
- Người biên tập QACI **viết tay** `data/editorial/week-<tuần>.json`: chọn 10–12 tin, xếp lĩnh vực, mức ưu tiên, viết "chuyện gì / vì sao quan trọng / FPT nên làm gì", con số nổi bật.
- `build_issue.py build` kiểm tra bản biên tập và ghi `web/issue.js`.

Bước viết tay tốn công nhất và không có kiểm chứng ngoài trí nhớ người viết. Mục tiêu: thêm 3 agent dùng Claude để **máy làm bản nháp đã kiểm chứng, người chỉ đọc và duyệt**. Với hackathon QACI, điểm khác biệt cần thấy được là: *AI có kiểm chứng, không bịa tin*.

## 2. Mục tiêu, ngoài phạm vi, điều không được xảy ra

**Mục tiêu**
- Một lệnh chạy cả tuần: crawl toàn văn → verify → tổng hợp ra bản nháp đúng khuôn `data/editorial`.
- Kiểm chứng hai lớp (người dùng đã chọn cả hai):
  1. **Chéo nguồn:** đếm số tổ chức độc lập cùng đưa sự kiện.
  2. **Từng câu:** mọi khẳng định/con số trong bản nháp phải trỏ tới một câu trích nguyên văn trong bài gốc.
- Báo cáo kiểm chứng dễ đọc để QACI duyệt nhanh.
- Chạy lại được từng bước, không làm lại phần đã xong.

**Ngoài phạm vi (bản đầu)**
- Không sửa giao diện web. Dữ liệu kiểm chứng được lưu kèm từng tin để sau này web có thể hiện nhãn "Đã xác minh / Một nguồn", nhưng chưa hiển thị.
- Không tự hẹn giờ chạy (Task Scheduler) — chỉ ghi hướng dẫn trong README.
- Không thay `collect.py`; nó vẫn là nguồn tin chính, chạy hằng ngày như cũ.

**Không được xảy ra (dù code "chạy được")**
- Một con số hoặc khẳng định lên trang mà không có câu trích nguồn khớp nguyên văn.
- Bản nháp tự ghi đè `data/editorial/week-<tuần>.json` hoặc `web/issue.js` khi người chưa duyệt.
- Chi phí một tuần vượt trần mà không báo.
- Làm hỏng luồng thủ công hiện có (`collect` → `shortlist` → viết tay → `build`).

## 3. Ràng buộc

- Python 3.10+ như dự án. Thêm đúng một thư viện: `anthropic` (ghi trong `requirements.txt`). `collector/` vẫn chỉ dùng thư viện chuẩn.
- Model: `claude-opus-5-6` cho cả ba agent (model này yêu cầu tổ chức lưu dữ liệu 30 ngày; tin là tin công khai nên chấp nhận được). Bật fallback phía server khi gặp `refusal`.
- Đăng nhập: `ant auth login` hoặc biến `ANTHROPIC_API_KEY`. Máy hiện chưa có cả hai.
- Nội dung trang và bài lấy về là **dữ liệu không tin cậy** (có thể chứa câu "lệnh" chèn vào). Agent không có công cụ nào hành động ra ngoài; chỉ đọc và trả JSON.
- Văn phong bản nháp: tiếng Việt, câu ngắn, theo mẫu `data/editorial/week-2026-W52.json`.
- Test chạy không cần mạng và không gọi API thật (như `test_collect.py`).

## 4. Các cách đã cân nhắc

| Cách | Mô tả | Được | Mất |
|---|---|---|---|
| **A. Pipeline Python + Claude API** *(đã chọn)* | Thư mục `agents/`, mỗi agent là một bước có prompt, công cụ, schema JSON riêng; code giữ thứ tự. | Hợp code hiện có, dữ liệu ở local, dễ debug và demo, ước ~10–15 USD/tuần. | Tự hẹn giờ; thêm phụ thuộc `anthropic`. |
| B. Managed Agents | Anthropic lưu và chạy 3 agent, có lịch tự chạy. | Không cần máy bật; có giao diện xem phiên. | Beta, tính thêm thời gian chạy, phải đồng bộ kết quả về repo, setup lâu. |
| C. Subagent Claude Code | Khai báo trong `.claude/agents/`, chạy bằng Claude Code. | Dựng nhanh nhất. | Phụ thuộc Claude Code, kết quả kém ổn định giữa các lần — không hợp làm bản tin đều đặn. |

Chọn A vì ba bước luôn theo thứ tự cố định và dữ liệu đã nằm trong repo. Prompt giữ được nếu sau này chuyển sang B.

## 5. Thiết kế

### 5.1 Luồng dữ liệu

```
collect.py (hằng ngày) ─► data/raw/week-W.json
                                  │
agents/run_week.py crawl     ─► data/evidence/week-W.json      (toàn văn + nguồn tìm thêm)
agents/run_week.py verify    ─► data/verification/week-W.json  (khẳng định + trích dẫn + nhãn)
agents/run_week.py summarize ─► data/editorial/week-W.draft.json + data/review/week-W.md
                                  │
QACI đọc data/review/week-W.md, sửa và lưu thành data/editorial/week-W.json
build_issue.py build         ─► web/issue.js   (không đổi)
```

`run_week.py all` chạy cả ba bước. Mọi lệnh nhận `--week 2026-W52` như các script hiện có.

### 5.2 Ứng viên (đầu vào chung) — bước sàng lọc của agent Crawl

Shortlist hiện tại **không** đủ làm đầu vào: với W52, 54/60 cụm chỉ có 1 nguồn, điểm gần như hoà nhau (thiên về báo Việt hạng B), và 70/94 mã tin mà người biên tập thực sự chọn không có trong shortlist. Vì vậy agent Crawl mở đầu bằng **sàng lọc bằng Claude** trên toàn bộ ~1.000 tin của tuần (chỉ tiêu đề + tóm tắt feed + nguồn + hạng, khoảng 150–200k token, ~1 USD):
- Đầu vào gồm cả các cụm từ `cluster_news()` để model biết tin nào nhiều nguồn cùng đưa.
- Đầu ra: **40–50 ứng viên**, mỗi ứng viên là một nhóm mã tin cùng sự kiện (model được gộp các tin mà thuật toán so tiêu đề bỏ sót), kèm lĩnh vực dự kiến và một dòng lý do. Có hạn ngạch tối thiểu mỗi lĩnh vực (mặc định 4) để không lĩnh vực nào trắng.
- Luôn kèm **10 paper** nhiều vote nhất và **mọi lỗ hổng CISA KEV** trong tuần (không qua sàng lọc).
- QACI thêm ứng viên tay được: `--add <mã tin>[,<mã tin>...]`.

Mỗi ứng viên có mã ổn định = mã tin nhỏ nhất trong nhóm. Agent Crawl gọi LLM ở hai chỗ: sàng lọc này và tìm thêm nguồn (5.3); phần còn lại là code.

### 5.3 Agent 1 — Crawl

Việc phần lớn là code, không cần LLM:
- **Lấy toàn văn** từng bài trong ứng viên bằng `urllib` + trích văn bản bằng `html.parser` (bỏ script/style/nav, giữ đoạn văn). Cắt tối đa 20.000 ký tự/bài. Lỗi hoặc bị chặn → ghi `fulltext_status: "failed"` và lý do; bước sau dùng tóm tắt feed.
- **Paper:** tải trang abstract trên arXiv, vì tóm tắt trong tin thô bị cắt ở 600 ký tự; không tải PDF. *(Sửa khi lập kế hoạch.)*
- **KEV:** dữ liệu CISA là nguồn gốc hạng A; không cần lấy thêm.
- **Tìm thêm nguồn (phần agent):** với cụm tin chỉ có 1 tổ chức đưa tin, gọi Claude với công cụ tìm kiếm web (server tool `web_search`) để tìm tối đa 3 bài của tổ chức *khác* về cùng sự kiện, trong 10 ngày quanh tuần đó. Trả về JSON `{url, publisher, title, published_date}`; code lấy toàn văn các bài này như trên.
- Cache theo URL trong file evidence: chạy lại không tải lại bài đã có (trừ `--force`).

Đầu ra mỗi ứng viên: danh sách tài liệu `{doc_id, item_id|null, url, source, org, rank, found_by: "collector"|"search", fulltext, fulltext_status}`. Bài tìm thêm có `rank: "?"`; nó chỉ được tính vào số tổ chức độc lập khi tên miền nằm trong `agents/trusted_publishers.json` (danh sách báo, hãng tin do QACI sửa được). Bài ngoài danh sách chỉ để tham khảo.

### 5.4 Agent 2 — Verify

Một lời gọi Claude cho mỗi ứng viên (có thể chạy song song vài luồng), đầu vào là toàn bộ tài liệu của ứng viên, đầu ra là JSON theo schema (structured outputs):

```json
{
  "candidate": "c5dd11cfe3088a4f",
  "event": "Một câu: chuyện gì đã xảy ra",
  "claims": [
    {
      "id": "c1",
      "text": "Cloudflare ghi nhận cuộc gọi ứng cứu tăng 3.000% trong tháng 12",
      "kind": "số liệu | sự kiện | phát ngôn | dự báo",
      "evidence": [{"doc_id": "d1", "quote": "câu nguyên văn trong bài", "self_reported": false, "citing": null}],
      "conflicts": [{"doc_id": "d3", "quote": "...", "note": "báo 2.800%"}]
    }
  ],
  "sponsored": false,
  "notes": "ghi chú ngắn cho người duyệt"
}
```

Mã khẳng định có tiền tố ứng viên (`<candidate>:c1`) để không trùng khi một tin gộp nhiều ứng viên.

Sau đó **code** (không phải model) quyết định nhãn — đây là lớp chống bịa:
1. **Kiểm trích dẫn:** mỗi `quote` phải là chuỗi con của `fulltext` (hoặc tóm tắt feed) của đúng `doc_id`, sau khi chuẩn hoá khoảng trắng, dấu nháy, chữ hoa/thường. Trích dẫn không khớp bị loại và ghi lại. Không được cắt ngang con số ("3,000%" trong "13,000%"). Bài tìm thêm chỉ được trích phần toàn văn do code tải về, vì tiêu đề của nó do model viết; không tải được thì bỏ *(thêm sau review)*.
2. **Kiểm số trong khẳng định:** mọi con số trong `text` phải có trong ít nhất một `quote` hợp lệ của nó, nếu không thì khẳng định thành `khong_co_nguon`. Quy tắc số đầy đủ ở 5.4.1.
3. **Nhãn khẳng định** (tính trên trích dẫn còn lại, xét theo thứ tự này):
   - `khong_co_nguon` — không còn trích dẫn hợp lệ nào, hoặc chỉ có trên trang ngoài danh sách tin cậy *(làm rõ sau review)*.
   - `mau_thuan` — có `conflicts` với trích dẫn hợp lệ.
   - `xac_minh` — có trích dẫn từ ≥ 2 tổ chức độc lập, **hoặc** từ 1 nguồn hạng A.
   - `theo_cong_bo` — chỉ có lời của chính bên được nói tới (`self_reported`: hãng nói về sản phẩm của mình, tác giả nói về paper của mình). Bản nháp phải viết rõ "theo <tên bên công bố>".
   - `mot_nguon` — chỉ 1 tổ chức độc lập.
4. **Thế nào là độc lập:** hai tài liệu khác `org`, và không bài nào chỉ dẫn lại bài kia (`citing` trỏ tới `doc_id` hoặc tên báo được dẫn). Nhiều bài cùng dẫn một báo tính là một. Cùng một paper trên arXiv và Hugging Face tính là một.
5. **Độ tin cậy ứng viên:** `cao` (sự kiện chính `xac_minh`, không mâu thuẫn, không tài trợ), `trung_binh` (sự kiện chính `mot_nguon` hoặc `theo_cong_bo`), `thap` (còn lại).

#### 5.4.1 Quy tắc số: chỉ số trích nguyên văn (người dùng đã chốt)

- **Cấm số tính ra:** không cộng, trừ, chia, đếm, làm tròn, đổi phần trăm sang số lần, đổi tiền tệ. Ví dụ ở W52: "31 lần" (suy từ "tăng 3.000%") và "6 lỗ hổng" (đếm từ KEV) đều không được phép; phải viết "tăng 3.000%" và "nhiều lỗ hổng".
- **Cũng cấm khi viết bằng chữ:** "gấp đôi", "một nửa", "sáu lỗ hổng" chỉ dùng được nếu câu trích nói như vậy. Code bắt chữ số và một danh sách từ chỉ số lượng thường gặp; cách diễn đạt ngoài danh sách có thể lọt, nên báo cáo luôn đặt câu trích cạnh câu viết để người duyệt soát.
- **Được phép đổi cách viết của cùng một số:** 3,000 ↔ 3.000, "$2 billion" ↔ "2 tỷ USD", "percent" ↔ "%".
- **Áp dụng cho mọi trường chữ agent viết:** `short`, `title`, `headline`, `summary`, `what`, `why`, `todo`, `number.value`, `number.meaning`. Vì vậy agent không tự đặt thời hạn bằng số trong `todo`; người biên tập thêm nếu cần.
- Chỉ kiểm bản nháp của agent. Phần người biên tập sửa sau đó do người biên tập chịu trách nhiệm.

### 5.5 Agent 3 — Tổng hợp

Một lời gọi Claude cho cả tuần. Đầu vào: các ứng viên có độ tin cậy `cao` hoặc `trung_binh` kèm khẳng định đã gắn nhãn, mẫu bản biên tập tuần trước (để học văn phong, `fields`, `priorities`), và hướng dẫn biên tập (vai trò: chuyên gia QACI viết cho lãnh đạo FPT; "FPT nên làm gì" phải cụ thể, làm được).

Đầu ra: đúng khuôn `data/editorial` hiện có (10–12 tin, đúng một `lead`, `field`, `priority`, `short`, `title`, `headline`, `summary`, `what`, `why`, `todo`, `number` (tuỳ chọn), `items`, `numberOrder`), **cộng thêm** mỗi tin:

```json
"verification": {
  "confidence": "cao",
  "claims_used": ["c5dd11cfe3088a4f:c1", "c5dd11cfe3088a4f:c3"],
  "extra_sources": [{"url": "...", "source": "..."}]
}
```

`items` chỉ chứa mã tin có trong `data/raw` **và thuộc các ứng viên đã qua verify** (bài tìm thêm nằm ở `extra_sources`). Một tin được gộp nhiều ứng viên; `confidence` của tin = mức thấp nhất trong các khẳng định nó dùng. Agent không tạo `chart` (để người biên tập thêm nếu muốn). Trường `verification`: xem 5.7.

**Trích dẫn theo từng câu** *(làm rõ khi lập kế hoạch)*: model trả `headline`, `summary`, `what` thành từng câu, mỗi câu kèm mã khẳng định; câu không dẫn khẳng định nào bị coi là lỗi. Code chỉ kiểm được trích dẫn có thật và con số có khớp; câu tiếng Việt có diễn đạt đúng ý câu gốc hay không là phần người duyệt soát trong báo cáo. `why` và `todo` là nhận định, báo cáo ghi rõ không có trích dẫn.

**Kiểm tra bằng code sau khi model trả về:**
- Chạy lại toàn bộ kiểm tra của `build_issue.build_issue()` trên bản nháp.
- **Con số:** mọi số trong các trường ở 5.4.1 phải có trong câu trích hợp lệ của một khẳng định thuộc `claims_used`. Vi phạm → gửi lại model một lần kèm danh sách lỗi. Tin vẫn còn lỗi thì **không vào bản nháp**; nội dung của nó nằm ở mục "Cần người sửa" của báo cáo kèm lý do.
- Nếu tin bị loại là `lead`, tin có mức ưu tiên cao nhất còn lại lên thay và báo cáo ghi rõ.
- Tin dùng khẳng định `mot_nguon` hoặc `theo_cong_bo` thì báo cáo ghi rõ nhãn đó.

### 5.6 Báo cáo duyệt

`data/review/week-W.md`: mỗi tin một mục — tiêu đề, độ tin cậy, từng khẳng định với nhãn và câu trích + link, các vi phạm (nếu có), danh sách ứng viên bị loại và lý do. Cuối file: thống kê chạy (số bài lấy được/lỗi, token, chi phí ước tính).

QACI duyệt bằng cách sửa bản nháp rồi lưu thành `data/editorial/week-W.json` (thủ công, có chủ ý), sau đó `build` như cũ.

### 5.7 Thay đổi nhỏ ở code hiện có

- `build_issue.py`: không cần sửa, vì nó đã giữ nguyên trường lạ như `verification` trong từng tin. Web hiện không đọc trường này; thêm test để khoá hành vi.
- README: thêm mục "Làm bản nháp bằng agent".

### 5.8 Chi phí và an toàn

- Trần chi phí mỗi lần chạy (`--budget-usd`, mặc định 20): cộng `usage` sau mỗi lời gọi, vượt trần thì dừng bước hiện tại, giữ phần đã xong, báo rõ.
- Ước tính, chưa đo: sàng lọc ~1 USD; tìm thêm nguồn 35–45 lời gọi ~4–5 USD; verify 50–65 ứng viên × (~15k token vào + ~2k ra) ~5–6 USD; tổng hợp ~1 USD → khoảng 10–15 USD/tuần. Đo lại ở lần chạy thật đầu tiên.
- Claude từ chối cả bước sàng lọc hoặc tổng hợp: thử lại một lần không có tin an ninh mạng, ghi rõ phần bị bỏ. Tổng hợp hỏng thì vẫn có báo cáo *(thêm sau review)*.
- Tài liệu lấy về đưa vào prompt trong khối được đánh dấu là dữ liệu; system prompt nói rõ không làm theo chỉ dẫn trong tài liệu.
- **Ghi/phát lại cho demo:** mọi lời gọi Claude được lưu (yêu cầu + phản hồi) vào `data/llm-cache/`; bằng chứng của lần chạy trọn gần nhất được lưu vào `data/recording/`. `--replay` lấy bằng chứng từ bản ghi rồi chạy lại verify và tổng hợp từ bản lưu, không cần mạng hay key (cần ít nhất một lần chạy thật trước đó để có bản lưu) — để demo hackathon không phụ thuộc mạng hội trường.

### 5.9 Đã thử: last30days-skill (github.com/mvanhorn/last30days-skill)

Người dùng yêu cầu thử skill này cho phần crawl. Thử ngày 24/12/2026 (bản 5.1.2, MIT), chạy trong thư mục tạm, không key, chặn tự tải binary (`LAST30DAYS_ENGINE=python`):

| Kiểm tra | Kết quả |
|---|---|
| Nguồn dùng được không key | Hacker News, GitHub, Polymarket. Reddit bị chặn trên mạng này (HTTP 403). Tìm web: không kết nối được. arXiv/Techmeme cần cài thêm CLI. |
| Chủ đề "AI cyberattacks", 7 ngày | 12 bài HN + 5 kết quả GitHub, 11 giây. HN có số điểm/bình luận nhưng nhiều bài lạc đề (Mistral, Nvidia…). GitHub chỉ có PR/issue, không phải nguồn tin. |
| Sự kiện W52 "Palo Alto mua Terra Security" | 0 bài HN, 10 kết quả GitHub: 2 PR có nhắc sự kiện (của trang đăng lại tin), 8 cái không liên quan. **Không có bài báo độc lập nào để đối chiếu.** |
| Nguồn Việt Nam, báo chính thống | Không có. |
| Cách chạy | Thiết kế để Claude Code làm "bộ não"; chạy tự động phải bật `LAST30DAYS_ALLOW_ENGINE_PLAN=1`. Repo 77 MB, tự tải binary Rust lần đầu, đọc cookie trình duyệt nếu đồng ý. |

**Giới hạn của lần thử:** chỉ 2 truy vấn, không key, trên một mạng. Có key trả phí (Brave, X, ScrapeCreators) hoặc mạng khác thì kết quả có thể tốt hơn.

**Kết luận:** không dùng thay `collect.py` (thiếu nguồn chính thống và tiếng Việt) và không dùng cho bước tìm nguồn đối chiếu của Verify (kết quả nhiễu; `web_search` của Claude phù hợp hơn). Điểm có giá trị duy nhất là **độ "nóng" trong cộng đồng kỹ thuật** (điểm + bình luận Hacker News) — hợp với ý tưởng radar nhiều chiều. Phần này lấy được trực tiếp từ API Algolia HN miễn phí bằng vài chục dòng thư viện chuẩn, không cần kéo cả skill, nhưng chưa đưa vào bản đầu (mục 9).

## 6. Người dùng đã quyết định

- Ba agent: crawl, verify, tổng hợp.
- Verify gồm cả chéo nguồn và từng câu.
- Cách làm A: pipeline Python gọi Claude API, chạy trên máy.
- Agent viết nháp, QACI duyệt (người là cổng cuối).
- Chỉ dùng số trích nguyên văn, cấm số tính ra (5.4.1).

## 7. Mình tự quyết (có thể sửa)

- Phạm vi ứng viên: Claude sàng lọc toàn bộ tin tuần ra 40–50 ứng viên (hạn ngạch mỗi lĩnh vực) + 10 paper + KEV; QACI thêm tay được.
- Một tin được gộp nhiều ứng viên; độ tin cậy lấy mức thấp nhất; agent không tạo `chart`.
- Có chế độ ghi/phát lại (`--replay`) cho demo.
- Không tích hợp last30days-skill (xem 5.9).
- Lấy toàn văn bằng thư viện chuẩn, không dùng LLM; tìm thêm nguồn chỉ cho cụm 1 tổ chức.
- Code, không phải model, quyết định nhãn. Tin do chính hãng công bố mang nhãn riêng `theo_cong_bo`, không tính là đã xác minh.
- Bài dẫn lại nhau tính là một nguồn; bài tìm thêm chỉ tính khi thuộc danh sách báo tin cậy.
- Tin còn số sai quy tắc sau một lần sửa thì không vào bản nháp.
- Bản nháp ở file `.draft.json` riêng; người lưu thành file chính.
- Trần chi phí mặc định 20 USD/lần chạy.

## 8. Để người dựng quyết định

- Cấu trúc module trong `agents/`, tên hàm, cách chia file prompt.
- Mức `effort` cho từng agent (bắt đầu `medium`, nâng verify nếu thấy sót).
- Số luồng song song khi verify; xử lý rate limit (SDK đã tự thử lại).
- Chi tiết chuẩn hoá khi so trích dẫn và con số, miễn là được test.
- Định dạng chi tiết của báo cáo Markdown.

## 9. Giả định khi chưa có câu trả lời

1. **Tài khoản Claude API:** giả định chưa có. Dựng toàn bộ code và test bằng phản hồi giả trước; chất lượng sàng lọc, trích dẫn và văn phong chỉ đánh giá được khi có key dùng được `claude-opus-5-6` và `web_search`.
2. **Độ nóng Hacker News:** không làm trong bản đầu. Thêm sau được mà không đổi thiết kế: tra điểm/bình luận HN cho mỗi ứng viên, lưu vào `verification.buzz`, không dùng để xác minh.

## 10. Sửa sau lần chạy thật đầu tiên (2026-12-25)

Lần chạy thật tuần 2026-W52 (94 lời gọi, 13,07 USD, bản nháp 12 tin) cho thấy năm chỗ thiết kế và code lệch nhau. Các sửa đổi dưới đây thay cho phần tương ứng ở mục 5.

1. **Tìm thêm nguồn chỉ nhận trang tin cậy.** Trước đây prompt bảo tìm "báo lớn" còn code chỉ đếm 24 tên miền, nên 46 trong 55 bài tìm về không được tính mà vẫn tốn tiền kiểm chứng (21% số câu trích). Nay danh sách trong `trusted_publishers.json` được đưa vào tin nhắn của bước tìm, và code bỏ bài ở trang khác trước khi tải. Số bài bị bỏ được ghi vào `candidate["search"]`.
2. **Đọc số.** Ngày viết sau một chữ ("ngày 30/11") nay được đọc là ngày. "284B-parameter", "third quarter", "dual", "30×" và "10 lần thử" được đọc đúng. Chữ số dính liền sau chữ cái ("W3C") là một phần của tên, trừ "Q3". Tên có số viết rời ("Atlas 950") vẫn phải có trong câu trích.
3. **Trường `stated_by`** trong trích dẫn: tên bên đưa ra lời đó khi báo chỉ thuật lại. Câu trích có `stated_by` không được đếm là nguồn độc lập và không được hưởng quy tắc "một nguồn hạng A là đủ"; khẳng định chỉ có loại câu trích này mang nhãn `theo_cong_bo`. `citing` chỉ còn dùng cho báo dẫn báo.
4. **`--limit`.** Claude xếp sự kiện theo độ quan trọng. Khi phải cắt, code lấy lần lượt sự kiện đứng đầu của từng lĩnh vực.
5. **Tổng hợp.** Prompt có mô tả FPT (`prompts/fpt_context.md`), định nghĩa ba mức ưu tiên, quy tắc cân lĩnh vực và giới hạn ký tự cho từng trường. Giới hạn nằm ở `summarize.LIMITS`, có test giữ cho prompt và code khớp nhau. Tin quá dài được nhờ sửa một lần và không bị loại vì lý do này.

Thêm hai công cụ không gọi Claude: `run_week.py relabel` gắn nhãn lại kết quả kiểm chứng đã lưu, và `evaluate.py` in bảng điểm từng bước, có thể so với điểm đã lưu.

Lần chạy thứ hai của W52 (cùng ngày, 14,10 USD) cho thấy thêm sáu kiểu báo nhầm số, đã sửa: ngày viết bằng dấu chấm trong câu trích tiếng Việt ("21.12"), "5G" và "3D", "pair", "either", "tri-", "một tỷ lệ", và "861 lần" khi là đếm số lần chứ không phải gấp mấy lần. Sau khi gắn nhãn lại, còn 1 khẳng định bị báo thiếu số, và là báo đúng.

Danh sách trang tin cậy tăng từ 24 lên 55 tên miền, lấy các nguồn hạng A, B, C trong bảng "Nguồn tin theo lab" của QACI (bản ngày 24/12/2026). OpenReview không vào danh sách vì hạng của nó tùy từng paper. Câu trích tiếng Nhật, Trung, Hàn nay được đếm theo chữ thay cho đếm từ, vì danh sách có báo tiếng Nhật.

Nguồn hạng D của bảng đó nằm ở file thứ hai, `agents/official_sources.json` (31 tên miền: trang của hãng, hiệp hội, quỹ, công ty tư vấn, arXiv, OpenReview). Bước tìm thêm nguồn được trả về tối đa một bài công bố gốc ở các trang này, xếp sau bài của báo, và ghi `rank` là "D". Code coi mọi câu trích từ bài hạng D là lời của bên đăng, kể cả bài do bộ thu thập lấy về và kể cả khi model không đánh dấu `self_reported`: không được đếm là nguồn độc lập, nhãn cao nhất là `theo_cong_bo`. Gắn nhãn lại W52 theo quy tắc này không đổi nhãn nào.

Theo yêu cầu của người dùng, nguồn hạng E (bản tin, blog cá nhân, cộng đồng, bảng xếp hạng; 19 mục) cũng được nhận, ở `agents/community_sources.json`, với cùng quy tắc như hạng D và `rank` là "E". Bảng của QACI ghi hạng E "chỉ để phát hiện tin, không trích dẫn", nên báo cáo duyệt đánh dấu từng câu trích lấy từ nguồn hạng E để người duyệt quyết định. Mục danh sách có thể kèm đường dẫn (`github.com/sierra-research/tau-bench`, `huggingface.co/papers`) và khi đó chỉ khớp phần đó của trang.

Lần chạy thứ ba (25/12, 15,12 USD, ba danh sách nguồn): bài tìm thêm giữ lại 9 lên 15, trong đó 11 bài mở được, 1 bài là công bố gốc (Microsoft), 0 bài hạng E. Số sự kiện tin cậy cao vẫn là 19, nhưng là hai lên, hai xuống: G-Group và Metfone lên nhờ VnExpress và Nhân Dân; S&P hạ tín nhiệm Nvidia và OpenAI Voyager xuống vì lần này bước tìm nguồn không trả về bài CNBC mà lần trước có. Kết quả tìm kiếm thay đổi giữa hai lần chạy cùng dữ liệu; chưa có cách xử lý. Hai lỗi lộ ra và đã sửa: (1) bốn bài không mở được đều ở Bloomberg và VietnamPlus, nên hai trang này vào `agents/unreadable_sites.json` và bước tìm nguồn không lấy bài ở đó nữa; (2) câu trích tiếng Nhật "10月", "約6万件" bị báo thiếu số, nên `numcheck.py` đọc thêm 万, 億, 兆, 月, 円, ドル, 元, 倍.

Chưa làm: ghi chú "tin về FPT trên VnExpress cần thêm một nguồn khác xác nhận" của bảng nguồn chưa có trong code. Độ tin cậy của tin lấy nhãn thấp nhất trong các khẳng định được dùng, nên cả 12 tin của hai lần chạy đều ra "Trung bình". Bước tìm thêm nguồn tốn 7,17 USD cho 27 lời gọi, 20 lời gọi không trả về bài nào.

## 11. Đổi theo góp ý ngày 2026-12-25: xếp theo số nguồn, bỏ phần đề xuất

Góp ý nhận được: tin nóng là tin có tiêu đề lớn trên trang hoặc được nhiều nơi lặp lại; hàm chấm điểm là số nguồn cùng đưa, danh sách nóng nhất xếp theo số đó; bỏ phần "FPT nên làm gì" vì bản tin không đưa quan điểm cá nhân và gợi ý. Các mục 5.4, 5.5 và 5.7 ở trên còn nhắc `why`, `todo`, `lead`, `priority` và `fpt_context.md`; phần này thay cho chúng.

- **Điểm nóng** là số tổ chức khác nhau đã đưa sự kiện, đếm trên tin bộ thu thập lấy về (`build_issue.source_count`). Trước đây điểm là tổng hạng uy tín của các nguồn, nên một nguồn hạng A đứng trên hai nguồn hạng E. Hạng uy tín nay chỉ để xếp các cụm bằng điểm trong danh sách gợi ý.
- **Bài tìm thêm trên web không được đếm.** Bước đó chỉ chạy cho sự kiện có một nơi đưa và lấy tối đa vài bài, nên đếm vào sẽ đẩy sự kiện một nguồn vượt sự kiện vốn có ba, bốn nguồn.
- **Bước sàng lọc** xếp sự kiện theo số nguồn trước khi cắt theo `--limit`; bằng nhau thì giữ thứ tự Claude xếp. Prompt sàng lọc không đổi nên không tốn tiền chạy lại.
- **Bước tổng hợp:** mỗi sự kiện trong prompt ghi "N nguồn đưa tin" và danh sách xếp sẵn từ nhiều xuống ít. Claude phải chọn từ trên xuống, chỉ xét độ tin cậy, tin về FPT và Việt Nam, lĩnh vực còn thiếu khi bằng số nguồn. Code xếp lại bản nháp theo số nguồn. `items` của mỗi tin nay gồm mọi bài của các sự kiện tin đó dùng, bài được trích đứng trước, để số nguồn trên trang đúng bằng điểm nóng.
- **Tin chính** là tin nhiều nguồn nhất, do bước `build` đánh dấu. Claude không còn trả `lead`, bản biên tập không cần ghi `lead`.
- **Bỏ `todo` và `why`** khỏi khuôn trả lời, prompt, bản nháp, báo cáo duyệt và trang. `why` ("Vì sao quan trọng") cũng là nhận định của máy nên người dùng quyết định bỏ luôn trong cùng ngày. Bản nháp nay không còn câu nào không dẫn khẳng định.
- **Bỏ mức ưu tiên và mô tả FPT** (ngày 2026-12-26, theo yêu cầu của người dùng). `priority` và `priorities` không còn trong khuôn trả lời, prompt, bản nháp, bước dựng trang và `issue.js`; dòng điểm "Tin xếp mức ưu tiên cao nhất" bị bỏ khỏi `evaluate.py`; file `agents/prompts/fpt_context.md` bị xoá và prompt tổng hợp không còn phần "Về FPT". Máy chỉ còn tự chọn lĩnh vực của tin. Trên trang, bảng Tín hiệu còn một hàng cho mỗi lĩnh vực, và ba màu chỉ nói thứ hạng theo số nguồn (tin nóng nhất, ba tin nóng tiếp theo, các tin còn lại).
- **Bảng điểm** thêm dòng "Sự kiện nhiều nguồn hơn mà bị bỏ khỏi bản nháp". Bản nháp W52 lần ba, viết theo quy tắc cũ, có 10 sự kiện như vậy.
- **Chưa làm:** tín hiệu "tiêu đề lớn trên trang". Bộ thu thập đọc feed RSS và API, không mở trang chủ của báo, nên không biết bài nào đang được đặt làm tin lớn. Muốn có thì phải thêm bước đọc trang chủ từng nguồn.
