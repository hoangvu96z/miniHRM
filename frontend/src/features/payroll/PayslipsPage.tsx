import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty"
import { Skeleton } from "@/components/ui/skeleton"
import { useMyPayslips } from "@/features/payroll/api"
import { formatVnd } from "@/lib/format"

export function PayslipsPage() {
  const slips = useMyPayslips()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Phiếu lương của tôi" description="Phiếu lương hiện sau khi công ty chốt bảng lương tháng." />
      {slips.isPending && <Skeleton className="h-40" />}
      {slips.error && <Alert variant="destructive"><AlertDescription>{slips.error.message}</AlertDescription></Alert>}
      {slips.data && slips.data.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader><EmptyTitle>Chưa có phiếu lương</EmptyTitle>
          <EmptyDescription>Khi công ty chốt bảng lương, phiếu lương của bạn sẽ hiện ở đây.</EmptyDescription></EmptyHeader></Empty>
      )}
      {(slips.data ?? []).map(({ month, standard_days, item }) => (
        <Panel key={month} title={`Tháng ${month}`} description={`Công thực tế ${item.actual_days}/${standard_days} ngày, nghỉ có lương ${item.paid_leave_days} ngày`}>
          <dl className="flex max-w-md flex-col gap-1 text-sm">
            {([
              ["Lương theo công", item.base_pay], ["Phụ cấp", item.allowances_total], ["Khoản trừ", -item.deductions_total],
              ["Bảo hiểm (10,5%)", -item.insurance], ["Thuế thu nhập cá nhân", -item.pit],
            ] as [string, number][]).map(([k, v]) => (
              <div key={k} className="flex justify-between"><dt className="text-muted-foreground">{k}</dt><dd className="tabular-nums">{formatVnd(v)}</dd></div>
            ))}
            <div className="mt-1 flex justify-between border-t pt-2 text-base font-semibold"><dt>Thực nhận</dt><dd className="tabular-nums">{formatVnd(item.net_pay)}</dd></div>
          </dl>
          {item.explanation && <p className="mt-4 rounded-lg bg-muted p-3 text-sm whitespace-pre-wrap">{item.explanation}</p>}
        </Panel>
      ))}
    </div>
  )
}
