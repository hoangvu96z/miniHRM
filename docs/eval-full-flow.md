# Đánh giá đủ luồng: Haiku 5.5 và GLM-5.3-Flash

Dữ liệu:
- **JD thật** từ [VietJobs](https://github.com/VinNLP/VietJobs) (MIT): IT: *Fullstack Developer - Hồ Chí Minh*, Kế toán: *Nhân Viên Kế Toán Tổng Hợp - Hồ Chí Minh*, Marketing: *Chuyên Viên Digital Marketing - Hồ Chí Minh*.
- **CV công khai** từ [Resume Dataset](https://huggingface.co/datasets/opensporks/resumes) (CC0): 51 CV tiếng Anh giữ nguyên, 46 CV dịch sang tiếng Việt (đổi tên công ty/trường sang Việt Nam, thêm SĐT/email giả) bằng DeepSeek.
- Định dạng: PDF có chữ 42, DOCX 25, ảnh sạch 21, ảnh chụp nghiêng/mờ 9. CV tiếng Việt dạng ảnh có 3 bố cục: 2 cột, Canva, 1 cột.
- Mỗi CV chấm 2 lần: với JD đúng ngành và với 1 JD khác ngành. Tiêu chí do chính model đó gợi ý từ JD.
- Chi phí ước tính theo giá niêm yết (Haiku 5.5 $0.10/$0.50, GLM-5.3-Flash $0.15/$0.50 mỗi 1M token).

## Tổng hợp

| | Haiku 5.5 | GLM-5.3-Flash |
|---|---|---|
| Lỗi (sau khi gọi lại) | 1/97 CV | 1/97 CV |
| Phải gọi lại vì JSON sai | 0 lần / 194 lần chấm | 3 lần / 194 lần chấm |
| Điểm TB, JD đúng ngành | 34 | 32 |
| Điểm TB, JD khác ngành | 11 | 13 |
| Phân biệt đúng/khác ngành (AUC) | 0.917 | 0.894 |
| CV mà điểm đúng ngành > khác ngành | 88/96 | 82/96 |
| OCR đúng chữ TB, CV tiếng Việt | 99.9% | 89.4% |
| OCR đúng chữ TB, CV tiếng Anh | 78.3% | 78.2% |
| OCR đúng chữ thấp nhất | 74.6% | 0.0% |
| Bằng chứng khớp nguyên văn | 98.7% | 91.9% |
| Thời gian TB / CV (OCR + 2 lần chấm) | 78.9s | 76.1s |
| Token suy nghĩ TB / CV | 0 | 4774 |
| Chi phí TB / CV (2 lần chấm) | $0.00315 | $0.00533 |
| Chi phí ước tính 1.000 CV (1 lần chấm) | $1.57 | $2.66 |

## Theo ngôn ngữ và định dạng

| Nhóm | Model | Số CV | Điểm đúng ngành | Điểm khác ngành | AUC | Lỗi |
|---|---|---|---|---|---|---|
| Tiếng Việt | Haiku 5.5 | 46 | 33 | 11 | 0.874 | 1 |
| Tiếng Việt | GLM-5.3-Flash | 46 | 30 | 13 | 0.828 | 1 |
| Tiếng Anh | Haiku 5.5 | 51 | 35 | 10 | 0.958 | 0 |
| Tiếng Anh | GLM-5.3-Flash | 51 | 34 | 12 | 0.947 | 0 |
| Ảnh / ảnh chụp (OCR) | Haiku 5.5 | 30 | 35 | 8 | 0.952 | 1 |
| Ảnh / ảnh chụp (OCR) | GLM-5.3-Flash | 30 | 32 | 11 | 0.887 | 1 |
| PDF / DOCX có chữ | Haiku 5.5 | 67 | 34 | 12 | 0.906 | 0 |
| PDF / DOCX có chữ | GLM-5.3-Flash | 67 | 32 | 13 | 0.897 | 0 |
| Ngành IT | Haiku 5.5 | 34 | 18 | 14 | 0.710 | 0 |
| Ngành IT | GLM-5.3-Flash | 34 | 23 | 17 | 0.691 | 0 |
| Ngành Kế toán | Haiku 5.5 | 35 | 52 | 11 | 1.000 | 0 |
| Ngành Kế toán | GLM-5.3-Flash | 35 | 43 | 11 | 0.971 | 0 |
| Ngành Marketing | Haiku 5.5 | 28 | 31 | 6 | 0.981 | 1 |
| Ngành Marketing | GLM-5.3-Flash | 28 | 29 | 9 | 0.936 | 1 |

## Hai model có xếp hạng giống nhau không

- IT: tương quan thứ hạng Spearman = 0.78; top 5 trùng 5/5 CV.
- Kế toán: tương quan thứ hạng Spearman = 0.80; top 5 trùng 2/5 CV.
- Marketing: tương quan thứ hạng Spearman = 0.72; top 5 trùng 3/5 CV.

## Tiêu chí model gợi ý từ JD

**IT** (Fullstack Developer - Hồ Chí Minh)
- Haiku 5.5: Kinh nghiệm phát triển phần mềm (bắt buộc, 5); Java và SpringBoot (bắt buộc, 5); Microservice, CI/CD, container (bắt buộc, 4); Cơ sở dữ liệu SQL và NoSQL (bắt buộc, 4); Framework frontend (bắt buộc, 3); Bằng cấp CNTT (bắt buộc, 3); Tiếng Anh đọc viết cơ bản (bắt buộc, 2); Hệ thống Message Queue (ưu tiên, 3); Xử lý cache và job (ưu tiên, 2); Kinh nghiệm tài chính, ngân hàng (ưu tiên, 3). Lọc cứng: KN ≥ 3.0, khu vực ['Hồ Chí Minh'], bằng —.
- GLM-5.3-Flash: Java core và Spring Boot (bắt buộc, 5); Cơ sở dữ liệu SQL và NoSQL (bắt buộc, 4); Triển khai Cloud Native (bắt buộc, 4); Framework frontend Angular/React (bắt buộc, 4); Bằng đại học CNTT hoặc chứng chỉ tương đương (bắt buộc, 4); Công cụ quản trị phát triển phần mềm (bắt buộc, 3); Tiếng Anh cơ bản (bắt buộc, 3); Kinh nghiệm ngành tài chính/ngân hàng (ưu tiên, 4); Message Queue, cache, job (ưu tiên, 3); Quản lý và dẫn dắt nhóm (bắt buộc, 3). Lọc cứng: KN ≥ 3.0, khu vực ['Hồ Chí Minh'], bằng bachelor.

**Kế toán** (Nhân Viên Kế Toán Tổng Hợp - Hồ Chí Minh)
- Haiku 5.5: Bằng cấp chuyên ngành kế toán (bắt buộc, 4); Kinh nghiệm kế toán 2 năm (bắt buộc, 5); Kinh nghiệm công ty sản xuất, thương mại, thực phẩm (ưu tiên, 2); Nắm chuẩn mực và quy định kế toán (bắt buộc, 4); Sử dụng phần mềm MISA (bắt buộc, 4); Thành thạo tin học văn phòng (bắt buộc, 3); Phân tích và tổng hợp số liệu (bắt buộc, 3); Giao tiếp, đàm phán công nợ (bắt buộc, 2); Hiểu biết ngành yến sào (ưu tiên, 2). Lọc cứng: KN ≥ 2.0, khu vực ['Hồ Chí Minh'], bằng college.
- GLM-5.3-Flash: Tốt nghiệp chuyên ngành Kế toán/Tài chính (bắt buộc, 5); Kinh nghiệm Kế toán tổng hợp hoặc Kế toán công nợ (ưu tiên, 4); Kinh nghiệm ngành thực phẩm (ưu tiên, 2); Nắm chuẩn mực kế toán và pháp luật Việt Nam (bắt buộc, 4); Đã dùng phần mềm MISA (bắt buộc, 4); Thành thạo tin học văn phòng (bắt buộc, 2); Kỹ năng phân tích, tổng hợp số liệu (bắt buộc, 3); Kỹ năng giao tiếp, đàm phán công nợ (bắt buộc, 3); Hiểu biết ngành yến sào (ưu tiên, 2); Làm việc độc lập và nhóm (bắt buộc, 2). Lọc cứng: KN ≥ 2.0, khu vực ['Hồ Chí Minh'], bằng college.

**Marketing** (Chuyên Viên Digital Marketing - Hồ Chí Minh)
- Haiku 5.5: Bằng đại học trở lên (bắt buộc, 4); Kinh nghiệm chạy quảng cáo 2 năm (bắt buộc, 5); Công cụ phân tích và quảng cáo (bắt buộc, 4); Quản lý ngân sách và tối ưu hiệu quả (bắt buộc, 4); Hiểu biết SEO, SEM, Email và CRM (bắt buộc, 3); Phần mềm chỉnh sửa ảnh hoặc video (bắt buộc, 3); Giao tiếp và làm việc nhóm (bắt buộc, 2); Kinh nghiệm trong môi trường giáo dục (ưu tiên, 3). Lọc cứng: KN ≥ 2.0, khu vực ['Hồ Chí Minh'], bằng bachelor.
- GLM-5.3-Flash: Kinh nghiệm chạy quảng cáo digital (bắt buộc, 5); Tốt nghiệp đại học chuyên ngành phù hợp (bắt buộc, 4); Biết các công cụ Digital Marketing (bắt buộc, 4); Thành thạo công cụ phân tích dữ liệu (bắt buộc, 4); Kinh nghiệm quản lý ngân sách và tối ưu hiệu quả (bắt buộc, 3); Kỹ năng chỉnh sửa ảnh/video (bắt buộc, 3); Hiểu biết sâu về SEO/SEM và các kênh digital (bắt buộc, 3); Kỹ năng giao tiếp, làm việc nhóm và tổ chức công việc (bắt buộc, 3); Kinh nghiệm trong môi trường giáo dục (ưu tiên, 2). Lọc cứng: KN ≥ 2.0, khu vực ['Hồ Chí Minh'], bằng bachelor.

## Từng CV

| CV | Ngành | Ngôn ngữ | Định dạng | Haiku 5.5: đúng / khác / OCR | GLM-5.3-Flash: đúng / khác / OCR |
|---|---|---|---|---|---|
| acc_accountant_11759079 | Kế toán | en | pdf_text | 54 / 15 / — | 40 / 14 / — |
| acc_accountant_12338274 | Kế toán | en | pdf_text | 53 / 16 / — | 49 / 11 / — |
| acc_accountant_12802330 | Kế toán | en | pdf_text | 62 / 9 / — | 51 / 13 / — |
| acc_accountant_14449423 | Kế toán | en | pdf_text | 51 / 13 / — | 47 / 13 / — |
| acc_accountant_16237710 | Kế toán | en | pdf_text | 40 / 8 / — | 24 / 12 / — |
| acc_accountant_18569929 | Kế toán | en | pdf_text | 57 / 8 / — | 48 / 10 / — |
| acc_accountant_20253563 | Kế toán | en | image | 50 / 6 / 83% | 50 / 5 / 82% |
| acc_accountant_22465498 | Kế toán | en | pdf_text | 56 / 6 / — | 43 / 7 / — |
| acc_accountant_23246831 | Kế toán | en | pdf_text | 36 / 13 / — | 33 / 12 / — |
| acc_accountant_23438112 | Kế toán | en | pdf_text | 55 / 12 / — | 35 / 8 / — |
| acc_accountant_23734441 | Kế toán | en | image | 59 / 9 / 76% | 45 / 11 / 76% |
| acc_accountant_24703009 | Kế toán | en | pdf_text | 53 / 15 / — | 42 / 11 / — |
| acc_accountant_26065877 | Kế toán | en | pdf_text | 56 / 11 / — | 40 / 14 / — |
| acc_accountant_27573855 | Kế toán | en | pdf_text | 57 / 9 / — | 54 / 7 / — |
| acc_accountant_28298773 | Kế toán | en | pdf_text | 62 / 9 / — | 52 / 13 / — |
| acc_accountant_31602598 | Kế toán | en | pdf_text | 58 / 11 / — | 49 / 10 / — |
| acc_accountant_34816637 | Kế toán | en | pdf_text | 51 / 6 / — | 40 / 7 / — |
| acc_accountant_42487883 | Kế toán | en | image | 54 / 4 / 75% | 44 / 14 / 74% |
| vi_acc_accountant_10554236 | Kế toán | vi | docx_text | 30 / 9 / — | 24 / 8 / — |
| vi_acc_accountant_13294301 | Kế toán | vi | photo | 57 / 4 / 100% | 52 / 9 / 99% |
| vi_acc_accountant_14055988 | Kế toán | vi | image | 57 / 20 / 100% | 50 / 19 / 100% |
| vi_acc_accountant_14496667 | Kế toán | vi | docx_text | 47 / 14 / — | 29 / 16 / — |
| vi_acc_accountant_15592167 | Kế toán | vi | docx_text | 62 / 8 / — | 52 / 6 / — |
| vi_acc_accountant_17556527 | Kế toán | vi | photo | 50 / 9 / 100% | 0 / 0 / 0% |
| vi_acc_accountant_19446337 | Kế toán | vi | docx_text | 61 / 16 / — | 66 / 14 / — |
| vi_acc_accountant_20624984 | Kế toán | vi | image | 40 / 8 / 100% | 47 / 10 / 99% |
| vi_acc_accountant_21763056 | Kế toán | vi | image | 61 / 8 / 100% | 46 / 5 / 99% |
| vi_acc_accountant_25067742 | Kế toán | vi | docx_text | 47 / 6 / — | 37 / 10 / — |
| vi_acc_accountant_25547145 | Kế toán | vi | docx_text | 27 / 5 / — | 22 / 8 / — |
| vi_acc_accountant_25862026 | Kế toán | vi | image | 62 / 12 / 100% | 65 / 13 / 100% |
| vi_acc_accountant_28939941 | Kế toán | vi | docx_text | 29 / 23 / — | 32 / 22 / — |
| vi_acc_accountant_29456173 | Kế toán | vi | docx_text | 63 / 16 / — | 62 / 16 / — |
| vi_acc_accountant_30304575 | Kế toán | vi | photo | 61 / 9 / 99% | 61 / 10 / 99% |
| vi_acc_accountant_36425270 | Kế toán | vi | docx_text | 54 / 10 / — | 50 / 13 / — |
| vi_acc_accountant_38847011 | Kế toán | vi | docx_text | 46 / 20 / — | 38 / 16 / — |
| it_information-technology_10553553 | IT | en | image | 18 / 12 / 81% | 27 / 17 / 81% |
| it_information-technology_10840430 | IT | en | pdf_text | 20 / 14 / — | 19 / 20 / — |
| it_information-technology_11957080 | IT | en | pdf_text | 19 / 17 / — | 30 / 19 / — |
| it_information-technology_14789139 | IT | en | pdf_text | 30 / 13 / — | 37 / 16 / — |
| it_information-technology_15651486 | IT | en | pdf_text | 15 / 13 / — | 25 / 16 / — |
| it_information-technology_17111768 | IT | en | pdf_text | 21 / 17 / — | 26 / 20 / — |
| it_information-technology_18159866 | IT | en | pdf_text | 27 / 17 / — | 32 / 0 / — |
| it_information-technology_20674668 | IT | en | image | 38 / 11 / 78% | 36 / 14 / 78% |
| it_information-technology_22776912 | IT | en | pdf_text | 32 / 19 / — | 40 / 20 / — |
| it_information-technology_23864648 | IT | en | pdf_text | 24 / 10 / — | 30 / 17 / — |
| it_information-technology_24083609 | IT | en | pdf_text | 8 / 17 / — | 7 / 12 / — |
| it_information-technology_24913648 | IT | en | pdf_text | 14 / 9 / — | 23 / 12 / — |
| it_information-technology_26480367 | IT | en | pdf_text | 13 / 13 / — | 12 / 21 / — |
| it_information-technology_28672970 | IT | en | image | 18 / 14 / 78% | 20 / 18 / 77% |
| it_information-technology_30223363 | IT | en | pdf_text | 30 / 16 / — | 41 / 19 / — |
| it_information-technology_32959732 | IT | en | pdf_text | 20 / 18 / — | 24 / 19 / — |
| it_information-technology_35325329 | IT | en | pdf_text | 18 / 6 / — | 18 / 14 / — |
| it_information-technology_37242217 | IT | en | pdf_text | 32 / 11 / — | 37 / 14 / — |
| vi_it_information-technology_10089434 | IT | vi | photo | 21 / 12 / 100% | 22 / 16 / 99% |
| vi_it_information-technology_12635195 | IT | vi | docx_text | 16 / 7 / — | 20 / 15 / — |
| vi_it_information-technology_13405733 | IT | vi | docx_text | 19 / 17 / — | 29 / 19 / — |
| vi_it_information-technology_17688766 | IT | vi | docx_text | 7 / 31 / — | 14 / 38 / — |
| vi_it_information-technology_18301617 | IT | vi | image | 12 / 14 / 100% | 25 / 17 / 99% |
| vi_it_information-technology_19796840 | IT | vi | docx_text | 12 / 21 / — | 15 / 14 / — |
| vi_it_information-technology_20024870 | IT | vi | docx_text | 21 / 18 / — | 20 / 17 / — |
| vi_it_information-technology_21283365 | IT | vi | image | 15 / 15 / 100% | 24 / 15 / 99% |
| vi_it_information-technology_25905275 | IT | vi | docx_text | 7 / 16 / — | 14 / 20 / — |
| vi_it_information-technology_26801767 | IT | vi | image | 17 / 13 / 100% | 22 / 24 / 99% |
| vi_it_information-technology_27372171 | IT | vi | docx_text | 12 / 11 / — | 7 / 14 / — |
| vi_it_information-technology_27770859 | IT | vi | image | 6 / 11 / 100% | 15 / 10 / 99% |
| vi_it_information-technology_29051656 | IT | vi | photo | 14 / 7 / 100% | 13 / 16 / 100% |
| vi_it_information-technology_39413067 | IT | vi | photo | 13 / 12 / 100% | 14 / 19 / 99% |
| vi_it_information-technology_41344156 | IT | vi | docx_text | 17 / 11 / — | 19 / 21 / — |
| vi_it_information-technology_51363762 | IT | vi | docx_text | 18 / 7 / — | 14 / 15 / — |
| mkt_digital-media_11677012 | Marketing | en | pdf_text | 19 / 5 / — | 17 / 5 / — |
| mkt_digital-media_13503650 | Marketing | en | pdf_text | 12 / 5 / — | 14 / 11 / — |
| mkt_digital-media_14556869 | Marketing | en | pdf_text | 33 / 6 / — | 30 / 4 / — |
| mkt_digital-media_15226699 | Marketing | en | pdf_text | 13 / 10 / — | 16 / 9 / — |
| mkt_digital-media_16509761 | Marketing | en | pdf_text | 35 / 10 / — | 33 / 10 / — |
| mkt_digital-media_19444529 | Marketing | en | pdf_text | 35 / 7 / — | 43 / 8 / — |
| mkt_digital-media_20490741 | Marketing | en | pdf_text | 16 / 5 / — | 16 / 15 / — |
| mkt_digital-media_25038571 | Marketing | en | pdf_text | 34 / 4 / — | 39 / 8 / — |
| mkt_digital-media_27921561 | Marketing | en | pdf_text | 35 / 10 / — | 34 / 13 / — |
| mkt_digital-media_28679359 | Marketing | en | pdf_text | 68 / 6 / — | 64 / 12 / — |
| mkt_digital-media_34583750 | Marketing | en | pdf_text | 37 / 7 / — | 33 / 7 / — |
| mkt_public-relations_14536764 | Marketing | en | image | 20 / 8 / 79% | 18 / 12 / 79% |
| mkt_public-relations_21549195 | Marketing | en | pdf_text | 30 / 5 / — | 31 / 6 / — |
| mkt_public-relations_23631724 | Marketing | en | image | 28 / 5 / 78% | 31 / 11 / 78% |
| mkt_public-relations_28975482 | Marketing | en | image | 26 / 8 / 79% | 21 / 11 / 79% |
| vi_mkt_digital-media_10005171 | Marketing | vi | image | 45 / 2 / 100% | 33 / 5 / 99% |
| vi_mkt_digital-media_17432318 | Marketing | vi | image | 42 / 5 / 100% | 52 / 8 / 99% |
| vi_mkt_digital-media_18442517 | Marketing | vi | docx_text | 23 / 32 / — | 16 / 38 / — |
| vi_mkt_digital-media_22706174 | Marketing | vi | docx_text | 44 / 2 / — | 48 / 4 / — |
| vi_mkt_digital-media_24574164 | Marketing | vi | docx_text | 28 / 7 / — | 26 / 8 / — |
| vi_mkt_digital-media_26160200 | Marketing | vi | docx_text | 40 / 8 / — | 40 / 10 / — |
| vi_mkt_digital-media_30864828 | Marketing | vi | photo | 23 / 2 / 100% | 28 / 8 / 100% |
| vi_mkt_digital-media_31929166 | Marketing | vi | image | 36 / 2 / 100% | 40 / 5 / 100% |
| vi_mkt_public-relations_10070224 | Marketing | vi | photo | 48 / 0 / 100% | 0 / 0 / 0% |
| vi_mkt_public-relations_12237267 | Marketing | vi | photo | 15 / 1 / 100% | 19 / 2 / 99% |
| vi_mkt_public-relations_19072267 | Marketing | vi | docx_text | 28 / 2 / — | 18 / 7 / — |
| vi_mkt_public-relations_25413261 | Marketing | vi | image | LỖI | LỖI |
| vi_mkt_public-relations_51415089 | Marketing | vi | docx_text | 23 / 4 / — | 23 / 5 / — |

## Lỗi

- Haiku 5.5 vi_mkt_public-relations_25413261: APIError: litellm.APIError: APIError: OpenAIException - Error code: 413
- GLM-5.3-Flash vi_mkt_public-relations_25413261: APIError: litellm.APIError: APIError: OpenAIException - Error code: 413
