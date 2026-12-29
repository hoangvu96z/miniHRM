import { MessageSquareHeartIcon, PlusIcon, SparklesIcon, Trash2Icon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Progress } from "@/components/ui/progress"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { type Survey, useCloseSurvey, useCreateSurvey, useSummarizeSurvey, useSurveyResults, useSurveys } from "@/features/analytics/api"
import { formatDate } from "@/lib/format"

type Q = { text: string; kind: "scale" | "text" }

function CreateDialog({ onClose }: { onClose: () => void }) {
  const create = useCreateSurvey()
  const [title, setTitle] = useState("")
  const [qs, setQs] = useState<Q[]>([{ text: "", kind: "scale" }])
  const set = (i: number, p: Partial<Q>) => setQs(qs.map((q, j) => (j === i ? { ...q, ...p } : q)))
  const submit = (e: FormEvent) => {
    e.preventDefault()
    create.mutate({ title, questions: qs }, { onSuccess: () => { toast.success("Đã tạo khảo sát"); onClose() }, onError: (err) => toast.error(err.message) })
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl"><form onSubmit={submit}>
        <DialogHeader><DialogTitle>Tạo khảo sát ẩn danh</DialogTitle>
          <DialogDescription>Tối đa 5 câu. Kết quả chỉ hiện khi có ít nhất 3 người trả lời để không ai bị nhận ra.</DialogDescription></DialogHeader>
        <FieldGroup className="py-4">
          <Field><FieldLabel htmlFor="sv-title">Tên khảo sát</FieldLabel><Input id="sv-title" required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Khảo sát quý 1" /></Field>
          {qs.map((q, i) => (
            <div key={i} className="grid grid-cols-[1fr_10rem_auto] items-end gap-2">
              <Field><FieldLabel htmlFor={`sv-q${i}`}>Câu {i + 1}</FieldLabel><Input id={`sv-q${i}`} required value={q.text} onChange={(e) => set(i, { text: e.target.value })} /></Field>
              <Select value={q.kind} onValueChange={(v) => set(i, { kind: v as Q["kind"] })}>
                <SelectTrigger aria-label="Kiểu trả lời"><SelectValue /></SelectTrigger>
                <SelectContent><SelectGroup><SelectItem value="scale">Chấm 1 đến 5</SelectItem><SelectItem value="text">Ý kiến tự do</SelectItem></SelectGroup></SelectContent>
              </Select>
              <Button type="button" size="icon" variant="ghost" aria-label="Xóa câu hỏi" disabled={qs.length === 1} onClick={() => setQs(qs.filter((_, j) => j !== i))}><Trash2Icon /></Button>
            </div>
          ))}
          {qs.length < 5 && <div><Button type="button" variant="outline" onClick={() => setQs([...qs, { text: "", kind: "text" }])}><PlusIcon data-icon="inline-start" />Thêm câu hỏi</Button></div>}
        </FieldGroup>
        <DialogFooter><Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
          <Button type="submit" disabled={create.isPending}>{create.isPending && <Spinner data-icon="inline-start" />}Tạo khảo sát</Button></DialogFooter>
      </form></DialogContent>
    </Dialog>
  )
}

function Results({ survey }: { survey: Survey }) {
  const res = useSurveyResults(survey.id)
  const summarize = useSummarizeSurvey()
  const close = useCloseSurvey()
  const r = res.data
  return (
    <Panel title={survey.title} description={`Tạo ngày ${formatDate(survey.created_on)}. ${r?.response_count ?? survey.response_count ?? 0} phản hồi.`}
      actions={<>
        <Badge variant={survey.status === "open" ? "default" : "secondary"}>{survey.status === "open" ? "Đang mở" : "Đã đóng"}</Badge>
        {survey.status === "open" && <Button size="sm" variant="outline" disabled={close.isPending} onClick={() => close.mutate(survey.id, { onError: (e) => toast.error(e.message) })}>Đóng khảo sát</Button>}
      </>}>
      {res.isPending && <Skeleton className="h-20" />}
      {r?.hidden && <p className="text-sm text-muted-foreground">Cần ít nhất {r.min_responses} phản hồi mới xem được kết quả (hiện có {r.response_count}). Quy định này bảo vệ sự ẩn danh.</p>}
      {r && !r.hidden && (
        <div className="flex flex-col gap-5">
          {r.scales.map((s) => (
            <div key={s.question_id} className="flex flex-col gap-1">
              <div className="flex justify-between text-sm"><span className="font-medium">{s.text}</span><span className="tabular-nums">{s.average ?? "—"}/5</span></div>
              <Progress value={((s.average ?? 0) / 5) * 100} />
            </div>
          ))}
          {r.text_answers >= r.min_responses && (
            <div className="flex flex-col gap-2">
              <div className="flex items-center justify-between"><span className="text-sm font-medium">Ý kiến tự do ({r.text_answers} câu trả lời)</span>
                <Button size="sm" variant="outline" disabled={summarize.isPending}
                  onClick={() => summarize.mutate(survey.id, { onError: (e) => toast.error(e.message) })}>
                  {summarize.isPending ? <Spinner data-icon="inline-start" /> : <SparklesIcon data-icon="inline-start" />}{r.summary ? "Tóm tắt lại" : "AI tóm tắt"}</Button></div>
              {r.summary?.themes.map((t) => (
                <div key={t.theme} className="flex flex-col gap-1">
                  <div className="flex justify-between text-sm"><span>{t.theme}</span><span className="tabular-nums">{t.percent}%</span></div>
                  <Progress value={t.percent} />
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </Panel>
  )
}

export function SurveysPage() {
  const list = useSurveys()
  const [creating, setCreating] = useState(false)
  const rows = list.data ?? []
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Khảo sát ẩn danh" description="Hỏi nhanh tâm lý đội ngũ. Hệ thống không lưu ai đã trả lời câu nào."
        actions={<Button onClick={() => setCreating(true)}><PlusIcon data-icon="inline-start" />Tạo khảo sát</Button>} />
      {list.isPending && <Skeleton className="h-40" />}
      {list.isError && <p className="text-sm text-destructive">Không tải được danh sách. Vui lòng thử lại.</p>}
      {list.data && rows.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader><EmptyMedia variant="icon"><MessageSquareHeartIcon /></EmptyMedia>
          <EmptyTitle>Chưa có khảo sát</EmptyTitle><EmptyDescription>Tạo khảo sát 3 đến 5 câu, nhân viên trả lời ẩn danh, AI gom các ý kiến thành nhóm.</EmptyDescription></EmptyHeader>
          <EmptyContent><Button onClick={() => setCreating(true)}><PlusIcon data-icon="inline-start" />Tạo khảo sát</Button></EmptyContent></Empty>
      )}
      {rows.map((s) => <Results key={s.id} survey={s} />)}
      {creating && <CreateDialog onClose={() => setCreating(false)} />}
    </div>
  )
}
