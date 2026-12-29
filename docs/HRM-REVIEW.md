# Các phân hệ HR: phỏng vấn, onboarding, hợp đồng, CCCD, nội quy, chấm công, nghỉ phép, lương, KPI, đào tạo, phân tích

Diff `ca70d91...HEAD` (một commit `a390cfb`, 125 file, chỉ thêm mới) thêm 11 package dưới `backend/app/features/` cùng migration, test và giao diện. Mọi truy vấn đọc được đều lọc theo `company_id`. Các lời gọi LLM đều đi qua `redact` hoặc chỉ gửi mã nhân viên và số liệu tổng hợp. Chỉ có OCR CCCD và OCR nội quy nhận ảnh gốc. Các hằng số thuế đúng với khung 5 bậc 5/10/20/30/35% và mức giảm trừ 15,5 triệu / 6,2 triệu.

Watch for: (1) lương đóng BHXH không bị chặn trần 20 lần lương cơ sở, nên có thể tính dư bảo hiểm cho lương cao (likely, không chặn nhưng cần kế toán xác nhận); (2) duyệt phép không khoá dòng số dư nên hai lần duyệt đồng thời có thể vượt phép (possible); (3) ẩn danh khảo sát dựa vào không có cột thời gian và user, nhưng thứ tự chèn trong cùng transaction vẫn tương quan ở mức DB (possible, chỉ người có quyền truy cập DB).

**Verdict**: APPROVED

## High-level view

Cách ly công ty được giữ nhất quán: mọi service nhận `company_id` từ user hiện tại và lọc mọi bảng, kể cả khi tra theo id. Các `db.get(Employee, ...)` còn lại đều dùng id lấy từ dòng đã được lọc theo công ty. Đối tượng không thuộc quyền xem trả 404 (đánh giá, onboarding) hoặc 403 (chấm công nhân viên khác trong cùng công ty).

Phân quyền: hợp đồng, CCCD, hồ sơ lương, bảng lương, phỏng vấn, kết quả khảo sát đều là `HrDep`. Nhân viên chỉ đọc được phiếu lương của chính mình và chỉ ở bảng lương đã chốt. Đánh giá hiệu suất chỉ cho HR/owner, người quản lý trực tiếp và chính nhân viên đó. Câu trả lời đúng của quiz không lộ cho nhân viên trước khi nộp bài.

Tiền lương được tính bằng `Decimal` trong `payroll/calc.py`, làm tròn ROUND_HALF_UP về đồng, AI chỉ diễn giải số đã tính. Hằng số thuế và BHXH đã được tác giả đánh dấu cần kế toán rà soát.

Khảo sát ẩn danh tách bảng phản hồi (không có user, không có thời gian) khỏi bảng "đã tham gia", ẩn kết quả dưới 3 phản hồi, xáo trộn và redact ý kiến tự do trước khi gửi LLM.

Không có file nền tảng nào bị sửa ngoài `README.md` và `docs/HRM-PLAN.md`. Router và model được đăng ký mà không đụng `main.py`, `models.py`, `worker.py`.

<details>
<summary>Issues (6)</summary>

1. **Không có trần lương đóng BHXH** — `insurance = insurance_salary * 10.5%` không giới hạn, trong khi BHXH/BHYT có trần theo lương cơ sở và BHTN có trần theo lương tối thiểu vùng. Nhờ kế toán xác nhận, thêm trần nếu cần (likely, không chặn).
2. **Chia trước nhân sau khi tính lương theo công** — `base_salary / standard_days * actual_days` có thể lệch tối đa 1 đồng so với nhân trước chia sau. Cân nhắc đổi thứ tự (confirmed, không chặn).
3. **Hằng số thuế chưa được xác nhận** — `PIT_BRACKETS`, `PERSONAL_DEDUCTION`, `DEPENDANT_DEDUCTION` trong `payroll/calc.py` cần kế toán đối chiếu luật hiện hành trước khi dùng thật (confirmed, tác giả đã ghi chú).
4. **Số dư phép không khoá dòng** — `leave/service.py::decide` đọc `used_days` rồi cộng, không `FOR UPDATE`. Hai quản lý duyệt cùng lúc có thể vượt số ngày phép. Khoá dòng số dư khi duyệt (possible).
5. **Thứ tự chèn trong khảo sát** — `analytics/service.py::respond` ghi dòng tham gia và dòng phản hồi cùng transaction, có thể suy ra ai ghi dòng nào qua thứ tự vật lý nếu có người đọc trực tiếp DB. Chỉ ảnh hưởng người có quyền DB; có thể bỏ qua hoặc ghi chú trong tài liệu (possible).
6. **Tên khoản phụ cấp/khấu trừ gửi lên LLM** — `payroll/assistant.py::explain_payslip` gửi nguyên `name` của từng dòng do HR nhập. Nếu HR gõ tên người vào đó thì PII sẽ ra ngoài. Cho `redact` chạy trên tên dòng (possible).

</details>

<details>
<summary>Details</summary>

### Tính lương và thuế TNCN

`calc.compute` tính lương theo công, cộng phụ cấp, trừ bảo hiểm 10,5% (8% + 1,5% + 1%) trên `insurance_salary`, rồi tính thuế luỹ tiến trên thu nhập tính thuế = lương theo công + phụ cấp chịu thuế − bảo hiểm − giảm trừ bản thân − giảm trừ phụ thuộc, sàn 0. Các bậc 10/30/60/100 triệu với 5/10/20/30/35% khớp khung thuế mới. Khoản trừ định kỳ lấy sau thuế. Thực nhận không bị âm hoá: nếu khấu trừ lớn hơn thu nhập, `net_pay` có thể âm và không có cảnh báo riêng trong `calc`; bảng cảnh báo `compute_warnings` nên bắt trường hợp này.

Trần đóng bảo hiểm và thứ tự chia/nhân đã nêu trong danh sách Issues. Bảng lương đã chốt không tính lại được (`run_locked`) và phiếu lương cá nhân chỉ lấy từ bảng `locked`.

### Dữ liệu cá nhân gửi lên LLM

Phỏng vấn gửi hồ sơ ẩn danh đã tách từ bước chấm điểm cộng điểm yếu theo tiêu chí. Hỏi đáp lương thay tên nhân viên trong câu hỏi bằng mã rồi chạy `redact`, và chỉ gửi mã nhân viên cùng số liệu tổng hợp. Đánh giá hiệu suất redact văn bản tự do và thay tên nhân viên bằng `[NAME]`. Quiz và khảo sát redact trước khi gửi. CCCD tách chữ bằng luật trong code, chỉ OCR nhận ảnh, mọi trường lưu dạng `*_enc`. Điểm yếu duy nhất là tên khoản phụ cấp/khấu trừ do HR nhập (Issue 6).

### Khảo sát ẩn danh

Bảng `analytics_survey_responses` không có cột user, employee hay thời gian. Bảng `analytics_survey_participation` không liên kết tới dòng phản hồi. Kết quả bị ẩn dưới `MIN_RESPONSES = 3`, và ý kiến tự do chỉ lộ qua tóm tắt AI (bị xáo trộn, redact). Ngưỡng 3 khá thấp cho công ty nhỏ: với 3 phản hồi và một người cố tình, việc suy ngược điểm số vẫn dễ. Đây là lựa chọn sản phẩm, không chặn.

### Phân quyền đọc dữ liệu nhạy cảm

Hồ sơ lương, hợp đồng, CCCD là HR-only ở mọi route. Phiếu lương `/payslips/me` lọc theo `user.employee_id`. Đánh giá dùng `view_review`: nhân viên khác trả 404. Quản lý chỉ thấy nhân viên có `manager_id` trỏ tới mình. Chấm công `/timesheet/{employee_id}` trả 403 với nhân viên xem người khác (đúng cho cùng công ty).

### Phạm vi thay đổi

Chỉ thêm file mới trong `features/`, migration, test, frontend và hai file tài liệu. Không đụng file nền tảng nào. Migration có merge head `1d736d23bdac` hợp lý.

</details>

<details>
<summary>File map</summary>

- `backend/app/features/*`: 11 package mới (api, models, service).
- `backend/alembic/versions/*`: 11 migration và 1 migration merge.
- `backend/tests/features/*`: test cho từng phân hệ.
- `frontend/src/features/*`: trang giao diện cho từng phân hệ.
- `README.md`, `docs/HRM-PLAN.md`: thêm mục trạng thái.

Diff đầy đủ: `git diff ca70d91...HEAD`.

</details>


## Đã sửa sau rà soát
- Issue 1: thêm trần đóng bảo hiểm 20 × lương cơ sở (`BASE_SALARY_REFERENCE`, cần kế toán xác nhận con số).
- Issue 2: lương theo công nhân trước chia sau.
- Issue 4: khóa dòng số dư phép khi duyệt (`SELECT ... FOR UPDATE`).
- Issue 6: tên khoản phụ cấp/khấu trừ được che PII trước khi gửi AI.
- Còn lại: Issue 3 (kế toán đối chiếu hằng số thuế), Issue 5 (chỉ người có quyền DB, ghi nhận).
