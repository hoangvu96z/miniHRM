import { PlusIcon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { Link, useNavigate } from "react-router"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { useCreateRun, useRuns } from "@/features/payroll/api"
import { formatDateTime, formatVnd } from "@/lib/format"

function NewRunDialog({ onClose }: { onClose: () => void }) {
  const create = useCreateRun()
  const nav = useNavigate()
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const [days, setDays] = useState("")
  const submit = (e: FormEvent) => {
    e.preventDefault()
    create.mutate({ month, standard_days: days ? Number(days) : undefined }, {
      onSuccess: (r) => { toast.success("Đã tính bảng lương nháp"); nav(`/payroll/${r.id}`) },
      onError: (err) => toast.error(err.message),
    })
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <form onSubmit={submit}>
          <DialogHeader><DialogTitle>Tạo bảng lương tháng</DialogTitle>
            <DialogDescription>Hệ thống tính từ bảng công và đơn nghỉ có lương của tháng đó. Bạn xem lại trước khi chốt.</DialogDescription></DialogHeader>
          <FieldGroup className="grid gap-4 py-4 sm:grid-cols-2">
            <Field><FieldLabel htmlFor="pm">Tháng</FieldLabel>
              <Input id="pm" type="month" required value={month} onChange={(e) => setMonth(e.target.value)} /></Field>
            <Field><FieldLabel htmlFor="pd">Công chuẩn (để trống = số ngày thứ 2 đến thứ 6)</FieldLabel>
              <Input id="pd" type="number" min={1} max={31} step="0.5" value={days} onChange={(e) => setDays(e.target.value)} /></Field>
          </FieldGroup>
          <DialogFooter><Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
            <Button type="submit" disabled={create.isPending}>{create.isPending && <Spinner data-icon="inline-start" />}Tính lương</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function PayrollPage() {
  const runs = useRuns()
  const [open, setOpen] = useState(false)
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Bảng lương" description="Mỗi tháng một bảng lương. Chốt xong nhân viên mới xem được phiếu lương."
        actions={<Button onClick={() => setOpen(true)}><PlusIcon data-icon="inline-start" />Tạo bảng lương</Button>} />
      {runs.isPending && <Skeleton className="h-40" />}
      {runs.error && <Alert variant="destructive"><AlertDescription>{runs.error.message}</AlertDescription></Alert>}
      {runs.data && runs.data.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader><EmptyTitle>Chưa có bảng lương nào</EmptyTitle>
          <EmptyDescription>Nhập hồ sơ lương của nhân viên trước, rồi tạo bảng lương cho tháng cần tính.</EmptyDescription></EmptyHeader>
          <EmptyContent><Button asChild variant="outline"><Link to="/payroll/profiles">Nhập hồ sơ lương</Link></Button></EmptyContent></Empty>
      )}
      {runs.data && runs.data.length > 0 && (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader><TableRow className="bg-muted hover:bg-muted"><TableHead>Tháng</TableHead><TableHead>Nhân viên</TableHead>
              <TableHead className="text-right">Tổng thực nhận</TableHead><TableHead>Trạng thái</TableHead></TableRow></TableHeader>
            <TableBody>
              {runs.data.map((r) => (
                <TableRow key={r.id}>
                  <TableCell><Link className="font-medium hover:underline" to={`/payroll/${r.id}`}>{r.month}</Link></TableCell>
                  <TableCell className="tabular-nums">{r.employees}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatVnd(r.total_net)}</TableCell>
                  <TableCell>{r.status === "locked" ? <Badge>Đã chốt {r.locked_at ? formatDateTime(r.locked_at) : ""}</Badge> : <Badge variant="secondary">Nháp</Badge>}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {open && <NewRunDialog onClose={() => setOpen(false)} />}
    </div>
  )
}
