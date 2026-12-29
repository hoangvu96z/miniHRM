import { CheckCircle2Icon, MessageSquareHeartIcon } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Textarea } from "@/components/ui/textarea"
import { type Survey, useMySurveys, useRespond } from "@/features/analytics/api"
import { cn } from "@/lib/utils"

function SurveyForm({ survey }: { survey: Survey }) {
  const respond = useRespond()
  const [vals, setVals] = useState<Record<string, number>>({})
  const [texts, setTexts] = useState<Record<string, string>>({})
  const ready = survey.questions.every((q) => q.kind !== "scale" || vals[q.id])
  const send = () =>
    respond.mutate({
      id: survey.id,
      answers: survey.questions.map((q) => (q.kind === "scale" ? { question_id: q.id, value: vals[q.id] } : { question_id: q.id, text: texts[q.id] ?? "" })),
    }, { onSuccess: () => toast.success("Cảm ơn bạn. Phản hồi của bạn được ghi ẩn danh."), onError: (e) => toast.error(e.message) })
  return (
    <Panel title={survey.title} description="Ẩn danh: hệ thống không lưu ai đã trả lời câu nào.">
      <div className="flex flex-col gap-5">
        {survey.questions.map((q) => (
          <div key={q.id} className="flex flex-col gap-2">
            <div className="text-sm font-medium">{q.text}</div>
            {q.kind === "scale" ? (
              <div className="flex items-center gap-2">
                <span className="text-xs text-muted-foreground">Không hài lòng</span>
                {[1, 2, 3, 4, 5].map((n) => (
                  <Button key={n} type="button" size="sm" variant={vals[q.id] === n ? "default" : "outline"} className={cn("w-9")}
                    aria-label={`${n} điểm`} onClick={() => setVals({ ...vals, [q.id]: n })}>{n}</Button>
                ))}
                <span className="text-xs text-muted-foreground">Rất hài lòng</span>
              </div>
            ) : (
              <Textarea rows={3} aria-label={q.text} value={texts[q.id] ?? ""} onChange={(e) => setTexts({ ...texts, [q.id]: e.target.value })} placeholder="Không bắt buộc. Đừng ghi tên hay thông tin cá nhân." />
            )}
          </div>
        ))}
        <div><Button disabled={!ready || respond.isPending} onClick={send}>{respond.isPending && <Spinner data-icon="inline-start" />}Gửi ẩn danh</Button></div>
      </div>
    </Panel>
  )
}

export function MySurveysPage() {
  const list = useMySurveys()
  const rows = list.data ?? []
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Khảo sát cho bạn" description="Vài câu hỏi ngắn, trả lời ẩn danh." />
      {list.isPending && <Skeleton className="h-40" />}
      {list.isError && <p className="text-sm text-destructive">Không tải được khảo sát. Vui lòng thử lại.</p>}
      {list.data && rows.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader><EmptyMedia variant="icon"><MessageSquareHeartIcon /></EmptyMedia>
          <EmptyTitle>Hiện chưa có khảo sát</EmptyTitle><EmptyDescription>Khi công ty gửi khảo sát mới, bạn sẽ thấy ở đây.</EmptyDescription></EmptyHeader></Empty>
      )}
      {rows.map((s) => s.answered ? (
        <Panel key={s.id} title={s.title}><div className="flex items-center gap-2 text-sm text-muted-foreground"><CheckCircle2Icon className="size-4" />Bạn đã trả lời khảo sát này. <Badge variant="secondary">Xong</Badge></div></Panel>
      ) : <SurveyForm key={s.id} survey={s} />)}
    </div>
  )
}
