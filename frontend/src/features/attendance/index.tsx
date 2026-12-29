import { ClockIcon, TableIcon } from "lucide-react"
import { CheckInPage } from "@/features/attendance/CheckInPage"
import { TimesheetPage } from "@/features/attendance/TimesheetPage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "attendance",
  group: "time",
  nav: [
    { to: "/check-in", label: "Chấm công", icon: ClockIcon, minRole: "employee", order: 10 },
    { to: "/timesheet", label: "Bảng công", icon: TableIcon, order: 20 },
  ],
  routes: [
    { path: "/check-in", element: <CheckInPage /> },
    { path: "/timesheet", element: <TimesheetPage /> },
  ],
}
