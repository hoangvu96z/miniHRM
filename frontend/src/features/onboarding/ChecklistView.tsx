import { CheckCircle2Icon } from "lucide-react"
import { toast } from "sonner"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Progress } from "@/components/ui/progress"
import { type Plan, type PlanItem, useSetDone, useSignOff } from "@/features/onboarding/api"
import { formatDate } from "@/lib/format"

const OWNER = { employee: "Nhân viên mới", manager: "Quản lý" } as const

/** Checklist grouped by day. `mode` decides which actions are shown. */
export function ChecklistView({ plan, mode }: { plan: Plan; mode: "self" | "manager" }) {
  const setDone = useSetDone()
  const signOff = useSignOff()
  const fail = (err: Error) => toast.error(err.message)
  const days = [...new Set(plan.items.map((i) => i.day))].sort((a, b) => a - b)
  const canTick = (i: PlanItem) => !i.signed_off_at && (mode === "manager" || i.owner === "employee")
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <div className="text-sm text-muted-foreground">
          Bắt đầu {formatDate(plan.start_date)}. Đã xong {plan.done}/{plan.total}, đã nghiệm thu {plan.signed_off}/{plan.total}.
        </div>
        <Progress value={plan.total ? (plan.done / plan.total) * 100 : 0} />
      </div>
      {days.map((d) => (
        <section key={d} className="rounded-lg border">
          <h3 className="border-b px-4 py-2 text-sm font-semibold">Ngày {d}</h3>
          <ul className="flex flex-col divide-y">
            {plan.items.filter((i) => i.day === d).map((i) => (
              <li key={i.id} className="flex items-start gap-3 px-4 py-3">
                <Checkbox aria-label={i.title} checked={!!i.done_at} disabled={!canTick(i) || setDone.isPending}
                  onCheckedChange={(v) => setDone.mutate({ id: i.id, done: v === true }, { onError: fail })} />
                <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                  <span className={i.done_at ? "text-sm text-muted-foreground line-through" : "text-sm font-medium"}>{i.title}</span>
                  {i.description && <span className="text-xs text-muted-foreground">{i.description}</span>}
                </div>
                <Badge variant="outline">{OWNER[i.owner]}</Badge>
                {i.signed_off_at ? (
                  <Badge variant="secondary"><CheckCircle2Icon data-icon="inline-start" />Đã nghiệm thu</Badge>
                ) : (
                  mode === "manager" && i.done_at && (
                    <Button size="sm" variant="outline" disabled={signOff.isPending}
                      onClick={() => signOff.mutate({ id: i.id, signed: true }, { onError: fail })}>Nghiệm thu</Button>
                  )
                )}
                {mode === "manager" && i.signed_off_at && (
                  <Button size="sm" variant="ghost" disabled={signOff.isPending}
                    onClick={() => signOff.mutate({ id: i.id, signed: false }, { onError: fail })}>Hủy nghiệm thu</Button>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
