import { ChartColumnIcon, MessageSquareHeartIcon, MessagesSquareIcon } from "lucide-react"
import { AnalyticsPage } from "@/features/analytics/AnalyticsPage"
import { MySurveysPage } from "@/features/analytics/MySurveysPage"
import { SurveysPage } from "@/features/analytics/SurveysPage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "analytics",
  group: "insight",
  nav: [
    { to: "/analytics", label: "Tổng quan nhân sự", icon: ChartColumnIcon, order: 10 },
    { to: "/analytics/surveys", label: "Khảo sát ẩn danh", icon: MessageSquareHeartIcon, order: 11 },
    { to: "/analytics/my-surveys", label: "Khảo sát cho bạn", icon: MessagesSquareIcon, minRole: "employee", order: 12 },
  ],
  routes: [
    { path: "/analytics", element: <AnalyticsPage /> },
    { path: "/analytics/surveys", element: <SurveysPage /> },
    { path: "/analytics/my-surveys", element: <MySurveysPage /> },
  ],
}
