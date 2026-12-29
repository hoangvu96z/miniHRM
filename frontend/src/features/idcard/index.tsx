import { IdCardIcon } from "lucide-react"
import { IdCardPage } from "@/features/idcard/IdCardPage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "idcard",
  group: "people",
  nav: [{ to: "/idcard", label: "Quét CCCD", icon: IdCardIcon, order: 30 }],
  routes: [{ path: "/idcard", element: <IdCardPage /> }],
}
