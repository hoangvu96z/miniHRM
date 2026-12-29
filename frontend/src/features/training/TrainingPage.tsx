import { GraduationCapIcon, PlusIcon, RefreshCwIcon, UploadIcon } from "lucide-react"
import { useRef, useState, type FormEvent } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { useEmployees } from "@/features/employees/api"
import {
  type Course, type Question,
  useAssignCourse, useCourse, useCourses, usePublish, useRegenerate, useResults, useSaveQuestions, useUploadCourse,
} from "@/features/training/api"
import { formatDate } from "@/lib/format"

const STATUS: Record<Course["status"], { label: string; variant: "default" | "secondary" | "outline" | "destructive" }> = {
  generating: { label: "AI đang tạo câu hỏi", variant: "secondary" },
  draft: { label: "Bản nháp", variant: "outline" },
  published: { label: "Đã xuất bản", variant: "default" },
  failed: { label: "Lỗi", variant: "destructive" },
}

function UploadDialog({ onClose }: { onClose: () => void }) {
  const upload = useUploadCourse()
  const ref = useRef<HTMLInputElement>(null)
  const [title, setTitle] = useState("")
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const file = ref.current?.files?.[0]
    if (!file) return toast.error("Hãy chọn file PDF hoặc Word.")
    upload.mutate({ title, file }, {
      onSuccess: () => { toast.success("Đã tải lên. AI đang tạo câu hỏi, chờ khoảng 1 phút."); onClose() },
      onError: (err) => toast.error(err.message),
    })
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent><form onSubmit={submit}>
        <DialogHeader><DialogTitle>Tải tài liệu đào tạo</DialogTitle>
          <DialogDescription>File PDF hoặc Word (tối đa 10 MB). AI sẽ tạo 10 câu trắc nghiệm để bạn chỉnh sửa trước khi giao.</DialogDescription></DialogHeader>
        <FieldGroup className="py-4">
          <Field><FieldLabel htmlFor="tr-title">Tên bài</FieldLabel><Input id="tr-title" required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Quy trình bán hàng" /></Field>
          <Field><FieldLabel htmlFor="tr-file">Tài liệu</FieldLabel><Input id="tr-file" ref={ref} type="file" accept=".pdf,.docx" required /></Field>
        </FieldGroup>
        <DialogFooter><Button type="button" variant="outline" onClick={onClose}>Hủy</Button>
          <Button type="submit" disabled={upload.isPending}>{upload.isPending ? <Spinner data-icon="inline-start" /> : <UploadIcon data-icon="inline-start" />}Tải lên</Button></DialogFooter>
      </form></DialogContent>
    </Dialog>
  )
}

function QuestionsEditor({ course }: { course: NonNullable<ReturnType<typeof useCourse>["data"]> }) {
  const save = useSaveQuestions()
  const publish = usePublish()
  const assign = useAssignCourse()
  const employees = useEmployees()
  const [qs, setQs] = useState<Question[]>(course.questions)
  const [ids, setIds] = useState<string[]>([])
  const patch = (i: number, p: Partial<Question>) => setQs(qs.map((q, j) => (j === i ? { ...q, ...p } : q)))
  const onErr = (e: Error) => toast.error(e.message)
  const emps = (employees.data?.items ?? []).filter((e) => e.status !== "inactive")
  const body = qs.map(({ question, options, correct_index, source_quote }) => ({ question, options, correct_index, source_quote }))
  return (
    <div className="flex flex-col gap-4">
      {qs.map((q, i) => (
        <div key={i} className="flex flex-col gap-2 rounded-lg border p-3">
          <Textarea aria-label={`Câu ${i + 1}`} rows={2} value={q.question} onChange={(e) => patch(i, { question: e.target.value })} />
          {q.options.map((o, j) => (
            <div key={j} className="flex items-center gap-2">
              <input type="radio" aria-label={`Đáp án đúng câu ${i + 1}`} className="accent-primary" name={`c${i}`} checked={q.correct_index === j} onChange={() => patch(i, { correct_index: j })} />
              <Input aria-label={`Đáp án ${j + 1}`} value={o} onChange={(e) => patch(i, { options: q.options.map((x, k) => (k === j ? e.target.value : x)) })} />
            </div>
          ))}
          <p className="text-xs text-muted-foreground">Trích từ tài liệu: {q.source_quote || "—"}</p>
        </div>
      ))}
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" disabled={save.isPending} onClick={() => save.mutate({ id: course.id, questions: body }, { onSuccess: () => toast.success("Đã lưu câu hỏi"), onError: onErr })}>
          {save.isPending && <Spinner data-icon="inline-start" />}Lưu chỉnh sửa</Button>
        <Button disabled={publish.isPending || qs.length === 0}
          onClick={() => save.mutate({ id: course.id, questions: body }, {
            onSuccess: () => publish.mutate(course.id, { onSuccess: () => toast.success("Đã xuất bản"), onError: onErr }), onError: onErr })}>
          {course.status === "published" ? "Lưu và xuất bản lại" : "Xuất bản"}</Button>
      </div>
      {course.status === "published" && (
        <Panel title="Giao cho nhân viên">
          <div className="flex max-h-48 flex-col gap-2 overflow-y-auto">
            {emps.map((e) => (
              <label key={e.id} className="flex items-center gap-2 text-sm">
                <Checkbox checked={ids.includes(e.id)} onCheckedChange={(c) => setIds(c ? [...ids, e.id] : ids.filter((x) => x !== e.id))} />{e.full_name}
              </label>
            ))}
          </div>
          <Button className="mt-3" disabled={ids.length === 0 || assign.isPending}
            onClick={() => assign.mutate({ id: course.id, employee_ids: ids }, { onSuccess: (r) => { toast.success(`Đã giao cho ${r.assigned} người mới`); setIds([]) }, onError: onErr })}>Giao bài</Button>
        </Panel>
      )}
    </div>
  )
}

function ResultsTable({ id }: { id: string }) {
  const res = useResults(id)
  if (res.isPending) return <Skeleton className="h-24" />
  if (!res.data?.length) return <p className="text-sm text-muted-foreground">Chưa giao cho ai.</p>
  return (
    <div className="overflow-hidden rounded-lg border">
      <Table>
        <TableHeader><TableRow className="bg-muted hover:bg-muted"><TableHead>Nhân viên</TableHead><TableHead>Điểm cao nhất</TableHead><TableHead>Số lần làm</TableHead></TableRow></TableHeader>
        <TableBody>{res.data.map((r) => (
          <TableRow key={r.employee_id}><TableCell className="font-medium">{r.employee_name}</TableCell>
            <TableCell className="tabular-nums">{r.best_score === null ? "Chưa làm" : `${r.best_score}/${r.total}`}</TableCell>
            <TableCell className="tabular-nums">{r.attempts}</TableCell></TableRow>
        ))}</TableBody>
      </Table>
    </div>
  )
}

function CourseSheet({ id, onClose }: { id: string; onClose: () => void }) {
  const course = useCourse(id)
  const regen = useRegenerate()
  const c = course.data
  return (
    <Sheet open onOpenChange={(o) => !o && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-2xl">
        <SheetHeader><SheetTitle>{c?.title ?? "Bài đào tạo"}</SheetTitle><SheetDescription>{c?.filename}</SheetDescription></SheetHeader>
        <div className="flex flex-col gap-4 p-4">
          {!c && <Skeleton className="h-64" />}
          {c?.status === "generating" && <Alert><Spinner /><AlertTitle>AI đang đọc tài liệu</AlertTitle><AlertDescription>Trang tự cập nhật khi xong.</AlertDescription></Alert>}
          {c?.status === "failed" && (
            <Alert variant="destructive"><AlertTitle>Không tạo được câu hỏi</AlertTitle>
              <AlertDescription>{c.error} <Button size="sm" variant="outline" className="mt-2" disabled={regen.isPending} onClick={() => regen.mutate(c.id)}><RefreshCwIcon data-icon="inline-start" />Thử lại</Button></AlertDescription></Alert>
          )}
          {c && (c.status === "draft" || c.status === "published") && (
            <Tabs defaultValue="questions">
              <TabsList><TabsTrigger value="questions">Câu hỏi</TabsTrigger><TabsTrigger value="results">Kết quả</TabsTrigger></TabsList>
              <TabsContent value="questions" className="pt-3"><QuestionsEditor key={c.id + c.questions.length} course={c} /></TabsContent>
              <TabsContent value="results" className="pt-3"><ResultsTable id={c.id} /></TabsContent>
            </Tabs>
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}

export function TrainingPage() {
  const list = useCourses()
  const [creating, setCreating] = useState(false)
  const [open, setOpen] = useState<string | null>(null)
  const rows = list.data ?? []
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Đào tạo nội bộ" description="Tải nội quy hoặc quy trình, AI tạo bài trắc nghiệm, giao cho nhân viên và chấm điểm tự động."
        actions={<Button onClick={() => setCreating(true)}><PlusIcon data-icon="inline-start" />Tải tài liệu</Button>} />
      {list.isPending && <Skeleton className="h-48" />}
      {list.isError && <p className="text-sm text-destructive">Không tải được danh sách. Vui lòng thử lại.</p>}
      {list.data && rows.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader>
          <EmptyMedia variant="icon"><GraduationCapIcon /></EmptyMedia>
          <EmptyTitle>Chưa có bài đào tạo</EmptyTitle>
          <EmptyDescription>Tải lên file PDF hoặc Word, AI sẽ tạo 10 câu hỏi trắc nghiệm.</EmptyDescription>
        </EmptyHeader><EmptyContent><Button onClick={() => setCreating(true)}><PlusIcon data-icon="inline-start" />Tải tài liệu</Button></EmptyContent></Empty>
      )}
      {rows.length > 0 && (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader><TableRow className="bg-muted hover:bg-muted"><TableHead>Bài</TableHead><TableHead>Ngày tạo</TableHead><TableHead>Trạng thái</TableHead></TableRow></TableHeader>
            <TableBody>{rows.map((c) => (
              <TableRow key={c.id} className="cursor-pointer" onClick={() => setOpen(c.id)}>
                <TableCell><div className="font-medium">{c.title}</div><div className="text-xs text-muted-foreground">{c.filename}</div></TableCell>
                <TableCell className="tabular-nums">{formatDate(c.created_at)}</TableCell>
                <TableCell><Badge variant={STATUS[c.status].variant}>{STATUS[c.status].label}</Badge></TableCell>
              </TableRow>
            ))}</TableBody>
          </Table>
        </div>
      )}
      {creating && <UploadDialog onClose={() => setCreating(false)} />}
      {open && <CourseSheet id={open} onClose={() => setOpen(null)} />}
    </div>
  )
}
