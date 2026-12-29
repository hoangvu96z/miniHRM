import { BookOpenTextIcon, LibraryIcon } from "lucide-react"
import { PolicyAskPage } from "@/features/policy/PolicyAskPage"
import { PolicyManagePage } from "@/features/policy/PolicyManagePage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "policy",
  group: "people",
  nav: [
    { to: "/policy", label: "Hỏi đáp nội quy", icon: BookOpenTextIcon, minRole: "employee", order: 40 },
    { to: "/policy/manage", label: "Quản lý nội quy", icon: LibraryIcon, order: 41 },
  ],
  routes: [
    { path: "/policy", element: <PolicyAskPage /> },
    { path: "/policy/manage", element: <PolicyManagePage /> },
  ],
}
