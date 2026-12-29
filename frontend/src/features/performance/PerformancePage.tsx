import { PlusIcon, SparklesIcon, TargetIcon, Trash2Icon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"
import { useMe } from "@/api/hooks"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useEmployees } from "@/features/employees/api"
import {
  REVIEW_STATUS, type Cycle, type Kpi, type Review,
  useAssign, useCloseCycle, useCreateCycle, useCycleReviews, useCycles, useSaveTemplate, useSuggestKpis, useTemplates,
} from "@/features/performance/api"
import { ReviewDialog } from "@/features/performance/ReviewDialog"
import { hasRole } from "@/features/registry"
import { formatDate } from "@/lib/format"

function TemplatesTab() {
  const suggest = useSuggestKpis()
  const save = useSaveTemplate()
  const templates = useTemplates()
  const [industry, setIndustry] = useState("")
  const [title, setTitle] = useState("")
  const [kpis, setKpis] = useState<Kpi[]>([])
  const run = (e: FormEvent) => {
    e.preventDefault()
    suggest.mutate({ industry, job_title: title }, {
      onSuccess: (r) => setKpis(r.kpis),
      onError: (err) => toast.error(err.message),
    })
  }
  const edit = (i: number, patch: Partial<Kpi>) => setKpis(kpis.map((k, j) => (j === i ? { ...k, ...patch } : k)))
  return (
    <div className="flex flex-col gap-6">
      <Panel title="AI gợi ý bộ KPI" description="Nhập ngành và vị trí, AI đề xuất 5 đến 7 chỉ tiêu kèm trọng số. Bạn chỉnh lại trước khi lưu.">
        <form onSubmit={run} className="flex flex-col gap-4">
          <FieldGroup className="grid gap-4 sm:grid-cols-2">
            <Field><FieldLabel htmlFor="kp-ind">Ngành</FieldLabel>
              <Input id="kp-ind" required value={industry} onChange={(e) => setIndustry(e.target.value)} placeholder="Bán lẻ thời trang" /></Field>
            <Field><FieldLabel htmlFor="kp-job">Vị trí</FieldLabel>
              <Input id="kp-job" required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Cửa hàng trưởng" /></Field>
          </FieldGroup>
          <div><Button type="submit" disabled={suggest.isPending}>
            {suggest.isPending ? <Spinner data-icon="inline-start" /> : <SparklesIcon data-icon="inline-start" />}Gợi ý KPI</Button></div>
        </form>
        {kpis.length > 0 && (
          <div className="mt-5 flex flex-col gap-3">
            <div className="overflow-hidden rounded-lg border">
              <Table>
                <TableHeader><TableRow className="bg-muted hover:bg-muted">
                  <TableHead>Chỉ tiêu</TableHead><TableHead className="w-24">Trọng số %</TableHead><TableHead>Cách đo</TableHead><TableHead>Mục tiêu</TableHead><TableHead className="w-12" />
                </TableRow></TableHeader>
                <TableBody>
                  {kpis.map((k, i) => (
                    <TableRow key={i}>
                      <TableCell><Input aria-label="Chỉ tiêu" value={k.name} onChange={(e) => edit(i, { name: e.target.value })} /></TableCell>
                      <TableCell><Input aria-label="Trọng số" type="number" min={1} max={100} value={k.weight} onChange={(e) => edit(i, { weight: Number(e.target.value) })} /></TableCell>
                      <TableCell><Input aria-label="Cách đo" value={k.measure} onChange={(e) => edit(i, { measure: e.target.value })} /></TableCell>
                      <TableCell><Input aria-label="Mục tiêu" value={k.target} onChange={(e) => edit(i, { target: e.target.value })} /></TableCell>
                      <TableCell><Button size="icon" variant="ghost" aria-label="Xóa dòng" onClick={() => setKpis(kpis.filter((_, j) => j !== i))}><Trash2Icon /></Button></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
            <div><Button disabled={save.isPending || kpis.some((k) => !k.name.trim() || k.weight < 1)}
              onClick={() => save.mutate({ industry, job_title: title, kpis }, {
                onSuccess: () => { toast.success("Đã lưu mẫu KPI"); setKpis([]) },
                onError: (e) => toast.error(e.message),
              })}>Lưu thành mẫu</Button></div>
          </div>
        )}
      </Panel>
      <Panel title="Mẫu KPI đã lưu">
        {templates.isPending && <Skeleton className="h-24" />}
        {templates.data?.length === 0 && <p className="text-sm text-muted-foreground">Chưa có mẫu nào.</p>}
        <div className="flex flex-col gap-3">
          {templates.data?.map((t) => (
            <div key={t.id} className="rounded-lg border p-3">
              <div className="font-medium">{t.job_title} <span className="text-sm font-normal text-muted-foreground">{t.industry}</span></div>
              <div className="mt-1 flex flex-wrap gap-1.5">{t.kpis.map((k) => <Badge key={k.name} variant="secondary">{k.name} {k.weight}%</Badge>)}</div>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  )
}

function CycleDialog({ onClose }: { onClose: () => void }) {
  const create = useCreateCycle()
  const [f, setF] = useState({ name: "", period_type: "quarterly", start_date: "", end_date: "" })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    create.mutate(f, { onSuccess: () => { toast.success("Đã tạo kỳ đánh giá"); onClose() }, onError: (err) => toast.error(err.message) })
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent><form onSubmit={submit}>
        <DialogHeader><DialogTitle>Tạo kỳ đánh giá</DialogTitle><DialogDescription>Chọn tháng hoặc quý và khoảng thời gian.</DialogDescription></DialogHeader>
        <FieldGroup className="py-4">
          <Field><FieldLabel htmlFor="cy-name">Tên kỳ</FieldLabel><Input id="cy-name" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="Quý 1/2026" /></Field>
          <Field><FieldLabel>Loại kỳ</FieldLabel>
            <Select value={f.period_type} onValueChange={(v) => setF({ ...f, period_type: v })}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent><SelectGroup><SelectItem value="monthly">Theo tháng</SelectItem><SelectItem value="quarterly">Theo quý</SelectItem></SelectGroup></SelectContent>
            </Select></Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field><FieldLabel htmlFor="cy-s">Từ ngày</FieldLabel><Input id="cy-s" type="date" required value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} /></Field>
            <Field><FieldLabel htmlFor="cy-e">Đến ngày</FieldLabel><Input id="cy-e" type="date" required value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></Field>
          </div>
        </FieldGroup>
        <DialogFooter><Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
          <Button type="submit" disabled={create.isPending}>{create.isPending && <Spinner data-icon="inline-start" />}Tạo kỳ</Button></DialogFooter>
      </form></DialogContent>
    </Dialog>
  )
}

function AssignDialog({ cycle, onClose }: { cycle: Cycle; onClose: () => void }) {
  const templates = useTemplates()
  const employees = useEmployees()
  const assign = useAssign()
  const [tpl, setTpl] = useState("")
  const [ids, setIds] = useState<string[]>([])
  const emps = (employees.data?.items ?? []).filter((e) => e.status !== "inactive")
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader><DialogTitle>Giao KPI: {cycle.name}</DialogTitle><DialogDescription>Chọn mẫu KPI và những nhân viên được đánh giá trong kỳ này.</DialogDescription></DialogHeader>
        <div className="flex flex-col gap-4 py-2">
          <Field><FieldLabel>Mẫu KPI</FieldLabel>
            <Select value={tpl} onValueChange={setTpl}>
              <SelectTrigger><SelectValue placeholder={templates.data?.length ? "Chọn mẫu" : "Chưa có mẫu, hãy tạo ở tab Mẫu KPI"} /></SelectTrigger>
              <SelectContent><SelectGroup>{templates.data?.map((t) => <SelectItem key={t.id} value={t.id}>{t.job_title}</SelectItem>)}</SelectGroup></SelectContent>
            </Select></Field>
          <div className="flex max-h-64 flex-col gap-2 overflow-y-auto rounded-lg border p-3">
            {emps.map((e) => (
              <label key={e.id} className="flex items-center gap-2 text-sm">
                <Checkbox checked={ids.includes(e.id)} onCheckedChange={(c) => setIds(c ? [...ids, e.id] : ids.filter((x) => x !== e.id))} />
                {e.full_name}<span className="text-muted-foreground">{e.job_title}</span>
              </label>
            ))}
          </div>
        </div>
        <DialogFooter><Button variant="outline" onClick={onClose}>Hủy</Button>
          <Button disabled={!tpl || ids.length === 0 || assign.isPending}
            onClick={() => assign.mutate({ cycleId: cycle.id, employee_ids: ids, template_id: tpl }, {
              onSuccess: (r) => { toast.success(`Đã giao cho ${r.assigned} nhân viên`); onClose() },
              onError: (e) => toast.error(e.message),
            })}>{assign.isPending && <Spinner data-icon="inline-start" />}Giao KPI</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function CyclesTab({ isHr }: { isHr: boolean }) {
  const cycles = useCycles()
  const close = useCloseCycle()
  const [sel, setSel] = useState<string | null>(null)
  const [creating, setCreating] = useState(false)
  const [assigning, setAssigning] = useState<Cycle | null>(null)
  const [reviewing, setReviewing] = useState<Review | null>(null)
  const current = cycles.data?.find((c) => c.id === (sel ?? cycles.data?.[0]?.id)) ?? null
  const reviews = useCycleReviews(current?.id ?? null)
  return (
    <div className="flex flex-col gap-4">
      {cycles.isPending && <Skeleton className="h-40" />}
      {cycles.data?.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader>
          <EmptyMedia variant="icon"><TargetIcon /></EmptyMedia>
          <EmptyTitle>Chưa có kỳ đánh giá</EmptyTitle>
          <EmptyDescription>{isHr ? "Tạo kỳ đầu tiên, rồi giao KPI cho nhân viên." : "HR sẽ tạo kỳ đánh giá."}</EmptyDescription>
        </EmptyHeader>{isHr && <Button className="mx-auto" onClick={() => setCreating(true)}><PlusIcon data-icon="inline-start" />Tạo kỳ đánh giá</Button>}</Empty>
      )}
      {current && cycles.data && (
        <Panel title={current.name}
          description={`${formatDate(current.start_date)} đến ${formatDate(current.end_date)}${current.status === "closed" ? " (đã đóng)" : ""}`}
          actions={<>
            <Select value={current.id} onValueChange={setSel}>
              <SelectTrigger className="w-44" aria-label="Chọn kỳ"><SelectValue /></SelectTrigger>
              <SelectContent><SelectGroup>{cycles.data.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}</SelectGroup></SelectContent>
            </Select>
            {isHr && <>
              <Button variant="outline" onClick={() => setCreating(true)}><PlusIcon data-icon="inline-start" />Kỳ mới</Button>
              {current.status === "open" && <>
                <Button variant="outline" onClick={() => setAssigning(current)}>Giao KPI</Button>
                <Button variant="ghost" disabled={close.isPending} onClick={() => close.mutate(current.id, { onError: (e) => toast.error(e.message) })}>Đóng kỳ</Button>
              </>}
            </>}
          </>}>
          {reviews.isPending && <Skeleton className="h-32" />}
          {reviews.data?.length === 0 && <p className="text-sm text-muted-foreground">Chưa giao KPI cho ai trong kỳ này.</p>}
          {reviews.data && reviews.data.length > 0 && (
            <div className="overflow-hidden rounded-lg border">
              <Table>
                <TableHeader><TableRow className="bg-muted hover:bg-muted">
                  <TableHead>Nhân viên</TableHead><TableHead>Trạng thái</TableHead><TableHead>Tự chấm</TableHead><TableHead>Quản lý chấm</TableHead><TableHead />
                </TableRow></TableHeader>
                <TableBody>
                  {reviews.data.map((r) => (
                    <TableRow key={r.id}>
                      <TableCell className="font-medium">{r.employee_name}</TableCell>
                      <TableCell><Badge variant="secondary">{REVIEW_STATUS[r.status]}</Badge></TableCell>
                      <TableCell className="tabular-nums">{r.self_score ?? "—"}</TableCell>
                      <TableCell className="tabular-nums">{r.manager_score ?? "—"}</TableCell>
                      <TableCell className="text-right"><Button size="sm" variant="outline" onClick={() => setReviewing(r)}>Nhận xét</Button></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </Panel>
      )}
      {creating && <CycleDialog onClose={() => setCreating(false)} />}
      {assigning && <AssignDialog cycle={assigning} onClose={() => setAssigning(null)} />}
      {reviewing && <ReviewDialog review={reviewing} mode="manager" onClose={() => setReviewing(null)} />}
    </div>
  )
}

export function PerformancePage() {
  const me = useMe()
  const isHr = me.data ? hasRole(me.data.role, "hr") : false
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="KPI & Đánh giá" description="Giao KPI theo vị trí, nhân viên tự đánh giá, quản lý nhận xét, AI tổng hợp." />
      <Tabs defaultValue="cycles">
        <TabsList>
          <TabsTrigger value="cycles">Kỳ đánh giá</TabsTrigger>
          {isHr && <TabsTrigger value="templates">Mẫu KPI</TabsTrigger>}
        </TabsList>
        <TabsContent value="cycles" className="pt-4"><CyclesTab isHr={isHr} /></TabsContent>
        {isHr && <TabsContent value="templates" className="pt-4"><TemplatesTab /></TabsContent>}
      </Tabs>
    </div>
  )
}
