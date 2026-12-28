import { scoreTone, slugify } from "./format"

describe("slugify", () => {
  it("strips Vietnamese diacritics", () => {
    expect(slugify("Kinh nghiệm kế toán thuế")).toBe("kinh_nghiem_ke_toan_thue")
    expect(slugify("Đọc hiểu tiếng Anh")).toBe("doc_hieu_tieng_anh")
  })
  it("never returns empty", () => {
    expect(slugify("!!!")).toBe("tieu_chi")
  })
})

describe("scoreTone", () => {
  it("maps score bands", () => {
    expect(scoreTone(85)).toBe("default")
    expect(scoreTone(50)).toBe("secondary")
    expect(scoreTone(10)).toBe("outline")
    expect(scoreTone(null)).toBe("outline")
  })
})
