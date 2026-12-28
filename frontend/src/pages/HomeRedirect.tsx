import { Navigate } from "react-router"

import { useMe } from "@/api/hooks"
import { navFor } from "@/features/registry"

/** Send each role to the first page it can see. */
export function HomeRedirect() {
  const me = useMe()
  if (!me.data) return null
  const first = navFor(me.data.role)[0]?.items[0]?.to ?? "/jobs"
  return <Navigate to={first} replace />
}
