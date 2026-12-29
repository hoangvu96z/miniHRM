import { PlusIcon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"
import { useMe } from "@/api/hooks"
import { hasRole } from "@/features/registry"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { useEmployees } from "@/features/employees/api"
import {
  type LeaveRequest, type LeaveStatus,
  useBalances, useCancelRequest, useCreateRequest, useDecide, useLeaveTypes, useMyBalances, useMyRequests, useRequests, useSetBalance,
} from "@/features/leave/api"
import { formatDate } from "@/lib/format"

const STATUS: Record<LeaveStatus, { label: string; variant: "default" | "secondary" | "outline" | "destructive" }> = {
  pending: { label: "Chờ duyệt", variant: "secondary" },
  approved: { label: "Đã duyệt", variant: "default" },
  rejected: { label: "Từ chối", variant: "destructive" },
  cancelled: { label: "Đã hủy", variant: "outline" },
}
const today = () => new Date().toISOString().slice(0, 10)
const range = (r: LeaveRequest) => (r.start_date === r.end_date ? formatDate(r.start_date) : `${formatDate(r.start_date)} – ${formatDate(r.end_date)}`)

function RequestDialog({ onClose }: { onClose: () => void }) {
  const types = useLeaveTypes()
  const create = useCreateRequest()
  const [typeId, setTypeId] = useState("")
  const [start, setStart] = useState(today())
  const [end, setEnd] = useState(today())
  const [half, setHalf] = useState(false)
  const [reason, setReason] = useState("")
  const kind = types.data?.find((t) => t.id === typeId)?.kind
  const submit = (e: FormEvent) => {
    e.preventDefault()
    create.mutate({ leave_type_id: typeId, start_date: start, end_date: kind === "late_early" || half ? start : end, half_day: half, reason }, {
      onSuccess: () => { toast.success("Đã gửi đơn, chờ quản lý duyệt"); onClose() },
      onError: (err) => toast.error(err.message),
    })
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <form onSubmit={submit}>
          <DialogHeader><DialogTitle>Tạo đơn xin nghỉ</DialogTitle>
            <DialogDescription>Đơn sẽ gửi cho quản lý trực tiếp hoặc bộ phận nhân sự duyệt.</DialogDescription></DialogHeader>
          <FieldGroup className="grid gap-4 py-4 sm:grid-cols-2">
            <Field className="sm:col-span-2"><FieldLabel>Loại đơn</FieldLabel>
              <Select value={typeId} onValueChange={setTypeId}>
                <SelectTrigger><SelectValue placeholder="Chọn loại đơn" /></SelectTrigger>
                <SelectContent><SelectGroup>{(types.data ?? []).map((t) => <SelectItem key={t.id} value={t.id}>{t.name}</SelectItem>)}</SelectGroup></SelectContent>
              </Select></Field>
            <Field><FieldLabel htmlFor="ls">{kind === "late_early" ? "Ngày" : "Từ ngày"}</FieldLabel>
              <Input id="ls" type="date" required value={start} onChange={(e) => { setStart(e.target.value); if (e.target.value > end) setEnd(e.target.value) }} /></Field>
            {kind !== "late_early" && !half && (
              <Field><FieldLabel htmlFor="le">Đến ngày</FieldLabel>
                <Input id="le" type="date" required min={start} value={end} onChange={(e) => setEnd(e.target.value)} /></Field>
            )}
            {kind !== "late_early" && (
              <label className="flex items-center gap-2 text-sm sm:col-span-2"><Checkbox checked={half} onCheckedChange={(v) => setHalf(v === true)} />Nghỉ nửa ngày</label>
            )}
            <Field className="sm:col-span-2"><FieldLabel htmlFor="lr">Lý do</FieldLabel>
              <Textarea id="lr" rows={3} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
          </FieldGroup>
          <DialogFooter><Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
            <Button type="submit" disabled={!typeId || create.isPending}>{create.isPending && <Spinner data-icon="inline-start" />}Gửi đơn</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function MineTab() {
  const bal = useMyBalances()
  const mine = useMyRequests()
  const cancel = useCancelRequest()
  const [open, setOpen] = useState(false)
  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-3">
        {bal.isPending && <Skeleton className="h-20" />}
        {(bal.data ?? []).map((b) => (
          <div key={b.leave_type_id} className="flex flex-col gap-1 rounded-xl border bg-card p-4">
            <span className="text-sm text-muted-foreground">{b.leave_type} {b.year}</span>
            <span className="text-2xl font-semibold tabular-nums">{b.remaining_days} ngày</span>
            <span className="text-xs text-muted-foreground">Đã dùng {b.used_days} / {b.total_days}</span>
          </div>
        ))}
      </div>
      <Panel title="Đơn của tôi" actions={<Button size="sm" onClick={() => setOpen(true)}><PlusIcon data-icon="inline-start" />Tạo đơn</Button>} bodyClassName="p-0">
        {mine.isPending && <Skeleton className="m-5 h-24" />}
        {mine.data && mine.data.length === 0 && (
          <Empty><EmptyHeader><EmptyTitle>Chưa có đơn nào</EmptyTitle><EmptyDescription>Bấm “Tạo đơn” để xin nghỉ phép hoặc báo đi muộn, về sớm.</EmptyDescription></EmptyHeader></Empty>
        )}
        {mine.data && mine.data.length > 0 && (
          <Table>
            <TableHeader><TableRow><TableHead>Loại</TableHead><TableHead>Thời gian</TableHead><TableHead>Số ngày</TableHead><TableHead>Trạng thái</TableHead><TableHead /></TableRow></TableHeader>
            <TableBody>
              {mine.data.map((r) => (
                <TableRow key={r.id}>
                  <TableCell>{r.leave_type}</TableCell><TableCell>{range(r)}</TableCell><TableCell className="tabular-nums">{r.days}</TableCell>
                  <TableCell><Badge variant={STATUS[r.status].variant}>{STATUS[r.status].label}</Badge>
                    {r.decision_note && <span className="ml-2 text-xs text-muted-foreground">{r.decision_note}</span>}</TableCell>
                  <TableCell className="text-right">
                    {(r.status === "pending" || r.status === "approved") && (
                      <Button size="sm" variant="ghost" disabled={cancel.isPending}
                        onClick={() => cancel.mutate(r.id, { onSuccess: () => toast.success("Đã hủy đơn"), onError: (e) => toast.error(e.message) })}>Hủy đơn</Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Panel>
      {open && <RequestDialog onClose={() => setOpen(false)} />}
    </div>
  )
}

function ApprovalsTab() {
  const pending = useRequests(true, undefined, "pending")
  const decide = useDecide()
  const act = (r: LeaveRequest, approve: boolean) =>
    decide.mutate({ id: r.id, approve, note: "" }, {
      onSuccess: () => toast.success(approve ? "Đã duyệt đơn" : "Đã từ chối đơn"),
      onError: (e) => toast.error(e.message),
    })
  return (
    <Panel title="Đơn chờ duyệt" bodyClassName="p-0">
      {pending.isPending && <Skeleton className="m-5 h-24" />}
      {pending.data && pending.data.length === 0 && (
        <Empty><EmptyHeader><EmptyTitle>Không có đơn nào đang chờ</EmptyTitle></EmptyHeader></Empty>
      )}
      {pending.data && pending.data.length > 0 && (
        <Table>
          <TableHeader><TableRow><TableHead>Nhân viên</TableHead><TableHead>Loại</TableHead><TableHead>Thời gian</TableHead><TableHead>Lý do</TableHead><TableHead /></TableRow></TableHeader>
          <TableBody>
            {pending.data.map((r) => (
              <TableRow key={r.id}>
                <TableCell><div className="flex flex-col"><span className="font-medium">{r.employee_name}</span><span className="text-xs text-muted-foreground">{r.employee_code}</span></div></TableCell>
                <TableCell>{r.leave_type}</TableCell>
                <TableCell>{range(r)} <span className="text-xs text-muted-foreground">({r.days} ngày)</span></TableCell>
                <TableCell className="max-w-64 truncate text-muted-foreground">{r.reason || "—"}</TableCell>
                <TableCell className="text-right">
                  {r.can_decide && (
                    <div className="flex justify-end gap-2">
                      <Button size="sm" variant="outline" disabled={decide.isPending} onClick={() => act(r, false)}>Từ chối</Button>
                      <Button size="sm" disabled={decide.isPending} onClick={() => act(r, true)}>Duyệt</Button>
                    </div>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </Panel>
  )
}

function CalendarTab() {
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const list = useRequests(true, month)
  const rows = (list.data ?? []).filter((r) => r.status === "approved" || r.status === "pending")
  return (
    <div className="flex flex-col gap-4">
      <Input type="month" className="w-44" value={month} onChange={(e) => e.target.value && setMonth(e.target.value)} aria-label="Chọn tháng" />
      <Panel title="Lịch nghỉ trong tháng" bodyClassName="p-0">
        {list.isPending && <Skeleton className="m-5 h-24" />}
        {list.data && rows.length === 0 && <Empty><EmptyHeader><EmptyTitle>Không có ai nghỉ trong tháng này</EmptyTitle></EmptyHeader></Empty>}
        {rows.length > 0 && (
          <Table>
            <TableHeader><TableRow><TableHead>Thời gian</TableHead><TableHead>Nhân viên</TableHead><TableHead>Loại</TableHead><TableHead>Trạng thái</TableHead></TableRow></TableHeader>
            <TableBody>
              {[...rows].sort((a, b) => a.start_date.localeCompare(b.start_date)).map((r) => (
                <TableRow key={r.id}><TableCell>{range(r)}</TableCell><TableCell>{r.employee_name}</TableCell><TableCell>{r.leave_type}</TableCell>
                  <TableCell><Badge variant={STATUS[r.status].variant}>{STATUS[r.status].label}</Badge></TableCell></TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Panel>
    </div>
  )
}

function BalancesTab() {
  const emps = useEmployees()
  const [empId, setEmpId] = useState<string | null>(null)
  const bal = useBalances(empId)
  const set = useSetBalance()
  const [draft, setDraft] = useState<Record<string, string>>({})
  return (
    <Panel title="Số ngày phép trong năm" description="Chọn nhân viên rồi nhập tổng số ngày phép được hưởng.">
      <div className="flex max-w-sm flex-col gap-4">
        <Select value={empId ?? ""} onValueChange={(v) => { setEmpId(v); setDraft({}) }}>
          <SelectTrigger><SelectValue placeholder="Chọn nhân viên" /></SelectTrigger>
          <SelectContent><SelectGroup>{(emps.data?.items ?? []).map((e) => <SelectItem key={e.id} value={e.id}>{e.full_name} ({e.code})</SelectItem>)}</SelectGroup></SelectContent>
        </Select>
        {bal.isPending && empId && <Skeleton className="h-16" />}
        {(bal.data ?? []).map((b) => (
          <div key={b.leave_type_id} className="flex items-end gap-2">
            <Field><FieldLabel htmlFor={`b${b.leave_type_id}`}>{b.leave_type} {b.year} (đã dùng {b.used_days})</FieldLabel>
              <Input id={`b${b.leave_type_id}`} type="number" min={0} step="0.5" value={draft[b.leave_type_id] ?? String(b.total_days)}
                onChange={(e) => setDraft({ ...draft, [b.leave_type_id]: e.target.value })} /></Field>
            <Button disabled={set.isPending || draft[b.leave_type_id] === undefined}
              onClick={() => empId && set.mutate({ employee_id: empId, leave_type_id: b.leave_type_id, year: b.year, total_days: Number(draft[b.leave_type_id]) }, {
                onSuccess: () => toast.success("Đã lưu số ngày phép"), onError: (e) => toast.error(e.message) })}>Lưu</Button>
          </div>
        ))}
      </div>
    </Panel>
  )
}

export function LeavePage() {
  const me = useMe()
  const role = me.data?.role ?? "employee"
  const canApprove = hasRole(role, "manager")
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Nghỉ phép" description="Xin nghỉ, báo đi muộn hoặc về sớm và theo dõi số ngày phép còn lại." />
      {me.isPending && <Skeleton className="h-40" />}
      {me.data && <Tabs defaultValue={me.data.employee_id ? "mine" : "approvals"}>
        <TabsList variant="line">
          {me.data?.employee_id && <TabsTrigger value="mine">Của tôi</TabsTrigger>}
          {canApprove && <TabsTrigger value="approvals">Duyệt đơn</TabsTrigger>}
          {canApprove && <TabsTrigger value="calendar">Lịch nghỉ</TabsTrigger>}
          {hasRole(role, "hr") && <TabsTrigger value="balances">Số ngày phép</TabsTrigger>}
        </TabsList>
        {me.data?.employee_id && <TabsContent value="mine" className="pt-4"><MineTab /></TabsContent>}
        {canApprove && <TabsContent value="approvals" className="pt-4"><ApprovalsTab /></TabsContent>}
        {canApprove && <TabsContent value="calendar" className="pt-4"><CalendarTab /></TabsContent>}
        {hasRole(role, "hr") && <TabsContent value="balances" className="pt-4"><BalancesTab /></TabsContent>}
      </Tabs>}
    </div>
  )
}
