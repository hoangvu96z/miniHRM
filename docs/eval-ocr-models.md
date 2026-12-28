# So sánh OCR + chấm điểm: Haiku 5.5 và GLM-5.3-Flash

10 CV giả (5 tiếng Việt, 5 tiếng Anh), render thành ảnh. Gọi qua 9router. Chi phí ước tính theo giá niêm yết (Haiku 5.5: $0.10/$0.50, GLM-5.3-Flash: $0.15/$0.50 mỗi 1M token).

Ghi chú sau khi chạy:
- Cột "Năm KN (thật)" trong lần chạy này dùng số kỳ vọng sai cho 6 CV (chỉ tính năm làm kế toán). Tính lại tổng thời gian đi làm đến 12/2026 thì cả hai model đều lệch không quá 1 năm ở mọi CV. Số kỳ vọng đã sửa trong `fake_cvs.py`.
- Lỗi JSON của Haiku ở en07 là ngẫu nhiên: chạy lại 4/4 lần đều OK. App đã tự gọi lại 1 lần khi JSON lỗi.
- vi05 (sinh viên mới ra trường) được ~48 điểm vì có MISA, thuế, bằng kế toán, TOEIC. Lọc cứng "tối thiểu 2 năm" loại đúng.

## Từng CV

| CV | Kỳ vọng | Model | OCR đúng | Điểm | Năm KN (thật) | Lọc cứng (kỳ vọng) | Bằng chứng khớp | Thời gian | Chi phí |
|---|---|---|---|---|---|---|---|---|---|
| vi01_strong_2col | strong | Haiku 5.5 | 100.0% | 85 | 6.4 (6.4) | Đạt (Đạt) | 5/5 | 21.4s | $0.00121 |
| vi01_strong_2col | strong | GLM-5.3-Flash | 100.0% | 96 | 6.4 (6.4) | Đạt (Đạt) | 5/5 | 24.4s | $0.00170 |
| vi02_medium_photo | medium | Haiku 5.5 | 100.0% | 28 | 4.7 (3.2) | Đạt (Đạt) | 2/2 | 22.5s | $0.00114 |
| vi02_medium_photo | medium | GLM-5.3-Flash | 100.0% | 31 | 4.7 (3.2) | Đạt (Đạt) | 2/2 | 19.8s | $0.00198 |
| vi03_weak_1col | weak | Haiku 5.5 | 100.0% | 5 | 3.0 (2.0) | Không (Không) | 1/1 | 23.7s | $0.00110 |
| vi03_weak_1col | weak | GLM-5.3-Flash | 98.6% | 0 | 2.9 (2.0) | Không (Không) | 1/1 | 28.2s | $0.00206 |
| vi04_strong_hanoi_blur | strong | Haiku 5.5 | 100.0% | 84 | 5.3 (4.5) | Không (Không) | 5/5 | 18.1s | $0.00120 |
| vi04_strong_hanoi_blur | strong | GLM-5.3-Flash | 98.8% | 88 | 5.4 (4.5) | Không (Không) | 4/5 | 33.5s | $0.00207 |
| vi05_fresh_canva | weak | Haiku 5.5 | 100.0% | 48 | 0.5 (0.5) | Không (Không) | 5/5 | 36.1s | $0.00114 |
| vi05_fresh_canva | weak | GLM-5.3-Flash | 100.0% | 49 | 0.5 (0.5) | Không (Không) | 5/5 | 19.1s | $0.00195 |
| en06_strong_2col | strong | Haiku 5.5 | 100.0% | 89 | 9.5 (7.5) | Đạt (Đạt) | 5/5 | 27.3s | $0.00123 |
| en06_strong_2col | strong | GLM-5.3-Flash | 100.0% | 100 | 9.5 (7.5) | Đạt (Đạt) | 5/5 | 55.2s | $0.00171 |
| en07_medium_1col | medium | Haiku 5.5 | 100% | LỖI: JSONDecodeError: Expecting value: line 1 column 1 (char 0) | | | | | |
| en07_medium_1col | medium | GLM-5.3-Flash | 100.0% | 45 | 4.0 (3.0) | Đạt (Đạt) | 3/3 | 27.8s | $0.00232 |
| en08_weak_photo | weak | Haiku 5.5 | 100.0% | 0 | 7.0 (5.0) | Đạt (Đạt) | 2/2 | 19.3s | $0.00110 |
| en08_weak_photo | weak | GLM-5.3-Flash | 100.0% | 0 | 7.0 (5.0) | Đạt (Đạt) | 1/1 | 24.4s | $0.00181 |
| en09_bilingual | medium | Haiku 5.5 | 100.0% | 69 | 3.1 (2.6) | Đạt (Đạt) | 5/5 | 22.1s | $0.00124 |
| en09_bilingual | medium | GLM-5.3-Flash | 100.0% | 84 | 3.2 (2.6) | Đạt (Đạt) | 5/5 | 38.9s | $0.00163 |
| en10_strong_lowres | strong | Haiku 5.5 | 100.0% | 81 | 10.0 (10.0) | Đạt (Đạt) | 5/5 | 20.7s | $0.00114 |
| en10_strong_lowres | strong | GLM-5.3-Flash | 100.0% | 90 | 10.0 (10.0) | Đạt (Đạt) | 5/5 | 18.5s | $0.00168 |

## Tổng hợp

| Model | OCR đúng (TB) | JSON hợp lệ | Lọc cứng đúng | Năm KN lệch ≤1 | TB điểm mạnh / vừa / yếu | Thời gian TB | Token suy nghĩ | Chi phí / CV |
|---|---|---|---|---|---|---|---|---|
| Haiku 5.5 | 100.0% | 9/10 | 9/9 | 6/9 | 85 / 48 / 18 | 23.1s | 0 | $0.00117 |
| GLM-5.3-Flash | 99.7% | 10/10 | 10/10 | 7/10 | 94 / 54 / 16 | 29.0s | 9715 | $0.00189 |
