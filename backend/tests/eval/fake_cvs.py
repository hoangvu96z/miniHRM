"""10 fake CVs (5 Vietnamese, 5 English) rendered as images. All names/contacts are invented.

Each CV has an expected level for the accountant JD in compare_models.py:
strong / medium / weak, plus expected hard-filter result.
"""

from dataclasses import dataclass, field

JD = (
    "Tuyển Kế toán tổng hợp làm việc tại TP HCM. Yêu cầu: tối thiểu 2 năm kinh nghiệm kế toán, "
    "thành thạo phần mềm MISA, kê khai thuế GTGT và quyết toán thuế TNDN, tốt nghiệp cao đẳng trở lên "
    "chuyên ngành kế toán. Ưu tiên ứng viên đọc hiểu tiếng Anh."
)

CRITERIA = [
    {"id": "tax", "name": "Kê khai thuế GTGT / quyết toán TNDN", "kind": "must", "weight": 5},
    {"id": "accounting_exp", "name": "Kinh nghiệm làm kế toán", "kind": "must", "weight": 4},
    {"id": "misa", "name": "Thành thạo MISA", "kind": "must", "weight": 3},
    {"id": "degree", "name": "Bằng kế toán (cao đẳng trở lên)", "kind": "nice", "weight": 2},
    {"id": "english", "name": "Tiếng Anh", "kind": "nice", "weight": 2},
]
HARD_FILTERS = {"min_years_experience": 2, "locations": ["Hồ Chí Minh"], "min_degree": "college"}


@dataclass
class FakeCv:
    key: str
    lang: str
    layout: str  # two_col | one_col | canva
    degrade: str  # clean | photo | lowres
    expected: str  # strong | medium | weak
    expected_pass: bool
    expected_years: float  # total work time as of 2026-12 (all jobs, not only accounting)
    left: list[str] = field(default_factory=list)  # sidebar (two_col) or header (others)
    right: list[str] = field(default_factory=list)


H = "#"  # lines starting with # are headings

CVS = [
    FakeCv(
        "vi01_strong_2col",
        "vi",
        "two_col",
        "clean",
        "strong",
        True,
        6.4,
        [
            "#NGUYỄN MINH ANH",
            "Kế toán tổng hợp",
            "",
            "#LIÊN HỆ",
            "0912 345 678",
            "minhanh.ng@example.com",
            "Quận 3, TP HCM",
            "",
            "#KỸ NĂNG",
            "• MISA, Excel nâng cao",
            "• Tiếng Anh: TOEIC 700",
        ],
        [
            "#KINH NGHIỆM",
            "#Kế toán tổng hợp — Công ty TNHH Phú Gia",
            "07/2020 – nay",
            "- Kê khai thuế GTGT hàng tháng, quyết toán thuế TNDN năm",
            "- Lập báo cáo tài chính trên MISA",
            "",
            "#HỌC VẤN",
            "Đại học Kinh tế TP HCM — Cử nhân Kế toán (2020)",
        ],
    ),
    FakeCv(
        "vi02_medium_photo",
        "vi",
        "one_col",
        "photo",
        "medium",
        True,
        4.8,
        [
            "#LÊ VĂN HÙNG",
            "Kế toán kho",
            "0987 111 222 | hung.le@example.com | Dĩ An, Bình Dương... nơi ở hiện tại: TP HCM",
        ],
        [
            "#KINH NGHIỆM LÀM VIỆC",
            "#Kế toán kho — Công ty CP Thép Việt (10/2023 – nay)",
            "- Theo dõi nhập xuất tồn trên phần mềm Fast",
            "- Đối chiếu công nợ nhà cung cấp",
            "#Nhân viên kho — Công ty Hòa Bình (03/2022 – 09/2023)",
            "- Kiểm kê hàng hóa",
            "#HỌC VẤN",
            "Cao đẳng Kinh tế Đối ngoại — Kế toán (2021)",
        ],
    ),
    FakeCv(
        "vi03_weak_1col",
        "vi",
        "one_col",
        "clean",
        "weak",
        False,
        3.0,
        [
            "#PHẠM THU TRANG",
            "Nhân viên bán hàng",
            "0909 333 444 | trang.pham@example.com | Quận 7, TP HCM",
        ],
        [
            "#MỤC TIÊU",
            "Trở thành trưởng cửa hàng thời trang.",
            "#KINH NGHIỆM",
            "#Nhân viên bán hàng — Cửa hàng Thời trang Mai (01/2025 – nay)",
            "- Tư vấn khách hàng, chốt đơn online",
            "#Thu ngân — Siêu thị Co.op (01/2024 – 12/2024)",
            "- Thu ngân, đóng ca",
            "#HỌC VẤN",
            "THPT Nguyễn Thị Minh Khai (2023)",
        ],
    ),
    FakeCv(
        "vi04_strong_hanoi_blur",
        "vi",
        "two_col",
        "photo",
        "strong",
        False,
        5.5,
        [
            "#ĐỖ THỊ HƯƠNG",
            "Kế toán thuế",
            "",
            "#LIÊN HỆ",
            "0868 555 666",
            "huong.do@example.com",
            "Cầu Giấy, Hà Nội",
            "",
            "#KỸ NĂNG",
            "• MISA SME",
            "• IELTS 6.5",
        ],
        [
            "#KINH NGHIỆM",
            "#Kế toán thuế — Công ty TNHH An Phát",
            "06/2022 – nay",
            "- Lập tờ khai thuế GTGT, TNCN hàng quý",
            "- Quyết toán thuế TNDN 2023, 2024",
            "#Kế toán viên — Công ty CP Hà Thành",
            "07/2021 – 05/2022",
            "- Hạch toán chi phí trên MISA",
            "",
            "#HỌC VẤN",
            "Học viện Tài chính — Cử nhân Kế toán (2021)",
        ],
    ),
    FakeCv(
        "vi05_fresh_canva",
        "vi",
        "canva",
        "clean",
        "weak",
        False,
        0.5,
        [
            "#VÕ HOÀNG NAM",
            "Sinh viên mới tốt nghiệp ngành Kế toán",
            "0933 777 888 · nam.vo@example.com · Thủ Đức, TP HCM",
        ],
        [
            "#THỰC TẬP",
            "#Thực tập sinh kế toán — Công ty Kiểm toán Sao Mai (01/2026 – 06/2026)",
            "- Hỗ trợ nhập chứng từ trên MISA",
            "- Hỗ trợ chuẩn bị hồ sơ kê khai thuế GTGT",
            "#HỌC VẤN",
            "Đại học Tôn Đức Thắng — Kế toán (2026), GPA 3.2",
            "#CHỨNG CHỈ",
            "TOEIC 650",
        ],
    ),
    FakeCv(
        "en06_strong_2col",
        "en",
        "two_col",
        "clean",
        "strong",
        True,
        9.5,
        [
            "#DAVID NGUYEN",
            "Senior Accountant",
            "",
            "#CONTACT",
            "+84 903 222 333",
            "david.ng@example.com",
            "District 1, Ho Chi Minh City",
            "",
            "#SKILLS",
            "• MISA, SAP B1, Excel",
            "• English: fluent",
        ],
        [
            "#EXPERIENCE",
            "#Senior Accountant — Bright Logistics Co. (Jun 2019 – Present)",
            "- Prepared monthly VAT returns and annual CIT finalization",
            "- Closed books in MISA, reported to CFO",
            "#Accountant — Lotus Trading (Jun 2017 – May 2019)",
            "- Handled payables and bank reconciliation",
            "",
            "#EDUCATION",
            "University of Economics HCMC — B.A. Accounting (2017)",
        ],
    ),
    FakeCv(
        "en07_medium_1col",
        "en",
        "one_col",
        "clean",
        "medium",
        True,
        4.0,
        [
            "#EMILY TRAN",
            "Accounts Payable Accountant",
            "+84 938 444 555 | emily.tran@example.com | Binh Thanh, HCMC",
        ],
        [
            "#EXPERIENCE",
            "#AP Accountant — Global Foods Vietnam (Jan 2024 – Present)",
            "- Processed 400+ supplier invoices per month in SAP",
            "- Monthly vendor reconciliation",
            "#Junior Accountant — Sunrise Hotel (Jan 2023 – Dec 2023)",
            "- Recorded daily revenue and expenses",
            "#EDUCATION",
            "RMIT University Vietnam — Bachelor of Commerce, Accounting (2022)",
        ],
    ),
    FakeCv(
        "en08_weak_photo",
        "en",
        "one_col",
        "photo",
        "weak",
        True,
        7.0,
        [
            "#KEVIN LE",
            "Software Engineer",
            "+84 977 666 777 | kevin.le@example.com | Thu Duc, HCMC",
        ],
        [
            "#EXPERIENCE",
            "#Backend Engineer — FinPay JSC (Jan 2022 – Present)",
            "- Built payment APIs in Go and PostgreSQL",
            "#Developer — Tiny Apps (Jan 2020 – Dec 2021)",
            "- Built Android apps",
            "#EDUCATION",
            "HCMC University of Technology — B.Eng. Computer Science (2019)",
        ],
    ),
    FakeCv(
        "en09_bilingual",
        "en",
        "two_col",
        "clean",
        "medium",
        True,
        2.6,
        [
            "#HOÀNG LAN / LAN HOANG",
            "Kế toán / Accountant",
            "",
            "#LIÊN HỆ / CONTACT",
            "0945 888 999",
            "lan.hoang@example.com",
            "Gò Vấp, TP HCM",
            "",
            "#SKILLS",
            "• MISA",
            "• English: intermediate",
        ],
        [
            "#KINH NGHIỆM / EXPERIENCE",
            "#Kế toán viên / Accountant — Công ty TNHH Gia Bảo",
            "05/2024 – nay / present",
            "- Kê khai thuế GTGT hàng tháng / Monthly VAT filing",
            "- Hạch toán trên MISA / Bookkeeping in MISA",
            "#Accounting Intern — PwC Vietnam (06/2023 – 12/2023)",
            "",
            "#HỌC VẤN / EDUCATION",
            "Đại học Ngân hàng TP HCM — Kế toán (2023)",
        ],
    ),
    FakeCv(
        "en10_strong_lowres",
        "en",
        "one_col",
        "lowres",
        "strong",
        True,
        10.0,
        [
            "#MICHAEL PHAM",
            "Chief Accountant",
            "+84 912 000 111 | michael.pham@example.com | District 7, HCMC",
        ],
        [
            "#EXPERIENCE",
            "#Chief Accountant — Mekong Agro JSC (Jan 2021 – Present)",
            "- Oversee VAT, CIT and PIT compliance; led 2023 tax audit",
            "- Migrated ledger to MISA AMIS",
            "#Chief Accountant — Delta Seafood (Jan 2017 – Dec 2020)",
            "- Annual CIT finalization, transfer pricing files",
            "#EDUCATION",
            "Foreign Trade University — B.A. Accounting (2016)",
            "ACCA member",
        ],
    ),
]


def truth_text(cv: FakeCv) -> str:
    return "\n".join(line.lstrip("#") for line in cv.left + cv.right if line)


def render(cv: FakeCv, path: str) -> None:
    """Render to JPEG. Needs Pillow: run with `uv run --with pillow`."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    reg, bold = (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    )

    def font(size: int, is_bold: bool) -> "ImageFont.FreeTypeFont":
        return ImageFont.truetype(bold if is_bold else reg, size)

    w, h = 1240, 1754
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)

    def block(lines: list[str], x: int, y: int, width: int, first_big: bool = True) -> int:
        for i, line in enumerate(lines):
            if not line:
                y += 16
                continue
            heading = line.startswith("#")
            text = line.lstrip("#")
            size = 40 if (i == 0 and first_big) else (27 if heading else 24)
            f = font(size, heading)
            words, cur = text.split(), ""
            for word in words:  # naive wrap
                trial = (cur + " " + word).strip()
                if d.textlength(trial, font=f) > width and cur:
                    d.text((x, y), cur, font=f, fill="black")
                    y += size + 10
                    cur = word
                else:
                    cur = trial
            d.text((x, y), cur, font=f, fill="black")
            y += size + (18 if heading else 12)
        return y

    if cv.layout == "two_col":
        d.rectangle([0, 0, 430, h], fill=(228, 235, 245))
        block(cv.left, 40, 60, 360)
        block(cv.right, 480, 60, 720, first_big=False)
    elif cv.layout == "canva":
        d.rectangle([0, 0, w, 260], fill=(40, 70, 120))
        y = 50
        for i, line in enumerate(cv.left):
            size = 46 if i == 0 else 26
            d.text((60, y), line.lstrip("#"), font=font(size, i == 0), fill="white")
            y += size + 16
        block(cv.right, 60, 320, 1100, first_big=False)
    else:
        y = block(cv.left, 60, 60, 1100)
        d.line([60, y + 5, 1180, y + 5], fill="gray", width=2)
        block(cv.right, 60, y + 30, 1100, first_big=False)

    if cv.degrade == "photo":
        img = img.rotate(1.5, expand=True, fillcolor=(235, 235, 230))
        img = img.filter(ImageFilter.GaussianBlur(1.0)).resize((900, 1280)).convert("L")
        img.save(path, quality=60)
    elif cv.degrade == "lowres":
        img = img.resize((620, 877)).convert("L")
        img.save(path, quality=55)
    else:
        img.resize((1000, 1415)).save(path, quality=80)
