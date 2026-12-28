import { BriefcaseIcon, CoinsIcon } from "lucide-react"

import type { FeatureDef } from "@/features/registry"
import { CreditsPage } from "@/pages/CreditsPage"
import { JobPage } from "@/pages/JobPage"
import { JobsPage } from "@/pages/JobsPage"

export const feature: FeatureDef = {
  id: "recruitment",
  group: "recruit",
  nav: [
    { to: "/jobs", label: "Vị trí tuyển dụng", icon: BriefcaseIcon, order: 10 },
    { to: "/credits", label: "Credit lọc CV", icon: CoinsIcon, order: 90, minRole: "owner" },
  ],
  routes: [
    { path: "/jobs", element: <JobsPage /> },
    { path: "/jobs/:jobId", element: <JobPage /> },
    { path: "/credits", element: <CreditsPage /> },
  ],
}
