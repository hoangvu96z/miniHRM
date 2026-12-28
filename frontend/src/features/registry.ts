/**
 * Feature registry. Each feature folder exports a `feature` object from `index.tsx`:
 *
 *   frontend/src/features/<name>/index.tsx
 *     export const feature: FeatureDef = { id, group, nav: [...], routes: [...] }
 *
 * Files are picked up automatically by import.meta.glob, so features never edit shared files.
 */
import type { LucideIcon } from "lucide-react"
import type { RouteObject } from "react-router"

import type { Role } from "@/api/types"

export type NavGroup = "recruit" | "people" | "time" | "grow" | "insight" | "admin"

export const GROUP_LABEL: Record<NavGroup, string> = {
  recruit: "Tuyển dụng",
  people: "Nhân sự",
  time: "Chấm công & Lương",
  grow: "Hiệu suất & Đào tạo",
  insight: "Phân tích",
  admin: "Quản trị",
}
export const GROUP_ORDER: NavGroup[] = ["recruit", "people", "time", "grow", "insight", "admin"]

export type NavItem = {
  to: string
  label: string
  icon: LucideIcon
  /** Lowest role that sees this item. Default "hr". */
  minRole?: Role
  order?: number
}

export type FeatureDef = {
  id: string
  group: NavGroup
  nav: NavItem[]
  routes: RouteObject[]
}

const RANK: Record<Role, number> = { employee: 0, manager: 1, hr: 2, owner: 3 }
export const hasRole = (role: Role, min: Role = "hr") => RANK[role] >= RANK[min]

const modules = import.meta.glob<{ feature: FeatureDef }>("./*/index.tsx", { eager: true })
export const FEATURES: FeatureDef[] = Object.values(modules).map((m) => m.feature)

export function navFor(role: Role) {
  return GROUP_ORDER.map((g) => ({
    group: g,
    label: GROUP_LABEL[g],
    items: FEATURES.filter((f) => f.group === g)
      .flatMap((f) => f.nav)
      .filter((n) => hasRole(role, n.minRole ?? "hr"))
      .sort((a, b) => (a.order ?? 50) - (b.order ?? 50)),
  })).filter((g) => g.items.length > 0)
}
