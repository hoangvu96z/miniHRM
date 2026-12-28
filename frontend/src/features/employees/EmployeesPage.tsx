import { FileSpreadsheetIcon, KeyRoundIcon, PlusIcon, SearchIcon, UsersIcon } from "lucide-react"
import { useRef, useState, type FormEvent } from "react"
import { toast } from "sonner"

import { PageHeader } from "@/components/PageHeader"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { type Employee, type EmployeeInput, useEmployees, useImportEmployees, useInvite, useSaveEmployee } from "@/features/employees/api"
import { formatDate, initials } from "@/lib/format"

const STATUS: Record<Employee["status"], { label: string; variant: "secondary" | "outline" | "default" }> = {
  active: { label: "Chính thức", variant: "default" },
  probation: { label: "Thử việc", variant: "secondary" },
  inactive: { label: "Đã nghỉ", variant: "outline" },
}

const EMPTY: EmployeeInput = {
  full_name: "", work_email: null, phone: null, department: "", job_title: "", manager_id: null,
  join_date: null, birth_date: null, status: "active",
}

function EmployeeDialog({ value, onClose }: { value: (EmployeeInput & { id?: string }) | null; onClose: () => void }) {
  const save = useSaveEmployee()
  const [f, setF] = useState<EmployeeInput & { id?: string }>(value ?? EMPTY)
  const set = (k: keyof EmployeeInput) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setF({ ...f, [k]: e.target.value === "" ? null : e.target.value })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate({ ...f, department: f.department ?? "", job_title: f.job_title ?? "" }, {
      onSuccess: () => { toast.success("Đã lưu hồ sơ nhân viên"); onClose() },
      onError: (err) => toast.error(err.message),
    })
  }
  return (
    <Dialog open={!!value} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-2xl">
        <form onSubmit={submit}>
          <DialogHeader>
            <DialogTitle>{f.id ? "Sửa hồ sơ nhân viên" : "Thêm nhân viên"}</DialogTitle>
            <DialogDescription>Thông tin này dùng chung cho chấm công, lương, hợp đồng và đánh giá.</DialogDescription>
          </DialogHeader>
          <FieldGroup className="grid gap-4 py-4 sm:grid-cols-2">
            <Field className="sm:col-span-2"><FieldLabel htmlFor="fn">Họ tên</FieldLabel>
              <Input id="fn" required value={f.full_name} onChange={set("full_name")} /></Field>
            <Field><FieldLabel htmlFor="em">Email công việc</FieldLabel>
              <Input id="em" type="email" value={f.work_email ?? ""} onChange={set("work_email")} /></Field>
            <Field><FieldLabel htmlFor="ph">Số điện thoại (dùng gửi Zalo)</FieldLabel>
              <Input id="ph" value={f.phone ?? ""} onChange={set("phone")} /></Field>
            <Field><FieldLabel htmlFor="dp">Phòng ban</FieldLabel>
              <Input id="dp" value={f.department ?? ""} onChange={set("department")} /></Field>
            <Field><FieldLabel htmlFor="jt">Chức danh</FieldLabel>
              <Input id="jt" value={f.job_title ?? ""} onChange={set("job_title")} /></Field>
            <Field><FieldLabel htmlFor="jd">Ngày vào làm</FieldLabel>
              <Input id="jd" type="date" value={f.join_date ?? ""} onChange={set("join_date")} /></Field>
            <Field><FieldLabel htmlFor="bd">Ngày sinh</FieldLabel>
              <Input id="bd" type="date" value={f.birth_date ?? ""} onChange={set("birth_date")} /></Field>
            <Field><FieldLabel>Trạng thái</FieldLabel>
              <Select value={f.status} onValueChange={(v) => setF({ ...f, status: v as Employee["status"] })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent><SelectGroup>
                  {Object.entries(STATUS).map(([k, s]) => <SelectItem key={k} value={k}>{s.label}</SelectItem>)}
                </SelectGroup></SelectContent>
              </Select></Field>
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

export function EmployeesPage() {
  const [q, setQ] = useState("")
  const list = useEmployees(q)
  const invite = useInvite()
  const imp = useImportEmployees()
  const fileRef = useRef<HTMLInputElement>(null)
  const [editing, setEditing] = useState<(EmployeeInput & { id?: string }) | null>(null)
  const [cred, setCred] = useState<{ email: string; temporary_password: string } | null>(null)
  const rows = list.data?.items ?? []

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Nhân viên" description="Hồ sơ nhân sự dùng chung cho mọi phân hệ."
        actions={<>
          <input ref={fileRef} type="file" accept=".xlsx" hidden onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) imp.mutate(file, {
              onSuccess: (r) => toast.success(`Thêm ${r.created}, cập nhật ${r.updated}${r.errors.length ? `, ${r.errors.length} dòng lỗi` : ""}`),
              onError: (err) => toast.error(err.message),
            })
            e.target.value = ""
          }} />
          <Button variant="outline" onClick={() => fileRef.current?.click()} disabled={imp.isPending}>
            <FileSpreadsheetIcon data-icon="inline-start" />Nhập từ Excel
          </Button>
          <Button onClick={() => setEditing({ ...EMPTY })}><PlusIcon data-icon="inline-start" />Thêm nhân viên</Button>
        </>} />

      {imp.data && imp.data.errors.length > 0 && (
        <Alert variant="destructive"><AlertTitle>Một số dòng chưa nhập được</AlertTitle>
          <AlertDescription><ul className="list-disc pl-4">{imp.data.errors.slice(0, 8).map((e) => <li key={e}>{e}</li>)}</ul></AlertDescription>
        </Alert>
      )}

      <div className="relative max-w-sm">
        <SearchIcon className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input className="pl-9" placeholder="Tìm theo tên, mã, email" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Tìm nhân viên" />
      </div>

      {list.isPending && <Skeleton className="h-64" />}
      {list.data && rows.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader>
          <EmptyMedia variant="icon"><UsersIcon /></EmptyMedia>
          <EmptyTitle>Chưa có nhân viên</EmptyTitle>
          <EmptyDescription>Thêm từng người hoặc nhập file Excel có cột: Mã NV, Họ tên, Email, SĐT, Phòng ban, Chức danh, Ngày vào làm, Ngày sinh.</EmptyDescription>
        </EmptyHeader><EmptyContent>
          <Button onClick={() => setEditing({ ...EMPTY })}><PlusIcon data-icon="inline-start" />Thêm nhân viên</Button>
        </EmptyContent></Empty>
      )}
      {rows.length > 0 && (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader><TableRow className="bg-muted hover:bg-muted">
              <TableHead>Nhân viên</TableHead><TableHead>Phòng ban</TableHead><TableHead>Ngày vào làm</TableHead>
              <TableHead>Trạng thái</TableHead><TableHead className="text-right">Tài khoản</TableHead>
            </TableRow></TableHeader>
            <TableBody>
              {rows.map((e) => (
                <TableRow key={e.id} className="cursor-pointer" onClick={() => setEditing({ ...e })}>
                  <TableCell><div className="flex items-center gap-3">
                    <Avatar><AvatarFallback>{initials(e.full_name)}</AvatarFallback></Avatar>
                    <div className="flex flex-col"><span className="font-medium">{e.full_name}</span>
                      <span className="text-xs text-muted-foreground">{e.code}{e.job_title ? `, ${e.job_title}` : ""}</span></div>
                  </div></TableCell>
                  <TableCell>{e.department || "—"}</TableCell>
                  <TableCell className="tabular-nums">{e.join_date ? formatDate(e.join_date) : "—"}</TableCell>
                  <TableCell><Badge variant={STATUS[e.status].variant}>{STATUS[e.status].label}</Badge></TableCell>
                  <TableCell className="text-right" onClick={(ev) => ev.stopPropagation()}>
                    <Button size="sm" variant="ghost" disabled={!e.work_email || invite.isPending}
                      onClick={() => invite.mutate({ id: e.id, role: "employee" }, {
                        onSuccess: setCred, onError: (err) => toast.error(err.message) })}>
                      <KeyRoundIcon data-icon="inline-start" />Tạo đăng nhập
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {editing && <EmployeeDialog key={editing.id ?? "new"} value={editing} onClose={() => setEditing(null)} />}
      <Dialog open={!!cred} onOpenChange={(o) => !o && setCred(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Đã tạo tài khoản</DialogTitle>
            <DialogDescription>Gửi thông tin này cho nhân viên. Mật khẩu chỉ hiện một lần.</DialogDescription></DialogHeader>
          <div className="flex flex-col gap-2 rounded-lg bg-muted p-4 text-sm">
            <div>Email: <span className="font-medium">{cred?.email}</span></div>
            <div>Mật khẩu tạm: <span className="font-mono font-medium">{cred?.temporary_password}</span></div>
          </div>
          <DialogFooter><Button onClick={() => setCred(null)}>Đã ghi lại</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
