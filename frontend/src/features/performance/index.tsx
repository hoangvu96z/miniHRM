import { ClipboardCheckIcon, TargetIcon } from "lucide-react"
import { MyReviewsPage } from "@/features/performance/MyReviewsPage"
import { PerformancePage } from "@/features/performance/PerformancePage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "performance",
  group: "grow",
  nav: [
    { to: "/performance", label: "KPI & Đánh giá", icon: TargetIcon, minRole: "manager", order: 10 },
    { to: "/performance/my", label: "Đánh giá của tôi", icon: ClipboardCheckIcon, minRole: "employee", order: 11 },
  ],
  routes: [
    { path: "/performance", element: <PerformancePage /> },
    { path: "/performance/my", element: <MyReviewsPage /> },
  ],
}
