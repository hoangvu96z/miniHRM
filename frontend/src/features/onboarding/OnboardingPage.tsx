import { PlusIcon, SparklesIcon, Trash2Icon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Progress } from "@/components/ui/progress"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useEmployees } from "@/features/employees/api"
import {
  type OnboardingTemplate,
  type TemplateItem,
  useCreatePlan,
  usePlan,
  usePlans,
  useSaveTemplate,
  useSuggestTemplate,
  useTemplates,
} from "@/features/onboarding/api"
import { ChecklistView } from "@/features/onboarding/ChecklistView"
import { useMe } from "@/api/hooks"
import { hasRole } from "@/features/registry"
import { formatDate } from "@/lib/format"

type Draft = { id?: string; name: string; job_title: string; items: TemplateItem[] }

function TemplateDialog({ draft, onClose }: { draft: Draft | null; onClose: () => void }) {
  const save = useSaveTemplate()
  const suggest = useSuggestTemplate()
  const [f, setF] = useState<Draft>(draft ?? { name: "", job_title: "", items: [] })
  const setItem = (idx: number, patch: Partial<TemplateItem>) =>
    setF({ ...f, items: f.items.map((it, i) => (i === idx ? { ...it, ...patch } : it)) })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate(f, {
      onSuccess: () => { toast.success("Đã lưu mẫu checklist"); onClose() },
      onError: (err) => toast.error(err.message),
    })
  }
  return (
    <Dialog open={!!draft} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-3xl">
        <form onSubmit={submit}>
          <DialogHeader>
            <DialogTitle>{f.id ? "Sửa mẫu checklist" : "Tạo mẫu checklist"}</DialogTitle>
            <DialogDescription>Liệt kê việc cần làm trong 7 ngày đầu. Có thể nhờ AI gợi ý theo chức danh.</DialogDescription>
          </DialogHeader>
          <FieldGroup className="py-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <Field><FieldLabel htmlFor="tn">Tên mẫu</FieldLabel>
                <Input id="tn" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
              <Field><FieldLabel htmlFor="tj">Chức danh</FieldLabel>
                <div className="flex gap-2">
                  <Input id="tj" value={f.job_title} onChange={(e) => setF({ ...f, job_title: e.target.value })} />
                  <Button type="button" variant="outline" disabled={!f.job_title || suggest.isPending} onClick={() =>
                    suggest.mutate(f.job_title, {
                      onSuccess: (items) => setF({ ...f, items, name: f.name || `Onboarding ${f.job_title}` }),
                      onError: (err) => toast.error(err.message),
                    })}>
                    {suggest.isPending ? <Spinner data-icon="inline-start" /> : <SparklesIcon data-icon="inline-start" />}AI gợi ý
                  </Button>
                </div></Field>
            </div>
            <div className="flex max-h-80 flex-col gap-2 overflow-y-auto">
              {f.items.map((it, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <Select value={String(it.day)} onValueChange={(v) => setItem(idx, { day: Number(v) })}>
                    <SelectTrigger className="w-28" aria-label="Ngày"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectGroup>
                      {[1, 2, 3, 4, 5, 6, 7].map((d) => <SelectItem key={d} value={String(d)}>Ngày {d}</SelectItem>)}
                    </SelectGroup></SelectContent>
                  </Select>
                  <Input aria-label="Việc cần làm" required value={it.title} onChange={(e) => setItem(idx, { title: e.target.value })} />
                  <Select value={it.owner} onValueChange={(v) => setItem(idx, { owner: v as TemplateItem["owner"] })}>
                    <SelectTrigger className="w-40" aria-label="Người làm"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectGroup>
                      <SelectItem value="employee">Nhân viên mới</SelectItem>
                      <SelectItem value="manager">Quản lý</SelectItem>
                    </SelectGroup></SelectContent>
                  </Select>
                  <Button type="button" size="icon" variant="ghost" aria-label="Xóa dòng"
                    onClick={() => setF({ ...f, items: f.items.filter((_, i) => i !== idx) })}><Trash2Icon /></Button>
                </div>
              ))}
            </div>
            <div><Button type="button" variant="outline" size="sm" onClick={() =>
              setF({ ...f, items: [...f.items, { day: 1, title: "", description: "", owner: "employee" }] })}>
              <PlusIcon data-icon="inline-start" />Thêm việc</Button></div>
          </FieldGroup>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
            <Button type="submit" disabled={save.isPending || f.items.length === 0}>
              {save.isPending && <Spinner data-icon="inline-start" />}Lưu</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function AssignDialog({ open, templates, onClose }: { open: boolean; templates: OnboardingTemplate[]; onClose: () => void }) {
  const create = useCreatePlan()
  const employees = useEmployees()
  const [emp, setEmp] = useState("")
  const [tpl, setTpl] = useState("")
  const [start, setStart] = useState(() => new Date().toISOString().slice(0, 10))
  const submit = (e: FormEvent) => {
    e.preventDefault()
    create.mutate({ employee_id: emp, template_id: tpl, start_date: start }, {
      onSuccess: () => { toast.success("Đã giao checklist. Hệ thống sẽ nhắc mỗi ngày."); onClose() },
      onError: (err) => toast.error(err.message),
    })
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <form onSubmit={submit}>
          <DialogHeader>
            <DialogTitle>Giao checklist cho nhân viên mới</DialogTitle>
            <DialogDescription>Mỗi sáng hệ thống gửi các việc của ngày đó cho nhân viên và quản lý.</DialogDescription>
          </DialogHeader>
          <FieldGroup className="py-4">
            <Field><FieldLabel>Nhân viên</FieldLabel>
              <Select value={emp} onValueChange={setEmp}>
                <SelectTrigger><SelectValue placeholder="Chọn nhân viên" /></SelectTrigger>
                <SelectContent><SelectGroup>
                  {(employees.data?.items ?? []).map((e) => <SelectItem key={e.id} value={e.id}>{e.full_name}</SelectItem>)}
                </SelectGroup></SelectContent>
              </Select></Field>
            <Field><FieldLabel>Mẫu checklist</FieldLabel>
              <Select value={tpl} onValueChange={setTpl}>
                <SelectTrigger><SelectValue placeholder="Chọn mẫu" /></SelectTrigger>
                <SelectContent><SelectGroup>
                  {templates.map((t) => <SelectItem key={t.id} value={t.id}>{t.name}</SelectItem>)}
                </SelectGroup></SelectContent>
              </Select></Field>
            <Field><FieldLabel htmlFor="ps">Ngày bắt đầu</FieldLabel>
              <Input id="ps" type="date" required value={start} onChange={(e) => setStart(e.target.value)} /></Field>
          </FieldGroup>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
            <Button type="submit" disabled={!emp || !tpl || create.isPending}>
              {create.isPending && <Spinner data-icon="inline-start" />}Giao checklist</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function PlanDetail({ id }: { id: string }) {
  const plan = usePlan(id)
  if (plan.isLoading) return <Skeleton className="h-48 w-full" />
  if (!plan.data) return null
  return <ChecklistView plan={plan.data} mode="manager" />
}

export function OnboardingPage() {
  const me = useMe()
  const isHr = me.data ? hasRole(me.data.role, "hr") : false
  const plans = usePlans()
  const templates = useTemplates()
  const [selected, setSelected] = useState<string | null>(null)
  const [draft, setDraft] = useState<Draft | null>(null)
  const [assigning, setAssigning] = useState(false)
  const rows = plans.data ?? []
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Onboarding nhân viên mới" description="Giao checklist 7 ngày, theo dõi tiến độ và nghiệm thu từng việc."
        actions={isHr && <Button onClick={() => setAssigning(true)}><PlusIcon data-icon="inline-start" />Giao checklist</Button>} />
      <Tabs defaultValue="plans">
        <TabsList>
          <TabsTrigger value="plans">Đang theo dõi</TabsTrigger>
          {isHr && <TabsTrigger value="templates">Mẫu checklist</TabsTrigger>}
        </TabsList>
        <TabsContent value="plans" className="flex flex-col gap-4">
          <Panel>
            {plans.isLoading ? <Skeleton className="h-32 w-full" /> : rows.length === 0 ? (
              <Empty><EmptyHeader><EmptyTitle>Chưa có nhân viên nào đang onboarding</EmptyTitle>
                <EmptyDescription>{isHr ? "Bấm \"Giao checklist\" để bắt đầu." : "HR sẽ giao checklist cho nhân viên mới của bạn."}</EmptyDescription></EmptyHeader></Empty>
            ) : (
              <Table>
                <TableHeader><TableRow><TableHead>Nhân viên</TableHead><TableHead>Mẫu</TableHead>
                  <TableHead>Bắt đầu</TableHead><TableHead className="w-48">Tiến độ</TableHead><TableHead className="text-right" /></TableRow></TableHeader>
                <TableBody>
                  {rows.map((p) => (
                    <TableRow key={p.id}>
                      <TableCell className="font-medium">{p.employee_name}</TableCell>
                      <TableCell>{p.template_name}</TableCell>
                      <TableCell>{formatDate(p.start_date)}</TableCell>
                      <TableCell><Progress value={p.total ? (p.signed_off / p.total) * 100 : 0} />
                        <span className="text-xs text-muted-foreground">Nghiệm thu {p.signed_off}/{p.total}</span></TableCell>
                      <TableCell className="text-right">
                        <Button size="sm" variant="outline" onClick={() => setSelected(selected === p.id ? null : p.id)}>
                          {selected === p.id ? "Đóng" : "Xem & nghiệm thu"}</Button></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </Panel>
          {selected && <Panel title="Chi tiết checklist"><PlanDetail id={selected} /></Panel>}
        </TabsContent>
        {isHr && (
          <TabsContent value="templates">
            <Panel actions={<Button size="sm" onClick={() => setDraft({ name: "", job_title: "", items: [] })}>
              <PlusIcon data-icon="inline-start" />Tạo mẫu</Button>}>
              {(templates.data ?? []).length === 0 ? (
                <Empty><EmptyHeader><EmptyTitle>Chưa có mẫu checklist</EmptyTitle>
                  <EmptyDescription>Tạo mẫu và nhờ AI gợi ý theo chức danh để tiết kiệm thời gian.</EmptyDescription></EmptyHeader></Empty>
              ) : (
                <ul className="flex flex-col divide-y">
                  {(templates.data ?? []).map((t) => (
                    <li key={t.id} className="flex items-center justify-between gap-3 py-3">
                      <div><div className="text-sm font-medium">{t.name}</div>
                        <div className="text-xs text-muted-foreground">{t.job_title} · {t.items.length} việc</div></div>
                      <Button size="sm" variant="outline" onClick={() => setDraft(t)}>Sửa</Button>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </TabsContent>
        )}
      </Tabs>
      <TemplateDialog key={draft?.id ?? (draft ? "new" : "none")} draft={draft} onClose={() => setDraft(null)} />
      <AssignDialog open={assigning} templates={templates.data ?? []} onClose={() => setAssigning(false)} />
    </div>
  )
}
