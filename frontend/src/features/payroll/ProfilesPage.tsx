import { PlusIcon, Trash2Icon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { type Line, type Profile, useProfiles, useSaveProfile } from "@/features/payroll/api"
import { formatVnd } from "@/lib/format"

function LinesEditor({ title, lines, onChange, withTax }: { title: string; lines: Line[]; onChange: (l: Line[]) => void; withTax: boolean }) {
  return (
    <div className="flex flex-col gap-2 sm:col-span-2">
      <div className="flex items-center justify-between">
        <FieldLabel>{title}</FieldLabel>
        <Button type="button" size="sm" variant="ghost" onClick={() => onChange([...lines, { name: "", amount: 0, taxable: true }])}>
          <PlusIcon data-icon="inline-start" />Thêm
        </Button>
      </div>
      {lines.map((l, i) => (
        <div key={i} className="flex items-center gap-2">
          <Input aria-label="Tên khoản" placeholder="Tên khoản" required value={l.name} onChange={(e) => onChange(lines.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} />
          <Input aria-label="Số tiền" className="w-40" type="number" min={0} required value={l.amount} onChange={(e) => onChange(lines.map((x, j) => (j === i ? { ...x, amount: Number(e.target.value) } : x)))} />
          {withTax && (
            <label className="flex shrink-0 items-center gap-1 text-xs"><Checkbox checked={l.taxable !== false} onCheckedChange={(v) => onChange(lines.map((x, j) => (j === i ? { ...x, taxable: v === true } : x)))} />Tính thuế</label>
          )}
          <Button type="button" size="icon" variant="ghost" aria-label="Xóa khoản" onClick={() => onChange(lines.filter((_, j) => j !== i))}><Trash2Icon /></Button>
        </div>
      ))}
    </div>
  )
}

function ProfileDialog({ value, onClose }: { value: Profile; onClose: () => void }) {
  const save = useSaveProfile()
  const [f, setF] = useState(value)
  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate({
      employee_id: f.employee_id, base_salary: f.base_salary, allowances: f.allowances, deductions: f.deductions,
      insurance_salary: f.insurance_salary, dependants: f.dependants,
    }, { onSuccess: () => { toast.success("Đã lưu hồ sơ lương"); onClose() }, onError: (err) => toast.error(err.message) })
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-2xl">
        <form onSubmit={submit}>
          <DialogHeader><DialogTitle>Hồ sơ lương: {f.full_name}</DialogTitle>
            <DialogDescription>Lương theo công = lương cơ bản / công chuẩn x công thực tế. Bảo hiểm 10,5% tính trên lương đóng bảo hiểm.</DialogDescription></DialogHeader>
          <FieldGroup className="grid gap-4 py-4 sm:grid-cols-3">
            <Field><FieldLabel htmlFor="bs">Lương cơ bản (đồng)</FieldLabel>
              <Input id="bs" type="number" min={0} required value={f.base_salary} onChange={(e) => setF({ ...f, base_salary: Number(e.target.value) })} /></Field>
            <Field><FieldLabel htmlFor="is">Lương đóng bảo hiểm</FieldLabel>
              <Input id="is" type="number" min={0} value={f.insurance_salary} onChange={(e) => setF({ ...f, insurance_salary: Number(e.target.value) })} /></Field>
            <Field><FieldLabel htmlFor="dp">Số người phụ thuộc</FieldLabel>
              <Input id="dp" type="number" min={0} max={20} value={f.dependants} onChange={(e) => setF({ ...f, dependants: Number(e.target.value) })} /></Field>
            <LinesEditor title="Phụ cấp" withTax lines={f.allowances} onChange={(allowances) => setF({ ...f, allowances })} />
            <LinesEditor title="Khoản trừ cố định hằng tháng" withTax={false} lines={f.deductions} onChange={(deductions) => setF({ ...f, deductions })} />
          </FieldGroup>
          <DialogFooter><Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
            <Button type="submit" disabled={save.isPending}>{save.isPending && <Spinner data-icon="inline-start" />}Lưu</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function ProfilesPage() {
  const list = useProfiles()
  const [editing, setEditing] = useState<Profile | null>(null)
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Hồ sơ lương" description="Lương cơ bản, phụ cấp, bảo hiểm và người phụ thuộc của từng nhân viên." />
      <Alert><AlertDescription>Mức bảo hiểm 10,5%, giảm trừ gia cảnh và biểu thuế TNCN trong phần mềm cần kế toán của công ty kiểm tra lại trước khi dùng thật.</AlertDescription></Alert>
      {list.isPending && <Skeleton className="h-48" />}
      {list.error && <Alert variant="destructive"><AlertDescription>{list.error.message}</AlertDescription></Alert>}
      {list.data && (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader><TableRow className="bg-muted hover:bg-muted"><TableHead>Nhân viên</TableHead><TableHead className="text-right">Lương cơ bản</TableHead>
              <TableHead className="text-right">Phụ thuộc</TableHead><TableHead /></TableRow></TableHeader>
            <TableBody>
              {list.data.map((p) => (
                <TableRow key={p.employee_id}>
                  <TableCell><div className="flex flex-col"><span className="font-medium">{p.full_name}</span><span className="text-xs text-muted-foreground">{p.code}</span></div></TableCell>
                  <TableCell className="text-right tabular-nums">{p.has_profile ? formatVnd(p.base_salary) : <Badge variant="outline">Chưa nhập</Badge>}</TableCell>
                  <TableCell className="text-right tabular-nums">{p.has_profile ? p.dependants : "—"}</TableCell>
                  <TableCell className="text-right"><Button size="sm" variant="outline" onClick={() => setEditing({ ...p })}>{p.has_profile ? "Sửa" : "Nhập"}</Button></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {editing && <ProfileDialog key={editing.employee_id} value={editing} onClose={() => setEditing(null)} />}
    </div>
  )
}
