import { BookOpenTextIcon, SendIcon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Button } from "@/components/ui/button"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { type PolicyAnswer, useAskPolicy, usePolicyStatus } from "@/features/policy/api"

const EXAMPLES = ["Một năm tôi được nghỉ phép mấy ngày?", "Lương được trả vào ngày nào?", "Thanh toán chi phí công tác như thế nào?"]

function AnswerCard({ a }: { a: PolicyAnswer }) {
  return (
    <Panel title={a.question}>
      <div className="flex flex-col gap-4">
        <p className="text-sm whitespace-pre-line">{a.answer}</p>
        {a.sources.length > 0 && (
          <div className="flex flex-col gap-2">
            <span className="text-xs font-medium text-muted-foreground">Trích từ nội quy</span>
            {a.sources.map((s) => (
              <blockquote key={`${s.chunk_id}-${s.quote.slice(0, 20)}`} className="rounded-lg border-l-2 bg-muted px-3 py-2 text-sm">
                {s.quote}
                <footer className="mt-1 text-xs text-muted-foreground">{s.document_title}</footer>
              </blockquote>
            ))}
          </div>
        )}
      </div>
    </Panel>
  )
}

export function PolicyAskPage() {
  const status = usePolicyStatus()
  const ask = useAskPolicy()
  const [q, setQ] = useState("")
  const [history, setHistory] = useState<PolicyAnswer[]>([])
  const send = (question: string) => {
    if (question.trim().length < 3) return
    ask.mutate(question.trim(), {
      onSuccess: (a) => { setHistory([a, ...history]); setQ("") },
      onError: (err) => toast.error(err.message),
    })
  }
  const submit = (e: FormEvent) => { e.preventDefault(); send(q) }
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <PageHeader title="Hỏi đáp nội quy" description="Hỏi bất cứ điều gì về nghỉ phép, lương thưởng, quy trình. Trợ lý trả lời dựa trên nội quy của công ty." />
      {status.isPending && <Skeleton className="h-24" />}
      {status.data?.ready_documents === 0 && (
        <Empty className="border bg-card"><EmptyHeader>
          <EmptyMedia variant="icon"><BookOpenTextIcon /></EmptyMedia>
          <EmptyTitle>Công ty chưa tải nội quy lên</EmptyTitle>
          <EmptyDescription>Nhờ bộ phận nhân sự tải file nội quy để dùng tính năng này.</EmptyDescription>
        </EmptyHeader></Empty>
      )}
      {!!status.data?.ready_documents && (
        <>
          <form onSubmit={submit} className="flex gap-2">
            <Input value={q} maxLength={500} onChange={(e) => setQ(e.target.value)} placeholder="Nhập câu hỏi của bạn" aria-label="Câu hỏi" />
            <Button type="submit" disabled={ask.isPending || q.trim().length < 3}>
              {ask.isPending ? <Spinner data-icon="inline-start" /> : <SendIcon data-icon="inline-start" />}Hỏi
            </Button>
          </form>
          {history.length === 0 && (
            <div className="flex flex-wrap gap-2">
              {EXAMPLES.map((x) => <Button key={x} variant="outline" size="sm" disabled={ask.isPending} onClick={() => send(x)}>{x}</Button>)}
            </div>
          )}
          {history.map((a) => <AnswerCard key={a.id} a={a} />)}
        </>
      )}
    </div>
  )
}
