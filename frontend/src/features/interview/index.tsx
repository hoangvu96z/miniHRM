import { MessagesSquareIcon } from "lucide-react"
import { InterviewPage } from "@/features/interview/InterviewPage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "interview",
  group: "recruit",
  nav: [{ to: "/interview", label: "Phỏng vấn & thư mời", icon: MessagesSquareIcon, order: 20 }],
  routes: [{ path: "/interview", element: <InterviewPage /> }],
}
