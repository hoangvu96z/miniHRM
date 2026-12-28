# miniHRM: kế hoạch module và chi phí AI

Cập nhật: 12/2026. Giá model lấy từ trang chính thức hoặc trang tổng hợp giá (link ở từng dòng). Giá thay đổi thường xuyên, cần kiểm tra lại trước khi chốt giá bán.

## 1. Định vị

- Khách hàng: công ty nhỏ ở Việt Nam, tuyển theo đợt, không muốn trả thuê bao tháng cho cả bộ HRM.
- Sản phẩm: công cụ lọc CV dùng AI, trả tiền theo credit, dùng được ngay không cần đào tạo.
- Không làm: chấm công, bảng lương, đăng tin tuyển dụng. Những phần này để giai đoạn sau hoặc không làm.
- Vị trí so với TopCV và các bên lớn: bổ trợ cho họ. Họ có nguồn ứng viên, còn mình xử lý CV từ mọi nguồn (TopCV, email, Zalo, Facebook) về một chỗ.

## 2. Các module

Mỗi module là một service hoặc package độc lập, có input/output rõ ràng, thay được model mà không ảnh hưởng module khác.

| # | Module | Việc làm | Có dùng AI? | Giai đoạn |
|---|---|---|---|---|
| M1 | Thu nhận CV | Upload file/ZIP, forward email, link Google Drive | Không | MVP |
| M2 | Bóc tách text và OCR | Xem mục 2.1. Đọc text có sẵn bằng thư viện, file scan/ảnh/lỗi font thì gọi OCR API | OCR API (DeepSeek, dự phòng Mistral) | MVP |
| M3 | Chuẩn hóa hồ sơ | Text thô (mọi ngôn ngữ) thành JSON chuẩn: ngôn ngữ CV, học vấn, kinh nghiệm, kỹ năng, số năm KN, khu vực | DeepSeek Flash, JSON output | MVP |
| M4 | Ẩn danh PII | Tách tên, SĐT, email, địa chỉ, ngày sinh ra trước khi gửi LLM; lưu riêng, mã hóa | Regex + NER nhẹ | MVP |
| M5 | Khử trùng | Trùng ứng viên theo hash SĐT/email + độ giống text | Không | MVP |
| M6 | Tạo tiêu chí từ JD | Dán JD, AI tách thành must-have, nice-to-have, trọng số; HR sửa lại | LLM nhỏ | MVP |
| M7 | Lọc cứng | Khu vực, số năm KN, bằng cấp, mức lương. Loại CV lạc đề trước khi tốn token | Không | MVP |
| M8 | Chấm điểm | Điểm theo từng tiêu chí, kèm câu trích dẫn từ CV làm bằng chứng | LLM nhỏ | MVP |
| M9 | Xuất kết quả | Bảng xếp hạng, xuất Excel/Google Sheets | Không | MVP |
| M10 | Credit và thanh toán | Nạp credit qua VietQR (PayOS/SePay), trừ theo CV đã xử lý | Không | MVP (làm thủ công trước) |
| M11 | Kho ứng viên | Tìm kiếm ngữ nghĩa trong CV cũ khi có đợt tuyển mới | Embedding | Giai đoạn 2 |
| M12 | Pipeline đơn giản | Kanban: Mới, Phỏng vấn, Offer, Loại | Không | Giai đoạn 2 |
| M13 | Liên hệ ứng viên | Mẫu email/Zalo mời phỏng vấn, từ chối | LLM nhỏ (soạn nội dung) | Giai đoạn 2 |
| M14 | Gợi ý câu hỏi phỏng vấn | Dựa trên điểm yếu/khoảng trống trong CV | LLM nhỏ | Giai đoạn 2 |
| M15 | Học từ phản hồi | Lưu hire/reject, điều chỉnh trọng số tiêu chí theo từng công ty | Thống kê, không cần LLM | Giai đoạn 3 |
| M16 | Hồ sơ nhân viên | Khi ứng viên được nhận: chuyển thành hồ sơ nhân sự, nhắc hết hạn hợp đồng, checklist onboarding | Không | Giai đoạn 3 |

Luồng chính: M1 → M2 → M4 → M3 → M5 → M7 → M8 → M9. M6 chạy một lần cho mỗi JD.

MVP 2 tuần: M1, M2, M3, M4, M6, M7, M8, M9. M10 làm thủ công (chuyển khoản, cộng credit bằng tay).

Phạm vi AI hiện tại: chỉ dùng API cloud giá rẻ, không chạy model AI trên server của mình. Các thư viện đọc file (PyMuPDF, python-docx) không phải AI, vẫn chạy trên server.

### 2.1. Đọc file và OCR (M2)

Định dạng hỗ trợ: PDF có text, PDF scan, DOCX, DOC, ảnh (JPG, PNG, WebP, HEIC), PDF xuất từ LinkedIn/TopCV/Canva.

```
File vào
 ├─ Nhận dạng loại file theo nội dung (magic bytes), không tin đuôi file
 ├─ PDF có lớp text / DOCX  → đọc bằng thư viện (miễn phí)
 │     └─ Kiểm tra chất lượng text
 │          ├─ Đạt  → sang M4
 │          └─ Không đạt → OCR
 ├─ PDF scan / ảnh / DOC cũ → OCR
 │
 OCR: DeepSeek OCR API (chính)
      └─ Lỗi, timeout, hoặc kết quả kém → Mistral OCR (dự phòng)
```

Khi nào coi là text không đạt và phải OCR:
- Quá ít ký tự so với số trang (ví dụ dưới 200 ký tự/trang). Thường là CV Canva xuất dạng ảnh.
- Nhiều ký tự lạ, hoặc tiếng Việt bị lỗi font (TCVN3, VNI: "Kinh nghiÖm"). Phát hiện bằng tỷ lệ ký tự hợp lệ.
- CV 2 cột bị đọc trộn dòng. Có thể thử sắp xếp lại theo tọa độ block của PyMuPDF trước. Nếu vẫn lỗi thì OCR với chế độ `rich_layout_recognition`.

So sánh OCR API (giá cho 1.000 trang):

| Dịch vụ | Giá | Ghi chú | Nguồn |
|---|---|---|---|
| DeepSeek OCR | $0.225 (~6đ/trang) | Nhận PDF, DOC/DOCX, PPT, ảnh. Tối đa 15 file xử lý cùng lúc, 180 giây/file. File lỗi hoặc timeout không bị tính tiền. Tài liệu không nói rõ chất lượng với tiếng Việt, phải tự test | [DeepSeek OCR](https://api-docs.deepseek.com/guides/ocr/) |
| Google Vision / Azure Read / AWS Textract | $1.50 (~39đ/trang) | 1.000 trang/tháng đầu miễn phí (Google), 500 trang (Azure) | [Filestack](https://blog.filestack.com/ocr-api-pricing/), [superdupr](https://superdupr.com/blog/azure-document-intelligence-pricing) |
| Mistral OCR 4.1 | $4 ($2 nếu dùng batch) | 170 ngôn ngữ, giữ thứ tự đọc và bảng tốt, có điểm tin cậy cho từng từ. Bản OCR 3 cũ giá $2 | [aiproductivity](https://aiproductivity.ai/tools/mistral-ocr/), [benchmark](https://github.com/ukanwat/ocr4-structure-benchmark) |

Với giá DeepSeek, một CV 2 trang OCR mất khoảng 12đ, rẻ đến mức có thể OCR mọi file scan mà không cần tính toán. Dùng Mistral để dự phòng và để so chất lượng khi test.

### 2.2. CV đa ngôn ngữ

- Không cần pipeline riêng cho từng ngôn ngữ. DeepSeek Flash đọc được tiếng Việt, Anh, Trung, Nhật, Hàn và so được CV tiếng Anh với JD tiếng Việt.
- JSON đầu ra dùng một schema chung: key bằng tiếng Anh, có trường `cv_language`. Tên kỹ năng chuẩn hóa về tiếng Anh ("Kế toán thuế" → `tax accounting`) để lọc và tìm kiếm thống nhất.
- Phần tóm tắt và nhận xét hiển thị theo ngôn ngữ giao diện của HR (mặc định tiếng Việt), không theo ngôn ngữ CV.
- CV song ngữ: giữ cả hai, không dịch lại.
- Chi phí khác nhau theo ngôn ngữ: CV tiếng Anh thường tốn ít token hơn tiếng Việt, CV tiếng Nhật/Trung/Hàn có thể tốn nhiều hơn. Đo bằng CV thật.
- Lọc cứng (M7) chạy trên JSON đã chuẩn hóa nên không phụ thuộc ngôn ngữ CV.

## 3. Chọn model

Cách dùng: gọi model qua một lớp trung gian (LiteLLM hoặc OpenRouter) để đổi nhà cung cấp bằng cấu hình, không phải sửa code.

### Giá model nhỏ (USD / 1 triệu token)

| Model | Input | Input cache hit | Output | Ghi chú | Nguồn |
|---|---|---|---|---|---|
| Claude Haiku 5.5 (prompt ≤100k token) | 0.10 | 0.01 | 0.50 | Batch API giảm 50%. Tokenizer mới sinh nhiều hơn khoảng 30% token cho cùng đoạn text | [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) |
| Claude Haiku 4.5 | 1.00 | 0.10 | 5.00 | Đắt gấp 10 lần Haiku 5.5, không nên dùng | như trên |
| DeepSeek Flash (V4.1), giờ thấp điểm | 0.15 | 0.003 | 0.60 | Giờ cao điểm gấp đôi (01–04h và 06–10h UTC, tức 8–11h và 13–17h giờ VN, thứ 2–6). Mặc định bật thinking, phải tắt | [DeepSeek](https://api-docs.deepseek.com/quick_start/pricing) |
| DeepSeek V4 Pro, giờ thấp điểm | 0.66 | 0.022 | 1.98 | Dùng cho ca khó | như trên |
| Gemini 2.5 Flash-Lite | 0.10 | 0.01 | 0.40 | Google hiện chỉ cho tài khoản đã dùng 2.5 trước đó; bản mới 3.1 Flash-Lite có input $0.25 | [LiteLLM](https://models.litellm.ai/models/gemini-2.5-flash-lite), [AI Business Weekly](https://aibusinessweekly.net/p/gemini-api-pricing) |
| Qwen3.8 Flash (Alibaba, quốc tế) | 0.15 | có giảm | 0.47 | | [whizi.io](https://whizi.io/resources/qwen-pricing/) |
| GPT-5 nano | 0.05 | | 0.40 | Nguồn thứ cấp, cần kiểm tra lại trên trang OpenAI | [gptprompts.ai](https://gptprompts.ai/openai-api-pricing) |

Embedding (cho M11, giai đoạn 2), đều đa ngôn ngữ:

| Dịch vụ | Giá | Nguồn |
|---|---|---|
| OpenAI text-embedding-3-small | $0.02 / 1M token (~1,5đ/CV) | [llmreference](https://www.llmreference.com/provider/openai-api/models) |
| Gemini Embedding 001 | $0.15 / 1M token, xếp hạng cao trên MTEB đa ngôn ngữ | [LiteLLM](https://models.litellm.ai/models/gemini-embedding-001), [llmlearner](https://llmlearner.com/models/gemini-embedding-001) |

OCR: xem bảng ở mục 2.1.

Lưu ý khi dùng DeepSeek Flash:
- Mặc định bật chế độ thinking. Phải tắt khi chuẩn hóa và chấm điểm, nếu không token output tăng nhiều lần.
- Giờ cao điểm (8–11h và 13–17h giờ VN, thứ 2–6) trùng giờ HR làm việc. Job không gấp thì đưa vào hàng đợi và chạy ngoài giờ cao điểm để được giá một nửa.
- Có JSON output và tool calls, đủ cho schema cố định.
- Có endpoint tương thích OpenAI và Anthropic, nên dễ chuyển sang Haiku hoặc Gemini qua LiteLLM khi cần.

### Chi phí ước tính cho 1 CV (M3 + M8 gộp một lần gọi)

Giả định: CV sau khi làm sạch khoảng 3.000 token, phần system prompt + tiêu chí JD 1.000 token (cache được vì giống nhau cho cả đợt), output JSON 500 token, tắt thinking. Tỷ giá 26.000đ/USD. Tiếng Việt tốn token hơn tiếng Anh, nên cần đo lại bằng CV thật.

| Model | USD / CV | VNĐ / CV | VNĐ / 1.000 CV |
|---|---|---|---|
| GPT-5 nano | 0.00040 | ~10 | ~10.000 |
| Gemini 2.5 Flash-Lite | 0.00051 | ~13 | ~13.000 |
| Claude Haiku 5.5 | 0.00056 (≈0.00073 nếu tính thêm 30% token) | ~15–19 | ~15.000–19.000 |
| Claude Haiku 5.5, Batch API | 0.00028–0.00037 | ~7–10 | ~7.000–10.000 |
| DeepSeek Flash, thấp điểm | 0.00075 | ~20 | ~20.000 |
| DeepSeek Flash, cao điểm | 0.0015 | ~39 | ~39.000 |
| Qwen3.8 Flash | 0.00084 | ~22 | ~22.000 |

### Tổng chi phí 1 CV với stack DeepSeek (OCR + LLM)

Giả định thêm: 40% CV cần OCR, trung bình 2 trang.

| Trường hợp | OCR | LLM | Tổng USD | Tổng VNĐ |
|---|---|---|---|---|
| Trung bình, chạy giờ thấp điểm | $0.00018 | $0.00075 | $0.00093 | ~24đ |
| Trung bình, giờ cao điểm | $0.00018 | $0.0015 | $0.0017 | ~44đ |
| Xấu nhất: mọi CV đều OCR, giờ cao điểm | $0.00045 | $0.0015 | $0.0020 | ~51đ |

Kết luận: tiền AI khoảng 25–50đ mỗi CV. Kể cả nhân 3 cho gọi lại khi lỗi, 1.000 CV vẫn dưới 150.000đ. Chi phí chính sẽ là VPS, thời gian hỗ trợ khách và marketing.

### Gợi ý phân việc

| Việc | Model chính | Dự phòng |
|---|---|---|
| M2 OCR | DeepSeek OCR API | Mistral OCR 4.1 |
| M3 + M8 chuẩn hóa và chấm điểm (gộp 1 lần gọi) | DeepSeek Flash, tắt thinking | Claude Haiku 5.5 hoặc Gemini 2.5 Flash-Lite |
| M6 tách tiêu chí JD | DeepSeek Flash | như trên |
| Ca khó (CV dài, song ngữ, điểm sát ngưỡng), khoảng 5–10% số CV | DeepSeek V4 Pro | Claude Sonnet |
| M11 embedding | text-embedding-3-small | Gemini Embedding 001 |

Không có model nào chạy trên server của mình.

Trước khi chốt model, chạy thử khoảng 100 CV thật (đủ loại: TopCV 2 cột, Canva, ảnh chụp, PDF scan, tiếng Anh, song ngữ), cho HR chấm tay và so với kết quả từng model/OCR. Bộ này dùng lại mỗi khi đổi model.

## 4. Pháp lý dữ liệu cá nhân (cần hỏi luật sư trước khi bán)

- Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 và Nghị định 356/2025/NĐ-CP có hiệu lực từ 01/01/2026, thay Nghị định 13/2023 ([chinhphu.vn](https://chinhphu.vn/?classid=1&docid=214590&pageid=27160&typegroupid=3), [VNETWORK](https://www.vnetwork.vn/en-US/news/nghi-dinh-13-2023-nd-cp/)).
- Gửi CV sang API ở Mỹ (Anthropic, OpenAI, Google) hoặc Trung Quốc (DeepSeek, Alibaba) được coi là chuyển dữ liệu cá nhân ra nước ngoài. Theo một bài phân tích, doanh nghiệp phải nộp hồ sơ đánh giá tác động trong 60 ngày kể từ lần chuyển đầu tiên ([Dedica Law](https://www.dedica-law.com/en/articles/tuan-thu-bao-ve-du-lieu-ca-nhan-cho-doanh-nghiep-fdi-tai-viet-nam-2026)).
- Doanh nghiệp nhỏ và startup được hoãn 5 năm một số nghĩa vụ (hồ sơ đánh giá tác động, nhân sự bảo vệ dữ liệu). Tuy nhiên ngoại lệ này không áp dụng cho bên cung cấp dịch vụ xử lý dữ liệu, bên xử lý dữ liệu nhạy cảm, hoặc bên xử lý dữ liệu của từ 100.000 người trở lên ([PrivIQ](https://www.priviq.com/global-privacy-law-guide/vietnam-pdpl/)). Dịch vụ lọc CV cho công ty khác nhiều khả năng thuộc nhóm "cung cấp dịch vụ xử lý", tức là không được miễn.
- Mức phạt: tối đa 5% doanh thu với chuyển dữ liệu ra nước ngoài trái phép ([Global Compliance Map](https://globalcompliancemap.com/regulation/vietnam-personal-data-protection-law-2025)), các vi phạm khác tối đa 3 tỷ đồng ([Le & Tran](https://letranlaw.com/practices/data-privacy-personal-data-protection/)).

Việc cần làm vì luật này:
- M4 (ẩn PII) là bắt buộc. LLM chỉ nhận nội dung chuyên môn, không nhận tên, SĐT, email, địa chỉ, ngày sinh, ảnh.
- Hạn chế của OCR cloud: với file scan hoặc ảnh, toàn bộ CV (cả tên, SĐT, ảnh) phải gửi cho nhà cung cấp OCR, vì chưa có text thì chưa ẩn PII được. Chỉ với PDF có text và DOCX mới ẩn được trước khi gửi. Muốn tránh việc này thì sau này phải chạy OCR trên server của mình. Hiện tại cần ghi rõ trong điều khoản và hồ sơ đánh giá tác động.
- Lưu CV gốc trên server đặt tại Việt Nam (VPS Viettel, VNPT, FPT, BizFly...).
- Hợp đồng xử lý dữ liệu với khách và điều khoản về sự đồng ý của ứng viên.
- Chọn nhà cung cấp API có cam kết không dùng dữ liệu để train và có chính sách lưu giữ rõ ràng. DeepSeek lưu dữ liệu tại Trung Quốc, một số khách sẽ ngại, nên cho khách chọn model.

## 5. Cạnh tranh và định giá

Giá tham khảo của đối thủ:
- TopCV (gói dịch vụ nhà tuyển dụng): từ 2.550.000đ đến 9.650.000đ mỗi gói ([TopCV](https://tuyendung.topcv.vn/bang-gia-dich-vu/jp)).
- ATS quốc tế: Manatal từ $15/user/tháng; Beatview $179/tháng (gói Pro, trả năm) ([Beatview](https://beatview.ai/guides/recruitment-software-pricing)); Brainner $199/tháng ([Second Talent](https://www.secondtalent.com/resources/top-ai-tools-for-candidate-screening/)).
- Tính theo lượt lọc, công cụ quốc tế rơi vào khoảng $0.30–$3.60 mỗi CV ([Elite AI Tools](https://eliteai.tools/blog/ai-resume-screening-tools)), tức khoảng 8.000–94.000đ.

Giá vốn của mình khoảng 20–150đ mỗi CV, nên có nhiều khoảng để định giá. Ví dụ:
- Miễn phí 50 CV đầu, không cần thẻ.
- 99.000đ = 300 CV (khoảng 330đ/CV), 299.000đ = 1.200 CV. Credit không hết hạn.

Lưu ý: giá model rẻ cho mọi người, không riêng mình. Đối thủ nào cũng có thể giảm giá tương tự, nên giá rẻ chỉ giúp khách dùng thử, không giữ được khách lâu. Những thứ giữ được khách:
1. Đọc đúng CV tiếng Việt lộn xộn (2 cột, Canva, ảnh chụp, sai font). Đo bằng bộ test 100 CV ở mục 3 và công bố độ chính xác.
2. Chấm điểm có trích dẫn bằng chứng từ CV, HR kiểm tra được ngay.
3. Không thuê bao, tuyển đợt nào trả đợt đó.
4. Dữ liệu lưu tại Việt Nam, PII không gửi cho AI. Đây là lợi thế khi bán vì các bên lớn khó cam kết điều này.
5. Gắn với công cụ HR đang dùng: Excel, Google Sheets, Zalo, Gmail.
6. Lâu dài: dữ liệu hire/reject của từng khách (M15) giúp điểm chấm khớp hơn theo thời gian.

Điểm yếu cần chấp nhận: không có nguồn ứng viên như TopCV/VietnamWorks, không có thương hiệu. Vì vậy nên bán theo hướng "dùng chung với TopCV", không bán theo hướng "thay TopCV".

## 6. Kiến trúc

Xem [ARCHITECTURE.md](ARCHITECTURE.md): backend, database, UI, cấu trúc thư mục.

## 7. Câu hỏi còn mở

- Ai làm frontend, và có kinh nghiệm stack nào?
- Có cần tích hợp với tài khoản nhà tuyển dụng TopCV không (họ có API cho đối tác không)?
