import { CakeIcon, DownloadIcon, FileTextIcon, PaperclipIcon, PlusIcon, Trash2Icon } from "lucide-react"
import { useRef, useState, type FormEvent } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import {
  type Contract, type ContractInput, type ContractType,
  useContracts, useDeleteContract, useSaveContract, useUpcoming, useUploadContractFile,
} from "@/features/contracts/api"
import { useEmployees } from "@/features/employees/api"
import { formatDate, formatVnd } from "@/lib/format"

const TYPE_LABEL: Record<ContractType, string> = {
  probation: "Thử việc",
  fixed: "Xác định thời hạn",
  indefinite: "Không xác định thời hạn",
}

const EMPTY: ContractInput = { employee_id: "", type: "fixed", start_date: "", end_date: null, salary: null, note: "" }

function daysText(n: number) {
  return n === 0 ? "Hôm nay" : `Còn ${n} ngày`
}

function ContractDialog({ value, onClose }: { value: ContractInput & { id?: string }; onClose: () => void }) {
  const save = useSaveContract()
  const employees = useEmployees()
  const [f, setF] = useState(value)
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!f.employee_id) return toast.error("Vui lòng chọn nhân viên")
    save.mutate(
      { ...f, end_date: f.type === "indefinite" ? null : f.end_date },
      { onSuccess: () => { toast.success("Đã lưu hợp đồng"); onClose() }, onError: (err) => toast.error(err.message) },
    )
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-xl">
        <form onSubmit={submit}>
          <DialogHeader>
            <DialogTitle>{f.id ? "Sửa hợp đồng" : "Thêm hợp đồng"}</DialogTitle>
            <DialogDescription>Hệ thống sẽ nhắc bạn trước 15 và 7 ngày khi hợp đồng hết hạn.</DialogDescription>
          </DialogHeader>
          <FieldGroup className="grid gap-4 py-4 sm:grid-cols-2">
            <Field className="sm:col-span-2"><FieldLabel>Nhân viên</FieldLabel>
              <Select value={f.employee_id} onValueChange={(v) => setF({ ...f, employee_id: v })}>
                <SelectTrigger><SelectValue placeholder="Chọn nhân viên" /></SelectTrigger>
                <SelectContent><SelectGroup>
                  {(employees.data?.items ?? []).map((e) => <SelectItem key={e.id} value={e.id}>{e.full_name} ({e.code})</SelectItem>)}
                </SelectGroup></SelectContent>
              </Select></Field>
            <Field className="sm:col-span-2"><FieldLabel>Loại hợp đồng</FieldLabel>
              <Select value={f.type} onValueChange={(v) => setF({ ...f, type: v as ContractType })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent><SelectGroup>
                  {Object.entries(TYPE_LABEL).map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}
                </SelectGroup></SelectContent>
              </Select></Field>
            <Field><FieldLabel htmlFor="sd">Ngày bắt đầu</FieldLabel>
              <Input id="sd" type="date" required value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} /></Field>
            {f.type !== "indefinite" && (
              <Field><FieldLabel htmlFor="ed">Ngày kết thúc</FieldLabel>
                <Input id="ed" type="date" required value={f.end_date ?? ""} onChange={(e) => setF({ ...f, end_date: e.target.value || null })} /></Field>
            )}
            <Field className="sm:col-span-2"><FieldLabel htmlFor="sl">Lương theo hợp đồng (VND, không bắt buộc)</FieldLabel>
              <Input id="sl" type="number" min={0} value={f.salary ?? ""} onChange={(e) => setF({ ...f, salary: e.target.value === "" ? null : Number(e.target.value) })} /></Field>
            <Field className="sm:col-span-2"><FieldLabel htmlFor="nt">Ghi chú</FieldLabel>
              <Textarea id="nt" value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></Field>
          </FieldGroup>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
            <Button type="submit" disabled={save.isPending}>{save.isPending && <Spinner data-icon="inline-start" />}Lưu</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function UpcomingPanel() {
  const up = useUpcoming(30)
  return (
    <Panel title="Sắp đến hạn trong 30 ngày" description="Hợp đồng, thử việc hết hạn và sinh nhật nhân viên.">
      {up.isPending && <Skeleton className="h-24" />}
      {up.data && up.data.length === 0 && <p className="text-sm text-muted-foreground">Không có mốc nào trong 30 ngày tới.</p>}
      <ul className="flex flex-col divide-y">
        {(up.data ?? []).map((i) => (
          <li key={`${i.kind}-${i.employee_id}-${i.date}`} className="flex items-center justify-between gap-3 py-2 text-sm">
            <span className="flex items-center gap-2">
              {i.kind === "birthday" ? <CakeIcon className="size-4 text-muted-foreground" /> : <FileTextIcon className="size-4 text-muted-foreground" />}
              <span className="font-medium">{i.employee_name}</span>
              <span className="text-muted-foreground">
                {i.kind === "birthday" ? "sinh nhật" : i.kind === "probation" ? "hết thử việc" : "hết hợp đồng"} {formatDate(i.date)}
              </span>
            </span>
            <Badge variant={i.days_left <= 7 && i.kind !== "birthday" ? "destructive" : "secondary"}>{daysText(i.days_left)}</Badge>
          </li>
        ))}
      </ul>
    </Panel>
  )
}

export function ContractsPage() {
  const list = useContracts()
  const del = useDeleteContract()
  const upload = useUploadContractFile()
  const fileRef = useRef<HTMLInputElement>(null)
  const [uploadFor, setUploadFor] = useState<string | null>(null)
  const [editing, setEditing] = useState<(ContractInput & { id?: string }) | null>(null)
  const rows = list.data?.items ?? []
  const edit = (c: Contract) => setEditing({
    id: c.id, employee_id: c.employee_id, type: c.type, start_date: c.start_date,
    end_date: c.end_date, salary: c.salary, note: c.note,
  })
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Hợp đồng lao động" description="Theo dõi hợp đồng, thử việc và nhận nhắc hạn trước 15 và 7 ngày."
        actions={<Button onClick={() => setEditing({ ...EMPTY })}><PlusIcon data-icon="inline-start" />Thêm hợp đồng</Button>} />
      <input ref={fileRef} type="file" accept="application/pdf" hidden onChange={(e) => {
        const file = e.target.files?.[0]
        if (file && uploadFor) upload.mutate({ id: uploadFor, file }, {
          onSuccess: () => toast.success("Đã đính kèm file hợp đồng"), onError: (err) => toast.error(err.message) })
        e.target.value = ""
      }} />
      <UpcomingPanel />
      {list.isPending && <Skeleton className="h-48" />}
      {list.isError && <p className="text-sm text-destructive">Không tải được danh sách hợp đồng. Vui lòng tải lại trang.</p>}
      {list.data && rows.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader>
          <EmptyMedia variant="icon"><FileTextIcon /></EmptyMedia>
          <EmptyTitle>Chưa có hợp đồng</EmptyTitle>
          <EmptyDescription>Thêm hợp đồng đầu tiên để hệ thống tự nhắc khi sắp hết hạn.</EmptyDescription>
        </EmptyHeader></Empty>
      )}
      {rows.length > 0 && (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader><TableRow className="bg-muted hover:bg-muted">
              <TableHead>Nhân viên</TableHead><TableHead>Loại</TableHead><TableHead>Thời hạn</TableHead>
              <TableHead>Lương</TableHead><TableHead className="text-right">File</TableHead>
            </TableRow></TableHeader>
            <TableBody>
              {rows.map((c) => (
                <TableRow key={c.id} className="cursor-pointer" onClick={() => edit(c)}>
                  <TableCell className="font-medium">{c.employee_name}</TableCell>
                  <TableCell>{TYPE_LABEL[c.type]}</TableCell>
                  <TableCell className="tabular-nums">
                    {formatDate(c.start_date)} → {c.end_date ? formatDate(c.end_date) : "không thời hạn"}
                    {c.days_left !== null && c.days_left >= 0 && c.days_left <= 15 && (
                      <Badge className="ml-2" variant="destructive">{daysText(c.days_left)}</Badge>
                    )}
                  </TableCell>
                  <TableCell className="tabular-nums">{c.salary !== null ? formatVnd(c.salary) : "—"}</TableCell>
                  <TableCell className="text-right" onClick={(ev) => ev.stopPropagation()}>
                    {c.file_name && (
                      <Button size="icon-sm" variant="ghost" aria-label="Tải file hợp đồng" asChild>
                        <a href={`/api/contracts/${c.id}/file`} target="_blank" rel="noreferrer"><DownloadIcon /></a>
                      </Button>
                    )}
                    <Button size="icon-sm" variant="ghost" aria-label="Đính kèm file PDF" disabled={upload.isPending}
                      onClick={() => { setUploadFor(c.id); fileRef.current?.click() }}><PaperclipIcon /></Button>
                    <Button size="icon-sm" variant="ghost" aria-label="Xóa hợp đồng" disabled={del.isPending}
                      onClick={() => { if (confirm("Xóa hợp đồng này?")) del.mutate(c.id, { onError: (err) => toast.error(err.message) }) }}>
                      <Trash2Icon /></Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {editing && <ContractDialog key={editing.id ?? "new"} value={editing} onClose={() => setEditing(null)} />}
    </div>
  )
}
