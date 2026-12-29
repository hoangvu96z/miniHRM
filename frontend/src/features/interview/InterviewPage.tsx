import { DownloadIcon, SendIcon, SparklesIcon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"
import { useJobs } from "@/api/hooks"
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
  type Template,
  type TopCandidate,
  useCreateOffer,
  useCreateSchedule,
  useOffers,
  useQuestions,
  useRequestQuestions,
  useSaveTemplate,
  useSchedules,
  useSendInvite,
  useSendOffer,
  useTemplates,
  useTopCandidates,
} from "@/features/interview/api"
import { formatDate, formatDateTime } from "@/lib/format"

const KIND_LABEL: Record<string, string> = {
  invite_email: "Email mời phỏng vấn",
  invite_zalo: "Tin Zalo mời phỏng vấn",
  offer_letter: "Thư mời nhận việc (Offer)",
}
const SCHEDULE_STATUS = { scheduled: "Đã lên lịch", done: "Đã phỏng vấn", cancelled: "Đã hủy" } as const

function QuestionsView({ candidateId }: { candidateId: string }) {
  const q = useQuestions(candidateId)
  if (q.isLoading) return <Skeleton className="h-24 w-full" />
  if (!q.data) return <p className="text-sm text-muted-foreground">Chưa có câu hỏi. Chọn ứng viên và bấm "Tạo câu hỏi".</p>
  return (
    <ol className="flex list-decimal flex-col gap-3 pl-5">
      {q.data.questions.map((x, i) => (
        <li key={i} className="text-sm">
          <p className="font-medium">{x.question}</p>
          <p className="text-muted-foreground">
            {x.criterion && <Badge variant="outline" className="mr-2">{x.criterion}</Badge>}
            {x.purpose}
          </p>
        </li>
      ))}
    </ol>
  )
}

function ScheduleDialog({ candidate, onClose }: { candidate: TopCandidate | null; onClose: () => void }) {
  const create = useCreateSchedule()
  const employees = useEmployees()
  const [at, setAt] = useState("")
  const [location, setLocation] = useState("")
  const [interviewer, setInterviewer] = useState<string>("none")
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!candidate) return
    create.mutate(
      {
        candidate_id: candidate.candidate_id,
        scheduled_at: new Date(at).toISOString(),
        location,
        interviewer_id: interviewer === "none" ? null : interviewer,
      },
      {
        onSuccess: () => { toast.success("Đã lên lịch phỏng vấn"); onClose() },
        onError: (err) => toast.error(err.message),
      },
    )
  }
  return (
    <Dialog open={!!candidate} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <form onSubmit={submit}>
          <DialogHeader>
            <DialogTitle>Lên lịch phỏng vấn: {candidate?.name}</DialogTitle>
            <DialogDescription>Sau khi lưu, bạn có thể gửi lời mời qua email hoặc Zalo.</DialogDescription>
          </DialogHeader>
          <FieldGroup className="py-4">
            <Field><FieldLabel htmlFor="sat">Thời gian</FieldLabel>
              <Input id="sat" type="datetime-local" required value={at} onChange={(e) => setAt(e.target.value)} /></Field>
            <Field><FieldLabel htmlFor="sloc">Địa điểm hoặc link họp online</FieldLabel>
              <Input id="sloc" required value={location} onChange={(e) => setLocation(e.target.value)} /></Field>
            <Field><FieldLabel>Người phỏng vấn</FieldLabel>
              <Select value={interviewer} onValueChange={setInterviewer}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent><SelectGroup>
                  <SelectItem value="none">Chưa chọn</SelectItem>
                  {(employees.data?.items ?? []).map((e) => <SelectItem key={e.id} value={e.id}>{e.full_name}</SelectItem>)}
                </SelectGroup></SelectContent>
              </Select></Field>
          </FieldGroup>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
            <Button type="submit" disabled={create.isPending}>{create.isPending && <Spinner data-icon="inline-start" />}Lưu lịch</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function OfferDialog({ candidate, onClose }: { candidate: TopCandidate | null; onClose: () => void }) {
  const create = useCreateOffer()
  const [salary, setSalary] = useState("")
  const [start, setStart] = useState("")
  const [location, setLocation] = useState("")
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!candidate) return
    create.mutate(
      { candidate_id: candidate.candidate_id, salary, start_date: start || null, location },
      {
        onSuccess: () => { toast.success("Đã tạo thư mời nhận việc"); onClose() },
        onError: (err) => toast.error(err.message),
      },
    )
  }
  return (
    <Dialog open={!!candidate} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <form onSubmit={submit}>
          <DialogHeader>
            <DialogTitle>Tạo thư mời nhận việc: {candidate?.name}</DialogTitle>
            <DialogDescription>Thư được điền sẵn tên, vị trí và công ty. Bạn tải về file Word hoặc gửi email.</DialogDescription>
          </DialogHeader>
          <FieldGroup className="py-4">
            <Field><FieldLabel htmlFor="osal">Mức lương</FieldLabel>
              <Input id="osal" placeholder="Ví dụ: 15.000.000 VND/tháng" value={salary} onChange={(e) => setSalary(e.target.value)} /></Field>
            <Field><FieldLabel htmlFor="ostart">Ngày nhận việc</FieldLabel>
              <Input id="ostart" type="date" value={start} onChange={(e) => setStart(e.target.value)} /></Field>
            <Field><FieldLabel htmlFor="oloc">Địa điểm làm việc</FieldLabel>
              <Input id="oloc" value={location} onChange={(e) => setLocation(e.target.value)} /></Field>
          </FieldGroup>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
            <Button type="submit" disabled={create.isPending}>{create.isPending && <Spinner data-icon="inline-start" />}Tạo thư</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function TemplateEditor({ t, placeholders }: { t: Template; placeholders: string[] }) {
  const save = useSaveTemplate()
  const [f, setF] = useState(t)
  return (
    <div className="flex flex-col gap-3 rounded-lg border p-4">
      <h3 className="text-sm font-semibold">{KIND_LABEL[t.kind] ?? t.kind}</h3>
      {t.kind !== "invite_zalo" && (
        <Input aria-label="Tiêu đề" value={f.subject} onChange={(e) => setF({ ...f, subject: e.target.value })} />
      )}
      <Textarea aria-label="Nội dung" rows={8} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} />
      <p className="text-xs text-muted-foreground">Chỗ điền tự động: {placeholders.join(", ")}</p>
      <div>
        <Button size="sm" disabled={save.isPending} onClick={() =>
          save.mutate(f, { onSuccess: () => toast.success("Đã lưu mẫu"), onError: (err) => toast.error(err.message) })}>
          Lưu mẫu
        </Button>
      </div>
    </div>
  )
}

export function InterviewPage() {
  const jobs = useJobs()
  const [jobId, setJobId] = useState("")
  const [limit, setLimit] = useState("10")
  const top = useTopCandidates(jobId, Number(limit))
  const [picked, setPicked] = useState<Set<string>>(new Set())
  const [viewing, setViewing] = useState<string | null>(null)
  const [scheduling, setScheduling] = useState<TopCandidate | null>(null)
  const [offering, setOffering] = useState<TopCandidate | null>(null)
  const request = useRequestQuestions(jobId)
  const schedules = useSchedules(jobId)
  const offers = useOffers(jobId)
  const invite = useSendInvite()
  const sendOffer = useSendOffer()
  const templates = useTemplates()
  const rows = top.data ?? []
  const toggle = (id: string, on: boolean) => {
    const next = new Set(picked)
    if (on) next.add(id)
    else next.delete(id)
    setPicked(next)
  }
  const send = (id: string, channels: ("email" | "zalo")[]) =>
    invite.mutate({ id, channels }, {
      onSuccess: (r) => toast.success(`Đã xếp hàng gửi: ${r.queued.join(", ")}`),
      onError: (err) => toast.error(err.message),
    })

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Phỏng vấn & thư mời" description="Chọn vị trí, chọn ứng viên top đầu, tạo câu hỏi xoáy vào điểm yếu, lên lịch và gửi thư mời." />
      <Panel title="1. Chọn vị trí và ứng viên">
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-end gap-4">
            <Field className="w-72"><FieldLabel>Vị trí tuyển dụng</FieldLabel>
              <Select value={jobId} onValueChange={(v) => { setJobId(v); setPicked(new Set()); setViewing(null) }}>
                <SelectTrigger><SelectValue placeholder="Chọn vị trí" /></SelectTrigger>
                <SelectContent><SelectGroup>
                  {(jobs.data ?? []).map((j) => <SelectItem key={j.id} value={j.id}>{j.title}</SelectItem>)}
                </SelectGroup></SelectContent>
              </Select></Field>
            <Field className="w-40"><FieldLabel>Số ứng viên top</FieldLabel>
              <Select value={limit} onValueChange={setLimit}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent><SelectGroup>
                  {["5", "10", "15", "20"].map((n) => <SelectItem key={n} value={n}>Top {n}</SelectItem>)}
                </SelectGroup></SelectContent>
              </Select></Field>
            <Button disabled={picked.size === 0 || request.isPending} onClick={() =>
              request.mutate([...picked], {
                onSuccess: (r) => toast.success(`Đang tạo câu hỏi cho ${r.queued} ứng viên, vui lòng đợi ít phút`),
                onError: (err) => toast.error(err.message),
              })}>
              {request.isPending ? <Spinner data-icon="inline-start" /> : <SparklesIcon data-icon="inline-start" />}
              Tạo câu hỏi ({picked.size})
            </Button>
          </div>
          {!jobId ? (
            <Empty><EmptyHeader><EmptyTitle>Chưa chọn vị trí</EmptyTitle>
              <EmptyDescription>Chọn một vị trí đã lọc CV để xem ứng viên điểm cao nhất.</EmptyDescription></EmptyHeader></Empty>
          ) : top.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : top.isError ? (
            <p className="text-sm text-destructive">{top.error.message}</p>
          ) : rows.length === 0 ? (
            <Empty><EmptyHeader><EmptyTitle>Chưa có ứng viên được chấm điểm</EmptyTitle>
              <EmptyDescription>Hãy tải CV lên vị trí này trước.</EmptyDescription></EmptyHeader></Empty>
          ) : (
            <Table>
              <TableHeader><TableRow>
                <TableHead className="w-10" /><TableHead>Ứng viên</TableHead><TableHead>Điểm</TableHead>
                <TableHead>Điểm còn yếu</TableHead><TableHead className="text-right">Thao tác</TableHead>
              </TableRow></TableHeader>
              <TableBody>
                {rows.map((c) => (
                  <TableRow key={c.candidate_id}>
                    <TableCell><Checkbox aria-label={`Chọn ${c.name}`} checked={picked.has(c.candidate_id)}
                      onCheckedChange={(v) => toggle(c.candidate_id, v === true)} /></TableCell>
                    <TableCell><div className="font-medium">{c.name}</div>
                      <div className="text-xs text-muted-foreground">{c.headline}</div></TableCell>
                    <TableCell className="tabular-nums">{Math.round(c.total)}</TableCell>
                    <TableCell><div className="flex flex-wrap gap-1">
                      {c.gaps.map((g) => <Badge key={g} variant="outline">{g}</Badge>)}</div></TableCell>
                    <TableCell className="text-right"><div className="flex justify-end gap-2">
                      <Button size="sm" variant="outline" disabled={!c.has_questions} onClick={() => setViewing(c.candidate_id)}>
                        {c.has_questions ? "Xem câu hỏi" : "Chưa có câu hỏi"}</Button>
                      <Button size="sm" variant="outline" onClick={() => setScheduling(c)}>Lên lịch</Button>
                      <Button size="sm" variant="outline" onClick={() => setOffering(c)}>Tạo offer</Button>
                    </div></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </div>
      </Panel>

      <Tabs defaultValue="questions">
        <TabsList>
          <TabsTrigger value="questions">Câu hỏi phỏng vấn</TabsTrigger>
          <TabsTrigger value="schedules">Lịch & lời mời</TabsTrigger>
          <TabsTrigger value="offers">Thư mời nhận việc</TabsTrigger>
          <TabsTrigger value="templates">Mẫu tin nhắn</TabsTrigger>
        </TabsList>
        <TabsContent value="questions">
          <Panel>{viewing ? <QuestionsView candidateId={viewing} /> :
            <p className="text-sm text-muted-foreground">Bấm "Xem câu hỏi" ở ứng viên để hiển thị tại đây.</p>}</Panel>
        </TabsContent>
        <TabsContent value="schedules">
          <Panel>
            {(schedules.data ?? []).length === 0 ? <p className="text-sm text-muted-foreground">Chưa có lịch phỏng vấn.</p> : (
              <Table>
                <TableHeader><TableRow><TableHead>Ứng viên</TableHead><TableHead>Thời gian</TableHead>
                  <TableHead>Địa điểm</TableHead><TableHead>Người phỏng vấn</TableHead><TableHead>Trạng thái</TableHead>
                  <TableHead className="text-right">Gửi lời mời</TableHead></TableRow></TableHeader>
                <TableBody>
                  {(schedules.data ?? []).map((s) => (
                    <TableRow key={s.id}>
                      <TableCell className="font-medium">{s.candidate_name}</TableCell>
                      <TableCell>{formatDateTime(s.scheduled_at)}</TableCell>
                      <TableCell>{s.location}</TableCell>
                      <TableCell>{s.interviewer_name ?? "-"}</TableCell>
                      <TableCell><Badge variant="secondary">{SCHEDULE_STATUS[s.status]}</Badge>
                        {s.invite_sent_at && <span className="ml-2 text-xs text-muted-foreground">Đã gửi mời</span>}</TableCell>
                      <TableCell className="text-right"><div className="flex justify-end gap-2">
                        <Button size="sm" variant="outline" disabled={invite.isPending} onClick={() => send(s.id, ["email"])}>
                          <SendIcon data-icon="inline-start" />Email</Button>
                        <Button size="sm" variant="outline" disabled={invite.isPending} onClick={() => send(s.id, ["zalo"])}>
                          <SendIcon data-icon="inline-start" />Zalo</Button>
                      </div></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </Panel>
        </TabsContent>
        <TabsContent value="offers">
          <Panel>
            {(offers.data ?? []).length === 0 ? <p className="text-sm text-muted-foreground">Chưa có thư mời nhận việc.</p> : (
              <div className="flex flex-col gap-4">
                {(offers.data ?? []).map((o) => (
                  <div key={o.id} className="flex flex-col gap-2 rounded-lg border p-4">
                    <div className="flex items-center justify-between gap-2">
                      <div className="text-sm font-medium">{o.position}
                        {o.start_date && <span className="ml-2 text-muted-foreground">Nhận việc {formatDate(o.start_date)}</span>}</div>
                      <div className="flex gap-2">
                        <Button size="sm" variant="outline" asChild>
                          <a href={`/api/interview/offers/${o.id}/docx`}><DownloadIcon data-icon="inline-start" />Tải file Word</a>
                        </Button>
                        <Button size="sm" disabled={sendOffer.isPending} onClick={() =>
                          sendOffer.mutate(o.id, { onSuccess: () => toast.success("Đã xếp hàng gửi email"), onError: (err) => toast.error(err.message) })}>
                          {o.sent_at ? "Gửi lại email" : "Gửi email"}</Button>
                      </div>
                    </div>
                    <pre className="font-sans text-sm whitespace-pre-wrap text-muted-foreground">{o.body}</pre>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </TabsContent>
        <TabsContent value="templates">
          <Panel>
            {templates.isLoading ? <Skeleton className="h-40 w-full" /> : (
              <div className="grid gap-4 lg:grid-cols-2">
                {(templates.data?.items ?? []).map((t) => (
                  <TemplateEditor key={t.kind + t.body} t={t} placeholders={templates.data?.placeholders ?? []} />
                ))}
              </div>
            )}
          </Panel>
        </TabsContent>
      </Tabs>
      <ScheduleDialog key={scheduling?.candidate_id ?? "s"} candidate={scheduling} onClose={() => setScheduling(null)} />
      <OfferDialog key={offering?.candidate_id ?? "o"} candidate={offering} onClose={() => setOffering(null)} />
    </div>
  )
}
