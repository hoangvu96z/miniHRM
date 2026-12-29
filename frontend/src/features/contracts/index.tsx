import { FileSignatureIcon } from "lucide-react"
import { ContractsPage } from "@/features/contracts/ContractsPage"
import type { FeatureDef } from "@/features/registry"

export const feature: FeatureDef = {
  id: "contracts",
  group: "people",
  nav: [{ to: "/contracts", label: "Hợp đồng", icon: FileSignatureIcon, order: 20 }],
  routes: [{ path: "/contracts", element: <ContractsPage /> }],
}
