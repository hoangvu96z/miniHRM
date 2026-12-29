import { AlertTriangleIcon, UsersIcon } from "lucide-react"
import { PageHeader, StatCard } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Skeleton } from "@/components/ui/skeleton"
import { useDashboard, useRisks } from "@/features/analytics/api"

const STATUS_LABEL: Record<string, string> = { active: "Chính thức", probation: "Thử việc", inactive: "Đã nghỉ" }
const LEVEL = {
  high: { label: "Cao", variant: "destructive" },
  medium: { label: "Trung bình", variant: "secondary" },
  low: { label: "Thấp", variant: "outline" },
} as const

function Bars({ rows }: { rows: { label: string; value: number; extra?: number }[] }) {
  const max = Math.max(1, ...rows.map((r) => Math.max(r.value, r.extra ?? 0)))
  return (
    <div className="flex flex-col gap-2">
      {rows.map((r) => (
        <div key={r.label} className="grid grid-cols-[5rem_1fr_3rem] items-center gap-3 text-sm">
          <span className="truncate text-muted-foreground">{r.label}</span>
          <div className="flex flex-col gap-0.5">
            <div className="h-2 rounded-full bg-primary" style={{ width: `${(r.value / max) * 100}%` }} />
            {r.extra !== undefined && <div className="h-2 rounded-full bg-chart-2" style={{ width: `${(r.extra / max) * 100}%` }} />}
          </div>
          <span className="text-right tabular-nums">{r.value}{r.extra !== undefined ? ` / ${r.extra}` : ""}</span>
        </div>
      ))}
    </div>
  )
}
const monthLabel = (m: string) => `${m.slice(5)}/${m.slice(2, 4)}`

export function AnalyticsPage() {
  const dash = useDashboard()
  const risks = useRisks()
  const d = dash.data
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Tổng quan nhân sự" description="Số liệu tổng hợp từ hồ sơ, chấm công, nghỉ phép và đánh giá." />
      {dash.isPending && <Skeleton className="h-40" />}
      {dash.isError && <p className="text-sm text-destructive">Không tải được số liệu. Vui lòng thử lại.</p>}
      {d && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Đang làm việc" value={d.headcount} icon={UsersIcon} />
            {(["active", "probation", "inactive"] as const).map((s) => (
              <StatCard key={s} label={STATUS_LABEL[s]} value={d.by_status[s] ?? 0} icon={UsersIcon} />
            ))}
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Nhân viên theo phòng ban">
              {d.by_department.length === 0 ? <p className="text-sm text-muted-foreground">Chưa có dữ liệu.</p>
                : <Bars rows={d.by_department.map((x) => ({ label: x.department, value: x.count }))} />}
            </Panel>
            <Panel title="Vào làm / nghỉ việc theo tháng" description="Hàng trên: vào làm. Hàng dưới: nghỉ việc.">
              <Bars rows={d.joins_leaves.map((x) => ({ label: monthLabel(x.month), value: x.joins, extra: x.leaves }))} />
            </Panel>
            <Panel title="Đi muộn theo tháng" description="Số lượt đi muộn, và số người đi muộn.">
              {d.late_trend ? <Bars rows={d.late_trend.map((x) => ({ label: monthLabel(x.month), value: x.late_count, extra: x.late_employees }))} />
                : <p className="text-sm text-muted-foreground">Chưa có dữ liệu chấm công. Bật phân hệ Chấm công để xem mục này.</p>}
            </Panel>
            <Panel title="Ngày nghỉ phép theo tháng" description="Tổng số ngày nghỉ, và số đơn.">
              {d.leave_usage ? <Bars rows={d.leave_usage.map((x) => ({ label: monthLabel(x.month), value: x.days, extra: x.requests }))} />
                : <p className="text-sm text-muted-foreground">Chưa có dữ liệu nghỉ phép. Bật phân hệ Nghỉ phép để xem mục này.</p>}
            </Panel>
          </div>
        </>
      )}
      <Panel title="Cảnh báo nguy cơ nghỉ việc" description="Tính bằng quy tắc cố định từ dữ liệu có sẵn. Chỉ để bạn trò chuyện sớm, không phải kết luận.">
        {risks.isPending && <Skeleton className="h-24" />}
        {risks.data?.length === 0 && (
          <Empty><EmptyHeader><EmptyMedia variant="icon"><AlertTriangleIcon /></EmptyMedia>
            <EmptyTitle>Chưa có cảnh báo</EmptyTitle>
            <EmptyDescription>Chưa ai có dấu hiệu bất thường: đi muộn tăng, nghỉ lẻ nhiều, hợp đồng sắp hết hạn hoặc điểm đánh giá thấp.</EmptyDescription>
          </EmptyHeader></Empty>
        )}
        <div className="flex flex-col gap-3">
          {risks.data?.map((r) => (
            <div key={r.employee_id} className="flex flex-col gap-1 rounded-lg border p-3">
              <div className="flex items-center gap-2">
                <span className="font-medium">{r.employee_name}</span>
                <span className="text-sm text-muted-foreground">{r.department}</span>
                <Badge className="ml-auto" variant={LEVEL[r.level].variant}>{LEVEL[r.level].label}</Badge>
              </div>
              <ul className="list-disc pl-5 text-sm">{r.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  )
}
