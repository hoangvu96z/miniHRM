import { BookOpenCheckIcon } from "lucide-react"
import { useState } from "react"
import { Link, useParams } from "react-router"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { type AttemptResult, useAttempt, useMyCourses, useQuiz } from "@/features/training/api"
import { cn } from "@/lib/utils"

export function MyTrainingPage() {
  const list = useMyCourses()
  const rows = list.data ?? []
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Bài kiểm tra của tôi" description="Đọc tài liệu rồi làm bài trắc nghiệm ngắn. Bạn có thể làm lại nhiều lần." />
      {list.isPending && <Skeleton className="h-40" />}
      {list.isError && <p className="text-sm text-destructive">Không tải được danh sách. Vui lòng thử lại.</p>}
      {list.data && rows.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader>
          <EmptyMedia variant="icon"><BookOpenCheckIcon /></EmptyMedia>
          <EmptyTitle>Chưa có bài nào được giao</EmptyTitle>
          <EmptyDescription>Khi HR giao bài, bạn sẽ thấy ở đây.</EmptyDescription>
        </EmptyHeader></Empty>
      )}
      <div className="grid gap-3 md:grid-cols-2">
        {rows.map((c) => (
          <Panel key={c.course_id} title={c.title}
            actions={c.best_score !== null ? <Badge>{c.best_score}/{c.total} điểm</Badge> : <Badge variant="secondary">Chưa làm</Badge>}>
            <Button asChild><Link to={`/training/my/${c.course_id}`}>{c.attempts ? "Làm lại" : "Làm bài"}</Link></Button>
          </Panel>
        ))}
      </div>
    </div>
  )
}

export function QuizPage() {
  const { courseId = "" } = useParams()
  const quiz = useQuiz(courseId)
  const attempt = useAttempt(courseId)
  const [answers, setAnswers] = useState<Record<number, number>>({})
  const [result, setResult] = useState<AttemptResult | null>(null)
  const qs = quiz.data?.questions ?? []
  const complete = qs.length > 0 && qs.every((_, i) => answers[i] !== undefined)

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <PageHeader title={quiz.data?.title ?? "Bài kiểm tra"} description={result ? undefined : "Chọn một đáp án cho mỗi câu."}
        actions={<Button variant="outline" asChild><Link to="/training/my">Quay lại</Link></Button>} />
      {quiz.isPending && <Skeleton className="h-64" />}
      {quiz.isError && <p className="text-sm text-destructive">Không mở được bài này. Có thể bài chưa được giao cho bạn.</p>}
      {result && (
        <Panel><div className="text-center">
          <div className="text-4xl font-semibold tabular-nums">{result.score}/{result.total}</div>
          <p className="mt-1 text-sm text-muted-foreground">Xem lại các câu bên dưới, kèm đoạn trong tài liệu.</p>
          <Button className="mt-3" onClick={() => { setResult(null); setAnswers({}) }}>Làm lại</Button>
        </div></Panel>
      )}
      {qs.map((q, i) => {
        const d = result?.details[i]
        return (
          <Panel key={q.id} title={`Câu ${i + 1}. ${q.question}`}>
            <div className="flex flex-col gap-2">
              {q.options.map((o, j) => {
                const chosen = (d ? d.chosen : answers[i]) === j
                const isRight = d && d.correct_index === j
                return (
                  <label key={j} className={cn("flex cursor-pointer items-center gap-3 rounded-lg border p-3 text-sm",
                    chosen && !d && "border-primary bg-accent",
                    isRight && "border-primary bg-accent",
                    d && chosen && !d.is_correct && "border-destructive")}>
                    <input type="radio" name={`q${i}`} className="accent-primary" checked={chosen} disabled={!!result}
                      onChange={() => setAnswers({ ...answers, [i]: j })} />
                    <span>{o}</span>
                    {isRight && <Badge className="ml-auto">Đáp án đúng</Badge>}
                  </label>
                )
              })}
              {d && d.source_quote && <p className="text-xs text-muted-foreground">Trích từ tài liệu: “{d.source_quote}”</p>}
            </div>
          </Panel>
        )
      })}
      {!result && qs.length > 0 && (
        <div className="flex justify-end">
          <Button disabled={!complete || attempt.isPending}
            onClick={() => attempt.mutate(qs.map((_, i) => answers[i]), { onSuccess: setResult, onError: (e) => toast.error(e.message) })}>
            {attempt.isPending && <Spinner data-icon="inline-start" />}Nộp bài
          </Button>
        </div>
      )}
    </div>
  )
}
