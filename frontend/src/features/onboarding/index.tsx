import { ClipboardCheckIcon, ListChecksIcon } from "lucide-react"
import { MyOnboardingPage } from "@/features/onboarding/MyOnboardingPage"
import { OnboardingPage } from "@/features/onboarding/OnboardingPage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "onboarding",
  group: "people",
  nav: [
    { to: "/onboarding", label: "Onboarding nhân viên mới", icon: ClipboardCheckIcon, order: 30, minRole: "manager" },
    { to: "/my-onboarding", label: "Việc của tôi (onboarding)", icon: ListChecksIcon, order: 31, minRole: "employee" },
  ],
  routes: [
    { path: "/onboarding", element: <OnboardingPage /> },
    { path: "/my-onboarding", element: <MyOnboardingPage /> },
  ],
}
