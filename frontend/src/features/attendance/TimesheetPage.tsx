import { FileSpreadsheetIcon, PlusIcon } from "lucide-react"
import { useRef, useState, type FormEvent } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import {
  type Location, type LocationInput, type Shift, type ShiftInput,
  useImportAttendance, useLocations, useSaveLocation, useSaveShift, useShifts, useTimesheet,
} from "@/features/attendance/api"

const DAYS = [
  { n: 1, label: "T2" }, { n: 2, label: "T3" }, { n: 3, label: "T4" }, { n: 4, label: "T5" },
  { n: 5, label: "T6" }, { n: 6, label: "T7" }, { n: 7, label: "CN" },
]
const thisMonth = () => new Date().toISOString().slice(0, 7)

function TimesheetTab() {
  const [month, setMonth] = useState(thisMonth())
  const sheet = useTimesheet(month)
  const imp = useImportAttendance()
  const fileRef = useRef<HTMLInputElement>(null)
  const rows = sheet.data ?? []
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <Input type="month" className="w-44" value={month} onChange={(e) => e.target.value && setMonth(e.target.value)} aria-label="Chọn tháng" />
        <input ref={fileRef} type="file" accept=".xlsx" hidden onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) imp.mutate(f, {
            onSuccess: (r) => toast.success(`Thêm ${r.created}, cập nhật ${r.updated}${r.errors.length ? `, ${r.errors.length} dòng lỗi` : ""}`),
            onError: (err) => toast.error(err.message),
          })
          e.target.value = ""
        }} />
        <Button variant="outline" disabled={imp.isPending} onClick={() => fileRef.current?.click()}>
          <FileSpreadsheetIcon data-icon="inline-start" />Nhập từ máy chấm công (Excel)
        </Button>
      </div>
      <p className="text-sm text-muted-foreground">File Excel cần các cột: Mã NV, Ngày, Giờ vào, Giờ ra.</p>
      {imp.data && imp.data.errors.length > 0 && (
        <Alert variant="destructive"><AlertTitle>Một số dòng chưa nhập được</AlertTitle>
          <AlertDescription><ul className="list-disc pl-4">{imp.data.errors.slice(0, 8).map((e) => <li key={e}>{e}</li>)}</ul></AlertDescription></Alert>
      )}
      {sheet.isPending && <Skeleton className="h-48" />}
      {sheet.error && <Alert variant="destructive"><AlertDescription>{sheet.error.message}</AlertDescription></Alert>}
      {sheet.data && rows.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader><EmptyTitle>Chưa có nhân viên</EmptyTitle>
          <EmptyDescription>Thêm nhân viên ở mục Nhân sự để bắt đầu chấm công.</EmptyDescription></EmptyHeader></Empty>
      )}
      {rows.length > 0 && (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader><TableRow className="bg-muted hover:bg-muted">
              <TableHead>Nhân viên</TableHead><TableHead className="text-right">Ngày công</TableHead>
              <TableHead className="text-right">Số lần đi muộn</TableHead><TableHead className="text-right">Phút đi muộn</TableHead>
              <TableHead className="text-right">Quên chấm công ra</TableHead>
            </TableRow></TableHeader>
            <TableBody>
              {rows.map((r) => (
                <TableRow key={r.employee_id}>
                  <TableCell><div className="flex flex-col"><span className="font-medium">{r.full_name}</span>
                    <span className="text-xs text-muted-foreground">{r.code}</span></div></TableCell>
                  <TableCell className="text-right tabular-nums">{r.workdays}</TableCell>
                  <TableCell className="text-right tabular-nums">{r.late_count}</TableCell>
                  <TableCell className="text-right tabular-nums">{r.late_minutes}</TableCell>
                  <TableCell className="text-right">{r.missing_checkouts > 0 ? <Badge variant="destructive">{r.missing_checkouts} ngày</Badge> : "—"}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  )
}

const EMPTY_SHIFT: ShiftInput = { name: "", start_time: "08:30:00", end_time: "17:30:00", grace_minutes: 10, work_days: [1, 2, 3, 4, 5], is_default: false }

function ShiftDialog({ value, onClose }: { value: ShiftInput & { id?: string }; onClose: () => void }) {
  const save = useSaveShift()
  const [f, setF] = useState(value)
  const toggle = (n: number) => setF({ ...f, work_days: f.work_days.includes(n) ? f.work_days.filter((d) => d !== n) : [...f.work_days, n] })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate(f, { onSuccess: () => { toast.success("Đã lưu ca làm việc"); onClose() }, onError: (err) => toast.error(err.message) })
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <form onSubmit={submit}>
          <DialogHeader><DialogTitle>{f.id ? "Sửa ca làm việc" : "Thêm ca làm việc"}</DialogTitle>
            <DialogDescription>Đi muộn được tính khi vào sau giờ bắt đầu cộng số phút cho phép.</DialogDescription></DialogHeader>
          <FieldGroup className="grid gap-4 py-4 sm:grid-cols-2">
            <Field className="sm:col-span-2"><FieldLabel htmlFor="sn">Tên ca</FieldLabel>
              <Input id="sn" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
            <Field><FieldLabel htmlFor="st">Giờ bắt đầu</FieldLabel>
              <Input id="st" type="time" required value={f.start_time.slice(0, 5)} onChange={(e) => setF({ ...f, start_time: `${e.target.value}:00` })} /></Field>
            <Field><FieldLabel htmlFor="et">Giờ kết thúc</FieldLabel>
              <Input id="et" type="time" required value={f.end_time.slice(0, 5)} onChange={(e) => setF({ ...f, end_time: `${e.target.value}:00` })} /></Field>
            <Field><FieldLabel htmlFor="gm">Cho phép muộn (phút)</FieldLabel>
              <Input id="gm" type="number" min={0} max={240} value={f.grace_minutes} onChange={(e) => setF({ ...f, grace_minutes: Number(e.target.value) })} /></Field>
            <Field><FieldLabel>Ngày làm việc</FieldLabel>
              <div className="flex flex-wrap gap-3">
                {DAYS.map((d) => (
                  <label key={d.n} className="flex items-center gap-1 text-sm"><Checkbox checked={f.work_days.includes(d.n)} onCheckedChange={() => toggle(d.n)} />{d.label}</label>
                ))}
              </div></Field>
            <label className="flex items-center gap-2 text-sm sm:col-span-2"><Checkbox checked={f.is_default} onCheckedChange={(v) => setF({ ...f, is_default: v === true })} />Dùng làm ca mặc định cho nhân viên chưa được xếp ca</label>
          </FieldGroup>
          <DialogFooter><Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
            <Button type="submit" disabled={save.isPending}>{save.isPending && <Spinner data-icon="inline-start" />}Lưu</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function ShiftsTab() {
  const shifts = useShifts()
  const [editing, setEditing] = useState<(ShiftInput & { id?: string }) | null>(null)
  return (
    <Panel title="Ca làm việc" description="Nhân viên chưa được xếp ca sẽ dùng ca mặc định."
      actions={<Button size="sm" onClick={() => setEditing({ ...EMPTY_SHIFT })}><PlusIcon data-icon="inline-start" />Thêm ca</Button>}>
      {shifts.isPending && <Skeleton className="h-24" />}
      <ul className="flex flex-col divide-y">
        {(shifts.data ?? []).map((s: Shift) => (
          <li key={s.id} className="flex items-center justify-between gap-3 py-3">
            <div className="flex flex-col">
              <span className="font-medium">{s.name} {s.is_default && <Badge variant="secondary">Mặc định</Badge>}</span>
              <span className="text-sm text-muted-foreground">{s.start_time.slice(0, 5)} – {s.end_time.slice(0, 5)}, cho phép muộn {s.grace_minutes} phút, {s.work_days.map((d) => DAYS[d - 1]?.label).join(" ")}</span>
            </div>
            <Button size="sm" variant="outline" onClick={() => setEditing({ ...s })}>Sửa</Button>
          </li>
        ))}
      </ul>
      {editing && <ShiftDialog key={editing.id ?? "new"} value={editing} onClose={() => setEditing(null)} />}
    </Panel>
  )
}

const EMPTY_LOC: LocationInput = { name: "", allowed_ips: [], lat: null, lng: null, radius_m: null }

function LocationDialog({ value, onClose }: { value: LocationInput & { id?: string }; onClose: () => void }) {
  const save = useSaveLocation()
  const [f, setF] = useState(value)
  const [ips, setIps] = useState(value.allowed_ips.join("\n"))
  const num = (v: string) => (v === "" ? null : Number(v))
  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate({ ...f, allowed_ips: ips.split(/[\n,]+/).map((s) => s.trim()).filter(Boolean) }, {
      onSuccess: () => { toast.success("Đã lưu địa điểm"); onClose() }, onError: (err) => toast.error(err.message),
    })
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <form onSubmit={submit}>
          <DialogHeader><DialogTitle>{f.id ? "Sửa địa điểm chấm công" : "Thêm địa điểm chấm công"}</DialogTitle>
            <DialogDescription>Nhân viên chỉ chấm công được khi dùng WiFi có địa chỉ IP trong danh sách, hoặc đang ở trong bán kính định vị.</DialogDescription></DialogHeader>
          <FieldGroup className="grid gap-4 py-4 sm:grid-cols-3">
            <Field className="sm:col-span-3"><FieldLabel htmlFor="ln">Tên địa điểm</FieldLabel>
              <Input id="ln" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
            <Field className="sm:col-span-3"><FieldLabel htmlFor="ip">Địa chỉ IP WiFi công ty (mỗi dòng một địa chỉ, ví dụ 113.161.1.1 hoặc 10.0.0.0/24)</FieldLabel>
              <Textarea id="ip" rows={3} value={ips} onChange={(e) => setIps(e.target.value)} /></Field>
            <Field><FieldLabel htmlFor="la">Vĩ độ</FieldLabel>
              <Input id="la" type="number" step="any" value={f.lat ?? ""} onChange={(e) => setF({ ...f, lat: num(e.target.value) })} /></Field>
            <Field><FieldLabel htmlFor="lo">Kinh độ</FieldLabel>
              <Input id="lo" type="number" step="any" value={f.lng ?? ""} onChange={(e) => setF({ ...f, lng: num(e.target.value) })} /></Field>
            <Field><FieldLabel htmlFor="rd">Bán kính (mét)</FieldLabel>
              <Input id="rd" type="number" min={10} value={f.radius_m ?? ""} onChange={(e) => setF({ ...f, radius_m: num(e.target.value) })} /></Field>
          </FieldGroup>
          <DialogFooter><Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
            <Button type="submit" disabled={save.isPending}>{save.isPending && <Spinner data-icon="inline-start" />}Lưu</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function LocationsTab() {
  const locs = useLocations()
  const [editing, setEditing] = useState<(LocationInput & { id?: string }) | null>(null)
  return (
    <Panel title="Địa điểm chấm công" description="Chưa có địa điểm nào thì nhân viên chấm công ở đâu cũng được."
      actions={<Button size="sm" onClick={() => setEditing({ ...EMPTY_LOC })}><PlusIcon data-icon="inline-start" />Thêm địa điểm</Button>}>
      {locs.isPending && <Skeleton className="h-24" />}
      <ul className="flex flex-col divide-y">
        {(locs.data ?? []).map((l: Location) => (
          <li key={l.id} className="flex items-center justify-between gap-3 py-3">
            <div className="flex flex-col"><span className="font-medium">{l.name}</span>
              <span className="text-sm text-muted-foreground">
                {l.allowed_ips.length > 0 ? `${l.allowed_ips.length} địa chỉ IP` : "Không dùng WiFi"}
                {l.radius_m ? `, định vị trong ${l.radius_m} m` : ""}</span></div>
            <Button size="sm" variant="outline" onClick={() => setEditing({ ...l })}>Sửa</Button>
          </li>
        ))}
      </ul>
      {editing && <LocationDialog key={editing.id ?? "new"} value={editing} onClose={() => setEditing(null)} />}
    </Panel>
  )
}

export function TimesheetPage() {
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Bảng công" description="Ngày công, đi muộn và quên chấm công của từng nhân viên theo tháng." />
      <Tabs defaultValue="sheet">
        <TabsList variant="line">
          <TabsTrigger value="sheet">Bảng công tháng</TabsTrigger>
          <TabsTrigger value="shifts">Ca làm việc</TabsTrigger>
          <TabsTrigger value="locations">Địa điểm</TabsTrigger>
        </TabsList>
        <TabsContent value="sheet" className="pt-4"><TimesheetTab /></TabsContent>
        <TabsContent value="shifts" className="pt-4"><ShiftsTab /></TabsContent>
        <TabsContent value="locations" className="pt-4"><LocationsTab /></TabsContent>
      </Tabs>
    </div>
  )
}
