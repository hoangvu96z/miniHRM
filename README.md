# miniHRM

Lọc CV bằng AI cho công ty nhỏ ở Việt Nam. Kế hoạch: [docs/PLAN.md](docs/PLAN.md). Kiến trúc: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Chạy trên máy dev

Cần: `uv`, Node 20+, PostgreSQL 16 đang chạy (`brew services start postgresql@16`), DB `minihrm` và `minihrm_test`.

```bash
cp .env.example .env        # điền PII_KEY, PII_HMAC_KEY, DEEPSEEK_API_KEY
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000   # terminal 1
uv run python -m app.worker                        # terminal 2
cd ../frontend
npm install
npm run dev                                         # terminal 3, mở http://localhost:5173
```

Cần `LLM_API_BASE` + `LLM_API_KEY` (9router) cho cả chấm điểm và OCR ảnh. Thiếu thì CV báo lỗi "Dịch vụ AI đang lỗi" và không bị trừ credit.

Cộng credit bằng tay (giai đoạn thử nghiệm):

```bash
/opt/homebrew/opt/postgresql@16/bin/psql -d minihrm -c "
  with c as (select id from companies where name = 'Tên công ty')
  insert into credit_ledger (company_id, delta, reason, note) select id, 300, 'topup', 'Chuyển khoản 99.000đ' from c;
  update companies set credit_balance = credit_balance + 300 where name = 'Tên công ty';"
```

## Phân hệ HR
Xem trạng thái từng phân hệ ở `docs/HRM-PLAN.md`. Sau khi kéo code mới, chạy `cd backend && uv run alembic upgrade head` (chỉ còn một head). Các job hằng ngày (nhắc hợp đồng, onboarding) chạy trong worker: `uv run python -m app.worker`. Email và Zalo cần cấu hình SMTP/ZNS trong `.env`, nếu không tin được bỏ qua.

## Kiểm tra

```bash
cd backend && uv run ruff check . && uv run mypy app && uv run pytest
cd frontend && npm run lint && npm run build && npm test
```

Thử với CV thật và API thật (tốn tiền, CV không được commit):

```bash
cd backend && uv run python -m tests.eval.run_eval ~/cv-mau ~/jd.txt
```

## Deploy

`deploy/docker-compose.yml` + `deploy/Caddyfile` cho 1 VPS. Build frontend (`npm run build`) trước. Chưa chạy thử vì máy dev chưa có Docker.
