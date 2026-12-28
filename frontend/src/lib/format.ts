const dtf = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
})

export function formatDateTime(iso: string): string {
  return dtf.format(new Date(iso))
}

export function formatNumber(n: number): string {
  return n.toLocaleString("vi-VN")
}

export function scoreTone(score: number | null): "default" | "secondary" | "outline" {
  if (score === null) return "outline"
  if (score >= 70) return "default"
  if (score >= 40) return "secondary"
  return "outline"
}

export function slugify(s: string): string {
  const base = s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/gi, "d")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 30)
  return base || "tieu_chi"
}

export function initials(name: string): string {
  const parts = name.replace(/@.*/, "").trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return "?"
  const first = parts[0][0] ?? ""
  const last = parts.length > 1 ? (parts[parts.length - 1][0] ?? "") : ""
  return (first + last).toUpperCase()
}

export function formatYears(y: number | null | undefined): string {
  if (y === null || y === undefined) return "—"
  return y < 1 ? "< 1 năm" : `${Math.round(y)} năm`
}

const df = new Intl.DateTimeFormat("vi-VN", { timeZone: "Asia/Ho_Chi_Minh", day: "2-digit", month: "2-digit", year: "numeric" })

/** Format a YYYY-MM-DD date or ISO datetime as dd/mm/yyyy. */
export function formatDate(value: string): string {
  return df.format(new Date(value.length === 10 ? `${value}T00:00:00+07:00` : value))
}

export function formatVnd(n: number): string {
  return new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND", maximumFractionDigits: 0 }).format(n)
}
