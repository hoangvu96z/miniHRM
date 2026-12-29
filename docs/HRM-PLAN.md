# miniHRM mở rộng: kế hoạch các phân hệ HR

Phần nền (đã làm, commit `7f077fa`): hồ sơ nhân viên dùng chung, vai trò (owner/hr/manager/employee),
hộp thư thông báo (email SMTP / Zalo ZNS / trong app), lịch chạy hằng ngày, tự nhận phân hệ ở backend và frontend.

## Các phân hệ

| Gói | Phân hệ | Thư mục backend / frontend | Chính | AI dùng cho |
|---|---|---|---|---|
| A | Phỏng vấn & thư mời | `features/interview` | Câu hỏi phỏng vấn theo lỗ hổng CV, mẫu email/Zalo mời phỏng vấn, offer letter, lịch phỏng vấn | Sinh câu hỏi, viết thư |
| A | Onboarding 7 ngày | `features/onboarding` | Mẫu checklist theo ngày, giao cho nhân viên mới, nhắc qua thông báo, quản lý nghiệm thu | Gợi ý checklist theo vị trí |
| B | Hợp đồng & nhắc hạn | `features/contracts` | Hợp đồng thử việc/xác định thời hạn/không thời hạn, nhắc 15 và 7 ngày trước hạn, nhắc sinh nhật | Không |
| B | Quét CCCD | `features/idcard` | Chụp CCCD, AI đọc rồi HR kiểm tra trước khi lưu vào hồ sơ (mã hóa) | Đọc ảnh CCCD |
| B | Hỏi đáp nội quy | `features/policy` | Tải nội quy PDF/DOCX ≤ 20 trang, nhân viên hỏi, trả lời kèm trích dẫn đoạn gốc | RAG nhẹ |
| C | Chấm công | `features/attendance` | Check-in theo WiFi (IP) / GPS, nhập Excel máy vân tay, ca làm, bảng công tháng | Không |
| C | Nghỉ phép | `features/leave` | Loại nghỉ, số ngày phép, đơn nghỉ / đi muộn, quản lý duyệt | Không |
| C | Bảng lương | `features/payroll` | Công thức mở, phụ cấp, khoản trừ, BHXH 10,5%, thuế TNCN lũy tiến, chốt kỳ, phiếu lương | Không tính tiền bằng AI |
| C | Trợ lý lương | trong `features/payroll` | Cảnh báo trước khi chốt, bản tin tháng, hỏi đáp số liệu, giải thích phiếu lương | Chỉ đọc số đã tính |
| D | KPI / OKR | `features/performance` | AI gợi ý KPI theo ngành và vị trí, kỳ đánh giá, tự đánh giá + quản lý, AI tổng hợp nhận xét | Gợi ý KPI, tổng hợp |
| D | Đào tạo (quiz) | `features/training` | Tải tài liệu, AI tạo 10 câu trắc nghiệm, giao bài, chấm tự động | Tạo câu hỏi |
| D | Phân tích nhân sự | `features/analytics` | Dashboard, cảnh báo nguy cơ nghỉ việc (luật từ dữ liệu chấm công/nghỉ), khảo sát ẩn danh + AI tóm tắt | Tóm tắt ý kiến |

## Nguyên tắc

- Tiền và ngày công tính 100% bằng code (Decimal, có test). AI chỉ đọc số đã tính.
- PII (tên, SĐT, CCCD) không gửi cho LLM trừ bước OCR ảnh CCCD (giống ngoại lệ OCR CV).
- Khảo sát ẩn danh không lưu người trả lời; chỉ hiện kết quả khi có ≥ 3 phản hồi.
- Mọi bảng có `company_id`, mọi truy vấn lọc theo công ty, test chứng minh công ty A không đọc được dữ liệu công ty B.

## Số liệu pháp lý dùng trong code (cần kế toán kiểm tra lại)

- BHXH/BHYT/BHTN người lao động: 8% + 1,5% + 1% = 10,5% lương đóng bảo hiểm ([EOR Vietnam](https://eorvietnam.vn/nl/vietnam-employment-glossary)).
- Thuế TNCN 2026: giảm trừ bản thân 15,5 triệu, người phụ thuộc 6,2 triệu, biểu lũy tiến 5 bậc 5%–35% ([Hapri](https://www.hapri.org/tools-financial/personal-income-tax-calc)). Các bậc để trong cấu hình, không viết cứng.
- Lương tối thiểu vùng thay đổi từ 01/01/2027 theo Nghị định 399/2026 ([vietnam.vn](https://www.vietnam.vn/en/thay-doi-quan-trong-ve-muc-dong-bao-hiem-khi-tang-luong-tu-2027)).

## Định giá đề xuất

- Gói Lọc CV: credit trả trước như hiện tại.
- Gói Vận hành HR: phí cố định theo công ty/tháng (không tính theo đầu người), mở hết phân hệ B, C.
- Add-on Hiệu suất & Đào tạo & Phân tích (gói D).

## Trạng thái sau tích hợp
Đã gộp các migration (head duy nhất `1d736d23bdac`), 128 test backend đạt, ruff/mypy/tsc/build/lint/vitest đạt.

| Phân hệ | Trạng thái | Ghi chú |
|---|---|---|
| Phỏng vấn & thư mời | Xong | Giờ phỏng vấn giả định trình duyệt ở múi giờ VN. Zalo cần cấu hình ZNS, nếu không tin ở trạng thái `skipped`. |
| Onboarding 7 ngày | Xong | |
| Hợp đồng & nhắc hạn | Xong | |
| Quét CCCD | Xong một phần | Tách chữ bằng luật trong code (không dùng LLM vì có PII). Chưa hỗ trợ ảnh HEIC. |
| Hỏi đáp nội quy | Xong một phần | Chưa test PDF scan (OCR) và PDF quá 20 trang. Chưa trả lại file gốc. Tìm kiếm theo từ khóa, chưa hiểu từ đồng nghĩa. |
| Chấm công | Xong một phần | Chưa có màn hình gán ca (API đã có), mọi người dùng ca mặc định. |
| Nghỉ phép | Xong một phần | Lịch nghỉ là danh sách theo ngày, chưa có lưới tháng. |
| Bảng lương | Xong | Hằng số thuế/BHXH trong `calc.py` cần kế toán rà soát. |
| Trợ lý lương | Xong | Có văn bản dự phòng khi AI lỗi. |
| KPI / OKR | Xong | Chưa nhắc Zalo, chưa xuất Excel. |
| Đào tạo (quiz) | Xong | Chưa nhắc Zalo, chưa xuất Excel. |
| Phân tích nhân sự | Xong một phần | Đọc bảng `attendance_records`, `leave_requests`, `contracts` (đã khớp tên). Số người nghỉ việc lấy từ `extra.leave_date`. |
