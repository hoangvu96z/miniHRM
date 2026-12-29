import { AlertCircleIcon, ScanLineIcon, Trash2Icon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Spinner } from "@/components/ui/spinner"
import { useEmployees } from "@/features/employees/api"
import {
  type CardData, type IdCardRecord,
  useDeleteIdCard, useDeleteIdCardImages, useIdCard, useSaveIdCard, useScanIdCard,
} from "@/features/idcard/api"

function ReviewForm({ record, onDone }: { record: IdCardRecord; onDone: () => void }) {
  const employees = useEmployees()
  const save = useSaveIdCard()
  const delImages = useDeleteIdCardImages()
  const [f, setF] = useState<CardData>(record.data)
  const [employeeId, setEmployeeId] = useState(record.employee_id ?? "")
  const text = (k: keyof CardData) => ({
    value: (f[k] as string | null) ?? "",
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value || null }),
  })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!employeeId) return toast.error("Vui lòng chọn nhân viên cần lưu thông tin")
    save.mutate({ id: record.id, data: f, employeeId }, {
      onSuccess: () => toast.success("Đã lưu thông tin CCCD vào hồ sơ nhân viên"),
      onError: (err) => toast.error(err.message),
    })
  }
  return (
    <Panel title="Kiểm tra thông tin đã đọc" description="Máy có thể đọc sai. Hãy so với ảnh và sửa nếu cần trước khi lưu.">
      <form onSubmit={submit} className="flex flex-col gap-6">
        <div className="grid gap-4 md:grid-cols-2">
          {record.has_front && <img className="rounded-lg border" alt="Mặt trước CCCD" src={`/api/idcard/${record.id}/image/front`} />}
          {record.has_back && <img className="rounded-lg border" alt="Mặt sau CCCD" src={`/api/idcard/${record.id}/image/back`} />}
        </div>
        <FieldGroup className="grid gap-4 sm:grid-cols-2">
          <Field><FieldLabel htmlFor="idn">Số CCCD</FieldLabel><Input id="idn" inputMode="numeric" maxLength={12} {...text("id_number")} /></Field>
          <Field><FieldLabel htmlFor="fn">Họ và tên</FieldLabel><Input id="fn" {...text("full_name")} /></Field>
          <Field><FieldLabel htmlFor="bd">Ngày sinh</FieldLabel><Input id="bd" type="date" {...text("birth_date")} /></Field>
          <Field><FieldLabel>Giới tính</FieldLabel>
            <Select value={f.sex ?? ""} onValueChange={(v) => setF({ ...f, sex: v as CardData["sex"] })}>
              <SelectTrigger><SelectValue placeholder="Chọn" /></SelectTrigger>
              <SelectContent><SelectGroup><SelectItem value="Nam">Nam</SelectItem><SelectItem value="Nữ">Nữ</SelectItem></SelectGroup></SelectContent>
            </Select></Field>
          <Field><FieldLabel htmlFor="nat">Quốc tịch</FieldLabel><Input id="nat" {...text("nationality")} /></Field>
          <Field><FieldLabel htmlFor="isd">Ngày cấp</FieldLabel><Input id="isd" type="date" {...text("issue_date")} /></Field>
          <Field className="sm:col-span-2"><FieldLabel htmlFor="hm">Quê quán</FieldLabel><Input id="hm" {...text("hometown")} /></Field>
          <Field className="sm:col-span-2"><FieldLabel htmlFor="ad">Nơi thường trú</FieldLabel><Input id="ad" {...text("address")} /></Field>
        </FieldGroup>
        <Field><FieldLabel>Lưu vào hồ sơ nhân viên</FieldLabel>
          <Select value={employeeId} onValueChange={setEmployeeId}>
            <SelectTrigger className="max-w-sm"><SelectValue placeholder="Chọn nhân viên" /></SelectTrigger>
            <SelectContent><SelectGroup>
              {(employees.data?.items ?? []).map((e) => <SelectItem key={e.id} value={e.id}>{e.full_name} ({e.code})</SelectItem>)}
            </SelectGroup></SelectContent>
          </Select></Field>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={save.isPending}>{save.isPending && <Spinner data-icon="inline-start" />}Lưu vào hồ sơ</Button>
          {record.status === "saved" && record.has_front && (
            <Button type="button" variant="outline" disabled={delImages.isPending}
              onClick={() => delImages.mutate(record.id, { onSuccess: () => toast.success("Đã xóa ảnh CCCD"), onError: (err) => toast.error(err.message) })}>
              <Trash2Icon data-icon="inline-start" />Xóa ảnh CCCD
            </Button>
          )}
          <Button type="button" variant="ghost" onClick={onDone}>Quét thẻ khác</Button>
        </div>
      </form>
    </Panel>
  )
}

export function IdCardPage() {
  const [front, setFront] = useState<File | null>(null)
  const [back, setBack] = useState<File | null>(null)
  const [recordId, setRecordId] = useState<string | null>(null)
  const scan = useScanIdCard()
  const del = useDeleteIdCard()
  const record = useIdCard(recordId)
  const reset = () => { setRecordId(null); setFront(null); setBack(null) }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!front) return
    scan.mutate({ front, back }, { onSuccess: (r) => setRecordId(r.id), onError: (err) => toast.error(err.message) })
  }
  const r = record.data
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Quét CCCD" description="Chụp hoặc tải ảnh CCCD, hệ thống đọc sẵn thông tin để bạn kiểm tra rồi lưu vào hồ sơ." />
      {!recordId && (
        <Panel title="Tải ảnh CCCD" description="Ảnh JPG, PNG hoặc WEBP, tối đa 8 MB mỗi ảnh. Ảnh chỉ dùng để đọc thông tin và bạn có thể xóa sau khi lưu.">
          <form onSubmit={submit} className="flex flex-col gap-4">
            <FieldGroup className="grid gap-4 sm:grid-cols-2">
              <Field><FieldLabel htmlFor="front">Mặt trước (bắt buộc)</FieldLabel>
                <Input id="front" type="file" accept="image/jpeg,image/png,image/webp" required onChange={(e) => setFront(e.target.files?.[0] ?? null)} /></Field>
              <Field><FieldLabel htmlFor="back">Mặt sau (không bắt buộc)</FieldLabel>
                <Input id="back" type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setBack(e.target.files?.[0] ?? null)} /></Field>
            </FieldGroup>
            <div><Button type="submit" disabled={!front || scan.isPending}>
              {scan.isPending ? <Spinner data-icon="inline-start" /> : <ScanLineIcon data-icon="inline-start" />}Đọc thông tin
            </Button></div>
          </form>
        </Panel>
      )}
      {recordId && (!r || r.status === "processing") && (
        <Panel><div className="flex items-center gap-3 text-sm"><Spinner />Đang đọc ảnh, thường mất dưới một phút...</div></Panel>
      )}
      {r?.status === "failed" && (
        <Alert variant="destructive"><AlertCircleIcon />
          <AlertTitle>Không đọc được ảnh</AlertTitle>
          <AlertDescription>Hãy chụp lại rõ nét, đủ sáng, thấy đủ 4 góc thẻ rồi thử lại.
            <div className="mt-3"><Button size="sm" variant="outline" onClick={() => del.mutate(r.id, { onSettled: reset })}>Thử lại với ảnh khác</Button></div>
          </AlertDescription>
        </Alert>
      )}
      {r && (r.status === "review" || r.status === "saved") && <ReviewForm key={r.id} record={r} onDone={reset} />}
    </div>
  )
}
