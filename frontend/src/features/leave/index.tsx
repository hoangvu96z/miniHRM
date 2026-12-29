import { CalendarOffIcon } from "lucide-react"
import { LeavePage } from "@/features/leave/LeavePage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "leave",
  group: "time",
  nav: [{ to: "/leave", label: "Nghỉ phép", icon: CalendarOffIcon, minRole: "employee", order: 30 }],
  routes: [{ path: "/leave", element: <LeavePage /> }],
}
