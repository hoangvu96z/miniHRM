import { BanknoteIcon, ReceiptTextIcon, WalletIcon } from "lucide-react"
import { PayrollPage } from "@/features/payroll/PayrollPage"
import { PayrollRunPage } from "@/features/payroll/PayrollRunPage"
import { PayslipsPage } from "@/features/payroll/PayslipsPage"
import { ProfilesPage } from "@/features/payroll/ProfilesPage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "payroll",
  group: "time",
  nav: [
    { to: "/payroll", label: "Bảng lương", icon: BanknoteIcon, order: 40 },
    { to: "/payroll/profiles", label: "Hồ sơ lương", icon: WalletIcon, order: 41 },
    { to: "/payslips", label: "Phiếu lương của tôi", icon: ReceiptTextIcon, minRole: "employee", order: 50 },
  ],
  routes: [
    { path: "/payroll", element: <PayrollPage /> },
    { path: "/payroll/profiles", element: <ProfilesPage /> },
    { path: "/payroll/:runId", element: <PayrollRunPage /> },
    { path: "/payslips", element: <PayslipsPage /> },
  ],
}
