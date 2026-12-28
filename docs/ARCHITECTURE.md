# miniHRM: kiến trúc BE, DB, UI (MVP)

Nguyên tắc: ít service nhất có thể, một người vận hành được, chạy trên 1 VPS tại Việt Nam.

```
Trình duyệt (React SPA)
      │ HTTPS
   Caddy (TLS, phục vụ file tĩnh của UI, proxy /api)
      │
   API (FastAPI) ───────┐
      │                 │ ghi job vào bảng queue
   PostgreSQL ◄─────────┤
      ▲                 │
   Worker (Python) ─────┘ lấy job, gọi OCR/LLM
      │
   Thư mục lưu file CV (ổ đĩa VPS, sau này chuyển S3 nội địa)
      │
   DeepSeek OCR / DeepSeek Flash (qua LiteLLM), dự phòng Mistral OCR / Haiku
```

Tất cả chạy bằng `docker compose`: `caddy`, `api`, `worker`, `postgres`.

## 1. Backend

| Thành phần | Chọn | Lý do |
|---|---|---|
| Ngôn ngữ | Python 3.12 | Thư viện đọc PDF/DOCX và SDK AI tốt nhất |
| Web framework | FastAPI + Pydantic v2 | Schema Pydantic dùng chung cho API và cho JSON output của LLM |
| ORM / migration | SQLAlchemy 2 + Alembic | Phổ biến, ổn định |
| Hàng đợi | Bảng job trong Postgres (`SELECT ... FOR UPDATE SKIP LOCKED`) | Không cần thêm Redis. Đủ cho vài chục nghìn CV/ngày. Khi cần thì đổi sang Redis + arq |
| Gọi AI | LiteLLM | Đổi DeepSeek ↔ Haiku ↔ Gemini bằng cấu hình |
| Đọc file | PyMuPDF, python-docx, LibreOffice headless (DOC → DOCX), pillow-heif | |
| Xuất file | openpyxl (Excel). Google Sheets để giai đoạn 2 | |
| Auth | Email + mật khẩu (argon2), cookie session httpOnly. Đăng nhập Google để sau | |
| Mã hóa PII | Mã hóa cột bằng khóa trong biến môi trường (Fernet/AES-GCM) | Tên, SĐT, email ứng viên không lưu dạng rõ |

Mỗi module trong PLAN.md là một package Python trong `backend/app/modules/`, có hàm vào/ra rõ ràng. Worker gọi lần lượt theo pipeline:

`ingest → extract (text/OCR) → redact PII → parse + score (1 lần gọi LLM) → dedupe → lưu kết quả`

### API chính

| Method | Đường dẫn | Việc |
|---|---|---|
| POST | `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` | Tài khoản |
| GET | `/api/me` | Người dùng hiện tại, số credit |
| POST | `/api/jobs` | Tạo vị trí tuyển dụng từ JD |
| POST | `/api/jobs/{id}/criteria/suggest` | AI tách tiêu chí từ JD |
| PUT | `/api/jobs/{id}/criteria` | HR sửa tiêu chí, trọng số, điều kiện lọc cứng |
| POST | `/api/jobs/{id}/cvs` | Upload nhiều file hoặc ZIP (multipart) |
| GET | `/api/jobs/{id}/progress` | Tiến độ xử lý (UI hỏi lại mỗi 2–3 giây) |
| GET | `/api/jobs/{id}/candidates` | Bảng xếp hạng, lọc, sắp xếp, phân trang |
| GET | `/api/candidates/{id}` | Chi tiết: hồ sơ đã chuẩn hóa, điểm từng tiêu chí, bằng chứng |
| GET | `/api/candidates/{id}/file` | Tải file CV gốc |
| PATCH | `/api/candidates/{id}` | Đổi trạng thái (shortlist, loại), ghi chú |
| POST | `/api/jobs/{id}/retry-failed` | Xếp lại các CV lỗi do dịch vụ AI hoặc hết credit |
| POST | `/api/jobs/{id}/rescore` | Chấm lại CV cũ sau khi đổi tiêu chí, không trừ credit |
| POST | `/api/jobs/{id}/candidates/bulk-status` | Đổi trạng thái nhiều ứng viên |
| GET | `/api/jobs/{id}/export.xlsx` | Xuất Excel |
| GET | `/api/credits` | Lịch sử nạp/trừ credit |

## 2. Database (PostgreSQL 16)

Mọi bảng nghiệp vụ có `company_id` để tách dữ liệu giữa các công ty. Mọi truy vấn đều lọc theo `company_id` của người đăng nhập.

| Bảng | Cột chính | Ghi chú |
|---|---|---|
| `companies` | id, name, credit_balance, created_at | |
| `users` | id, company_id, email, password_hash, role (owner/member) | |
| `sessions` | id, company_id, user_id, token_hash, expires_at | Cookie chỉ chứa token ngẫu nhiên, DB lưu hash |
| `jobs` | id, company_id, title, jd_text, criteria (JSONB), hard_filters (JSONB), status | criteria: must-have, nice-to-have, trọng số |
| `cv_files` | id, company_id, job_id, original_name, storage_path, mime, sha256, page_count, status, error | sha256 để bỏ file upload trùng |
| `candidates` | id, company_id, job_id, cv_file_id, name_enc, email_enc, phone_enc, email_hash, phone_hash, cv_language, profile (JSONB), status, note | `_enc` là dữ liệu đã mã hóa; `_hash` để tìm trùng mà không cần giải mã |
| `scores` | id, candidate_id, job_id, total, passed_hard_filter, breakdown (JSONB), summary, model, criteria_version | breakdown: điểm, lý do, câu trích dẫn cho từng tiêu chí |
| `credit_ledger` | id, company_id, delta, reason, ref_id, created_at | Số dư = tổng delta. Không bao giờ sửa dòng cũ |
| `ai_calls` | id, company_id, kind (ocr/llm), provider, model, input_tokens, output_tokens, pages, cost_usd, latency_ms, ok | Theo dõi giá vốn thật mỗi CV |
| `tasks` | id, type, payload (JSONB), status, attempts, run_after, locked_at, last_error | Hàng đợi cho worker |

Index cần có: `candidates(job_id, status)`, `scores(job_id, total desc)`, `candidates(company_id, phone_hash)`, `candidates(company_id, email_hash)`, `cv_files(company_id, sha256)`, `tasks(status, run_after)`.

Giai đoạn 2 mới bật extension `pgvector` và thêm cột embedding cho kho ứng viên.

File CV gốc lưu ở `/data/cv/{company_id}/{sha256}`, không lưu trong DB.

## 3. UI

| Thành phần | Chọn | Lý do |
|---|---|---|
| Framework | React + Vite + TypeScript (SPA) | App nằm sau đăng nhập nên không cần SEO, không cần Next.js. Build ra file tĩnh, Caddy phục vụ |
| Component | shadcn/ui + Tailwind | Đủ bảng, form, dialog; dễ chỉnh |
| Gọi API | TanStack Query | Cache và tự hỏi lại tiến độ |
| Bảng | TanStack Table | Sắp xếp, lọc, chọn nhiều dòng |
| Upload | react-dropzone | Kéo thả nhiều file hoặc ZIP |
| Ngôn ngữ giao diện | Tiếng Việt trước, chuẩn bị i18n cho tiếng Anh | |

Landing page bán hàng làm riêng sau (trang tĩnh), không gộp vào app.

### Màn hình MVP

1. **Đăng ký / Đăng nhập.** Tạo tài khoản là tạo luôn công ty, tặng 50 credit.
2. **Danh sách vị trí tuyển dụng.** Mỗi dòng có số CV, số đạt, trạng thái xử lý.
3. **Tạo vị trí.** Dán JD → bấm "AI gợi ý tiêu chí" → HR sửa tiêu chí, trọng số, điều kiện lọc cứng (khu vực, số năm KN, bằng cấp) → lưu.
4. **Upload CV.** Kéo thả file/ZIP, hiện số credit sẽ trừ, thanh tiến độ, danh sách file lỗi kèm lý do.
5. **Bảng xếp hạng.** Cột: điểm, tên, số năm KN, kỹ năng chính, đạt/không đạt lọc cứng, trạng thái. Lọc theo điểm và trạng thái. Chọn nhiều dòng để shortlist hoặc loại. Nút xuất Excel.
6. **Chi tiết ứng viên** (panel bên phải). Bên trái là file CV gốc (xem PDF), bên phải là điểm từng tiêu chí kèm câu trích dẫn, tóm tắt, ghi chú của HR.
7. **Credit.** Số dư, lịch sử, hướng dẫn chuyển khoản (MVP cộng credit bằng tay).

## 4. Cấu trúc thư mục

```
miniHRM/
├── docs/
├── backend/
│   ├── pyproject.toml
│   ├── alembic/
│   ├── app/
│   │   ├── main.py            # FastAPI app
│   │   ├── config.py          # đọc biến môi trường
│   │   ├── db.py, models.py
│   │   ├── api/               # router theo nhóm: auth, jobs, candidates, credits
│   │   ├── modules/           # ingest, extract, redact, parse_score, dedupe, export, credits
│   │   ├── ai/                # client LiteLLM, prompt, schema JSON, ghi ai_calls
│   │   └── worker.py          # vòng lặp lấy task từ bảng tasks
│   └── tests/
├── frontend/
│   ├── package.json
│   └── src/ (pages, components, api)
├── deploy/
│   ├── docker-compose.yml
│   └── Caddyfile
└── .env.example               # DEEPSEEK_API_KEY, MISTRAL_API_KEY, DATABASE_URL, PII_KEY...
```

## 5. Việc cần chuẩn bị trên máy

- Đã cài: `uv` 0.14 và Python 3.12.16 (qua uv), PostgreSQL 16 chạy bằng `brew services`. Đã tạo DB `minihrm` và `minihrm_test`.
- Máy còn Postgres 14 (đang tắt). Lệnh `psql` mặc định trỏ vào bản 14, nên dùng `/opt/homebrew/opt/postgresql@16/bin/psql`.
- Chưa có Docker. Khi cần chạy thử `docker compose` thì cài OrbStack hoặc Docker Desktop.
- LibreOffice (chỉ để đọc file .doc cũ): `brew install --cask libreoffice`, có thể bỏ qua ở bước đầu.
- API key DeepSeek (bắt buộc), Mistral (dự phòng, không bắt buộc).

## 6. Trạng thái code (bản MVP đầu tiên)

Đã làm:
- Backend đủ API ở mục 1, worker 8 luồng, migration đầu tiên, 40 test (Postgres thật, AI giả lập).
- Upload file lẻ và ZIP (giải nén trong worker, chống zip bomb và đường dẫn `..`), bỏ file trùng theo sha256.
- Đọc PDF có text bằng pypdfium2, DOCX bằng python-docx. PDF scan, ảnh, DOC, text lỗi font TCVN3/VNI thì gọi DeepSeek OCR, lỗi thì sang Mistral OCR (nếu có key).
- Che tên, email, SĐT, địa chỉ, ngày sinh, link mạng xã hội trước khi gửi LLM. Lưu mã hóa (Fernet) và hash (HMAC) để tìm trùng.
- Một lần gọi DeepSeek Flash (tắt thinking, JSON mode) để chuẩn hóa hồ sơ và chấm điểm. JSON sai thì gọi lại 1 lần, rồi sang model dự phòng nếu có.
- Câu trích dẫn được đối chiếu với text CV. Không tìm thấy nguyên văn thì điểm tiêu chí bị giới hạn tối đa 5.
- Credit: giữ chỗ cho CV đang chờ, trừ 1 credit khi xong. File hỏng, có mật khẩu hoặc không đọc được chữ vẫn bị trừ (đã tốn OCR). Lỗi do dịch vụ AI thì không trừ. Không trừ 2 lần khi worker chạy lại.
- Ghi mọi lần gọi OCR/LLM vào `ai_calls` kèm chi phí (tính giá giờ cao điểm DeepSeek).
- Frontend: đăng ký/đăng nhập, danh sách vị trí, tiêu chí (AI gợi ý + sửa tay), upload kéo thả, tiến độ, bảng xếp hạng có lọc/sắp xếp/chọn nhiều, chi tiết ứng viên xem CV gốc cạnh bằng chứng, xuất Excel, trang credit.

Khác so với kế hoạch ban đầu:
- Dùng pypdfium2 thay PyMuPDF vì PyMuPDF có giấy phép AGPL, không hợp với SaaS đóng mã.
- Chưa có LibreOffice: file `.doc` cũ gửi thẳng cho OCR (DeepSeek OCR nhận được DOC).
- Chưa đọc HEIC (ảnh iPhone). Người dùng cần đổi sang JPG.
- Chưa có tìm kiếm ngữ nghĩa, thanh toán VietQR, Google Sheets (giai đoạn 2).

Gọi LLM qua 9router (`https://vunph.click/v1`, combo `deepseek`):
- Đã chạy thật: gợi ý tiêu chí và chấm 2 CV (tiếng Việt, tiếng Anh) đều ra JSON hợp lệ, mỗi lần gọi 1,5–4 giây, tổng khoảng $0.0025 theo giá niêm yết DeepSeek. Hóa đơn thật tính theo router.
- Router không có OCR. File scan/ảnh vẫn cần `DEEPSEEK_API_KEY` (DeepSeek OCR) hoặc `MISTRAL_API_KEY`.
- Địa chỉ ứng viên giờ chỉ giữ lại tỉnh/thành (VD "[ADDRESS], TP HCM") để lọc khu vực vẫn chạy.

OCR (cập nhật):
- Mặc định đọc ảnh/PDF scan bằng model đọc ảnh qua router: Haiku 5.5, dự phòng GLM-5.3-Flash. Không cần key OCR riêng.
- PDF được đổi thành ảnh JPEG (tối đa 5 trang, cạnh dài 1600 px). Ảnh chụp điện thoại được xoay đúng chiều theo EXIF.
- PDF có lớp chữ bị dính từ ("professionalwith") giờ tự chuyển sang OCR.
- File .doc (Word cũ) báo "chưa hỗ trợ", không trừ credit. Muốn đọc .doc thì đặt `OCR_PROVIDER=deepseek_api` và có `DEEPSEEK_API_KEY`.
- Chạy thật 9 ảnh/PDF scan: 9/9 thành công, ~10 giây/file, ~$0.0006/file.

Chưa kiểm chứng:
- Chất lượng OCR và chấm điểm với CV thật: cần `DEEPSEEK_API_KEY` và chạy `tests/eval/run_eval.py`.
- Bộ che PII dựa trên regex. Tên viết ở chỗ lạ (không ở đầu CV, không có nhãn "Họ tên") có thể lọt. SĐT nước ngoài (không phải +84/0) chưa được che. Cần đo trên CV thật.
- `deploy/docker-compose.yml` chưa chạy thử vì máy chưa có Docker.
