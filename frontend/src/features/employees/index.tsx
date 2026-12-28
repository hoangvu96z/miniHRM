import { UsersIcon } from "lucide-react"

import { EmployeesPage } from "@/features/employees/EmployeesPage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "employees",
  group: "people",
  nav: [{ to: "/employees", label: "Nhân viên", icon: UsersIcon, order: 10 }],
  routes: [{ path: "/employees", element: <EmployeesPage /> }],
}
