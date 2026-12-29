import { AlertTriangleIcon, DownloadIcon, LockIcon, MessageSquareTextIcon, RefreshCwIcon, SparklesIcon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link, useParams } from "react-router"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { type Item, type Warning, useAsk, useExplain, useRun, useRunAction, useSummary, useWarnings } from "@/features/payroll/api"
import { formatVnd } from "@/lib/format"

function ItemDialog({ runId, item, locked, onClose }: { runId: string; item: Item; locked: boolean; onClose: () => void }) {
  const explain = useExplain(runId)
  const [text, setText] = useState(item.explanation)
  const run = (send: boolean) =>
    explain.mutate({ itemId: item.id, send }, {
      onSuccess: (r) => { setText(r.text); toast.success(send ? "Đã gửi cho nhân viên" : "Đã soạn giải trình") },
      onError: (e) => toast.error(e.message),
    })
  const rows: [string, number][] = [
    ["Lương theo công", item.base_pay], ["Phụ cấp", item.allowances_total], ["Khoản trừ", -item.deductions_total],
    ["Bảo hiểm (10,5%)", -item.insurance], ["Thuế TNCN", -item.pit],
  ]
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader><DialogTitle>{item.full_name} ({item.code})</DialogTitle>
          <DialogDescription>Công thực tế {item.actual_days} ngày, trong đó nghỉ có lương {item.paid_leave_days} ngày.</DialogDescription></DialogHeader>
        <dl className="flex flex-col gap-1 text-sm">
          {rows.map(([k, v]) => <div key={k} className="flex justify-between"><dt className="text-muted-foreground">{k}</dt><dd className="tabular-nums">{formatVnd(v)}</dd></div>)}
          <div className="mt-1 flex justify-between border-t pt-2 font-semibold"><dt>Thực nhận</dt><dd className="tabular-nums">{formatVnd(item.net_pay)}</dd></div>
        </dl>
        <div className="flex flex-col gap-2">
          <span className="text-sm font-medium">Tin nhắn giải trình phiếu lương (AI soạn từ số liệu đã tính)</span>
          {text ? <p className="rounded-lg bg-muted p-3 text-sm whitespace-pre-wrap">{text}</p> : <p className="text-sm text-muted-foreground">Chưa soạn.</p>}
        </div>
        <DialogFooter>
          <Button variant="outline" disabled={explain.isPending} onClick={() => run(false)}>
            {explain.isPending ? <Spinner data-icon="inline-start" /> : <SparklesIcon data-icon="inline-start" />}Soạn giải trình
          </Button>
          <Button disabled={explain.isPending || !locked} onClick={() => run(true)} title={locked ? undefined : "Chốt bảng lương trước khi gửi"}>
            <MessageSquareTextIcon data-icon="inline-start" />Soạn và gửi nhân viên
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function Assistant({ runId, savedSummary }: { runId: string; savedSummary: string }) {
  const warnings = useWarnings(runId)
  const summary = useSummary(runId)
  const ask = useAsk(runId)
  const [q, setQ] = useState("")
  const [answer, setAnswer] = useState("")
  const submit = (e: FormEvent) => {
    e.preventDefault()
    ask.mutate(q, { onSuccess: (r) => setAnswer(r.text), onError: (err) => toast.error(err.message) })
  }
  return (
    <Panel title="Trợ lý AI" description="Trợ lý chỉ đọc số liệu đã tính, không tự tính tiền. Chỉ mã nhân viên được gửi cho AI, không gửi tên.">
      <div className="flex flex-col gap-5">
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" disabled={warnings.isPending} onClick={() => warnings.mutate(undefined, { onError: (e) => toast.error(e.message) })}>
              {warnings.isPending ? <Spinner data-icon="inline-start" /> : <AlertTriangleIcon data-icon="inline-start" />}Kiểm tra trước khi chốt
            </Button>
            <Button variant="outline" disabled={summary.isPending} onClick={() => summary.mutate(undefined, { onError: (e) => toast.error(e.message) })}>
              {summary.isPending ? <Spinner data-icon="inline-start" /> : <SparklesIcon data-icon="inline-start" />}Viết bản tin tháng
            </Button>
          </div>
          {warnings.data && (
            <Alert variant={warnings.data.warnings.length ? "destructive" : "default"}>
              <AlertTitle>{warnings.data.warnings.length ? `Có ${warnings.data.warnings.length} điểm cần xem lại` : "Không phát hiện vấn đề"}</AlertTitle>
              <AlertDescription>
                <p className="whitespace-pre-wrap">{warnings.data.summary}</p>
                <ul className="mt-2 list-disc pl-4">{warnings.data.warnings.map((w: Warning, i: number) => <li key={i}>{w.message}</li>)}</ul>
              </AlertDescription>
            </Alert>
          )}
          {(summary.data?.text || savedSummary) && <p className="rounded-lg bg-muted p-3 text-sm whitespace-pre-wrap">{summary.data?.text ?? savedSummary}</p>}
        </div>
        <form onSubmit={submit} className="flex flex-col gap-2">
          <div className="flex gap-2">
            <Input aria-label="Câu hỏi về số liệu" placeholder="Ví dụ: Quỹ lương tháng này tăng bao nhiêu so với tháng trước?" value={q} minLength={3} maxLength={500} onChange={(e) => setQ(e.target.value)} />
            <Button type="submit" disabled={ask.isPending || q.trim().length < 3}>{ask.isPending && <Spinner data-icon="inline-start" />}Hỏi</Button>
          </div>
          {answer && <p className="rounded-lg bg-muted p-3 text-sm whitespace-pre-wrap">{answer}</p>}
        </form>
      </div>
    </Panel>
  )
}

export function PayrollRunPage() {
  const { runId = "" } = useParams()
  const run = useRun(runId)
  const recalc = useRunAction(runId, "recalculate")
  const lock = useRunAction(runId, "lock")
  const [confirmLock, setConfirmLock] = useState(false)
  const [open, setOpen] = useState<Item | null>(null)
  const r = run.data
  const locked = r?.status === "locked"
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={r ? `Bảng lương tháng ${r.month}` : "Bảng lương"}
        description={r ? <>Công chuẩn {r.standard_days} ngày. {locked ? <Badge>Đã chốt</Badge> : <Badge variant="secondary">Nháp, chưa chốt</Badge>} <Link to="/payroll" className="ml-2 underline">Về danh sách</Link></> : undefined}
        actions={r && <>
          <Button variant="outline" asChild><a href={`/api/payroll/runs/${r.id}/export`}><DownloadIcon data-icon="inline-start" />Xuất Excel</a></Button>
          {!locked && <Button variant="outline" disabled={recalc.isPending} onClick={() => recalc.mutate(undefined, { onSuccess: () => toast.success("Đã tính lại"), onError: (e) => toast.error(e.message) })}>
            <RefreshCwIcon data-icon="inline-start" />Tính lại</Button>}
          {!locked && <Button onClick={() => setConfirmLock(true)}><LockIcon data-icon="inline-start" />Chốt bảng lương</Button>}
        </>} />
      {run.isPending && <Skeleton className="h-64" />}
      {run.error && <Alert variant="destructive"><AlertDescription>{run.error.message}</AlertDescription></Alert>}
      {r && (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border bg-card p-4"><div className="text-sm text-muted-foreground">Tổng thực nhận</div><div className="text-2xl font-semibold tabular-nums">{formatVnd(r.total_net)}</div></div>
            <div className="rounded-xl border bg-card p-4"><div className="text-sm text-muted-foreground">Số nhân viên</div><div className="text-2xl font-semibold tabular-nums">{r.employees}</div></div>
          </div>
          {r.items.length === 0 && <Alert><AlertDescription>Chưa có nhân viên nào có hồ sơ lương. Vào “Hồ sơ lương” để nhập, rồi bấm “Tính lại”.</AlertDescription></Alert>}
          {r.items.length > 0 && (
            <div className="overflow-x-auto rounded-xl border bg-card">
              <Table>
                <TableHeader><TableRow className="bg-muted hover:bg-muted">
                  <TableHead>Nhân viên</TableHead><TableHead className="text-right">Công</TableHead><TableHead className="text-right">Lương theo công</TableHead>
                  <TableHead className="text-right">Phụ cấp</TableHead><TableHead className="text-right">Bảo hiểm</TableHead><TableHead className="text-right">Thuế</TableHead>
                  <TableHead className="text-right">Thực nhận</TableHead>
                </TableRow></TableHeader>
                <TableBody>
                  {r.items.map((i) => (
                    <TableRow key={i.id} className="cursor-pointer" onClick={() => setOpen(i)}>
                      <TableCell><div className="flex flex-col"><span className="font-medium">{i.full_name}</span><span className="text-xs text-muted-foreground">{i.code}</span></div></TableCell>
                      <TableCell className="text-right tabular-nums">{i.actual_days}/{r.standard_days}{i.missing_checkouts > 0 && <Badge variant="destructive" className="ml-1">quên ra {i.missing_checkouts}</Badge>}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatVnd(i.base_pay)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatVnd(i.allowances_total)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatVnd(i.insurance)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatVnd(i.pit)}</TableCell>
                      <TableCell className="text-right font-medium tabular-nums">{formatVnd(i.net_pay)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
          <Assistant runId={r.id} savedSummary={r.ai_summary} />
        </>
      )}
      {open && r && <ItemDialog key={open.id} runId={r.id} item={open} locked={locked} onClose={() => setOpen(null)} />}
      <Dialog open={confirmLock} onOpenChange={setConfirmLock}>
        <DialogContent>
          <DialogHeader><DialogTitle>Chốt bảng lương?</DialogTitle>
            <DialogDescription>Sau khi chốt, số liệu không đổi được và nhân viên xem được phiếu lương của mình. Bạn nên bấm “Kiểm tra trước khi chốt” trước.</DialogDescription></DialogHeader>
          <DialogFooter><Button variant="outline" onClick={() => setConfirmLock(false)}>Để sau</Button>
            <Button disabled={lock.isPending} onClick={() => lock.mutate(undefined, {
              onSuccess: () => { toast.success("Đã chốt bảng lương"); setConfirmLock(false) }, onError: (e) => toast.error(e.message) })}>
              {lock.isPending && <Spinner data-icon="inline-start" />}Chốt</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
