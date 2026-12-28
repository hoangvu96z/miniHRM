# Mẫu ngẫu nhiên 50/97 CV (seed 42)

Ngành: Kế toán 18, IT 20, Marketing 12. Định dạng: en/image 4, en/pdf_text 23, vi/docx_text 14, vi/image 7, vi/photo 2.

| | Haiku 5.5 | GLM-5.3-Flash |
|---|---|---|
| Lỗi (sau khi gọi lại) | 0/50 | 0/50 |
| Phải gọi lại vì JSON sai | 0 / 100 lần chấm | 1 / 100 lần chấm |
| Điểm TB, JD đúng ngành | 34 | 33 |
| Điểm TB, JD khác ngành | 11 | 13 |
| Phân biệt đúng/khác ngành (AUC, 1.0 = hoàn hảo) | 0.903 | 0.919 |
| CV có điểm đúng ngành > khác ngành | 45/50 | 43/50 |
| OCR đúng chữ TB, tiếng Việt | 99.9% | 99.3% |
| OCR đúng chữ TB, tiếng Anh | 78.0% | 77.8% |
| OCR đúng chữ thấp nhất | 74.6% | 74.4% |
| Bằng chứng khớp nguyên văn CV | 98.9% | 92.0% |
| Thời gian TB / CV (OCR nếu có + 2 lần chấm) | 73.7s | 66.9s |
| Token suy nghĩ TB / CV | 0 | 4340 |
| Chi phí ước tính 1.000 CV (1 lần chấm, gồm OCR) | $1.52 | $2.54 |

| Nhóm | Haiku 5.5 đúng / khác ngành / AUC | GLM-5.3-Flash đúng / khác ngành / AUC |
|---|---|---|
| Tiếng Việt | 31 / 12 / 0.84 (n=23) | 31 / 14 / 0.85 (n=23) |
| Tiếng Anh | 37 / 10 / 0.96 (n=27) | 35 / 12 / 0.97 (n=27) |
| Ảnh (OCR) | 31 / 9 / 0.91 (n=13) | 32 / 12 / 0.91 (n=13) |
| Ảnh chụp mờ/nghiêng | 14 / 6 / 1.00 (n=2) | 16 / 11 / 0.62 (n=2) |
| Ngành IT | 18 / 14 / 0.70 (n=20) | 23 / 16 / 0.74 (n=20) |
| Ngành Kế toán | 52 / 11 / 1.00 (n=18) | 45 / 12 / 1.00 (n=18) |
| Ngành Marketing | 33 / 6 / 0.97 (n=12) | 31 / 9 / 0.94 (n=12) |

CV bị phân biệt kém nhất (điểm đúng ngành − khác ngành):
- GLM-5.3-Flash: vi_it_information-technology_17688766 (vi, docx_text): đúng 14, khác 38
- Haiku 5.5: vi_it_information-technology_17688766 (vi, docx_text): đúng 7, khác 31
- GLM-5.3-Flash: vi_mkt_digital-media_18442517 (vi, docx_text): đúng 16, khác 38
- Haiku 5.5: it_information-technology_24083609 (en, pdf_text): đúng 8, khác 17
- Haiku 5.5: vi_it_information-technology_19796840 (vi, docx_text): đúng 12, khác 21

## Ghi chú khi đọc số liệu

- **OCR tiếng Anh ~78% là lỗi đo, không phải lỗi model.** "Đáp án" lấy từ lớp chữ trong PDF gốc, mà lớp chữ của bộ dữ liệu này bị dính từ ("professionalwith", "atimelymanner"). Bản OCR của model có 662 từ, nhiều hơn đáp án (543 từ) vì tách từ đúng. Hệ quả cho app: PDF có lớp chữ dính từ hiện vẫn được coi là "đọc được" và không chuyển sang OCR. Cần thêm luật phát hiện từ dính.
- **Ngành IT phân biệt kém (AUC 0.70–0.74) là do dữ liệu.** JD là "Fullstack Developer", nhưng CV nhóm IT của bộ dữ liệu chủ yếu là quản lý IT, hỗ trợ kỹ thuật, quản trị mạng, không phải lập trình viên. Điểm đúng ngành thấp là hợp lý. CV bị ngược nhiều nhất (`vi_it_..._17688766`) là Giám đốc IT có bằng Cử nhân Kế toán, nên được JD kế toán chấm cao hơn.
- **Thời gian ~70 giây/CV** gồm OCR (nếu có) và 2 lần chấm, chạy 10 luồng song song qua router. Chạy tuần tự từng CV sẽ nhanh hơn mỗi lượt nhưng tổng thời gian lâu hơn.
- Báo cáo đủ 97 CV: `docs/eval-full-flow.md`.
