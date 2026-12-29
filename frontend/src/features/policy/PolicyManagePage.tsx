import { FileTextIcon, UploadIcon, Trash2Icon } from "lucide-react"
import { useRef } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useDeletePolicy, usePolicyDocuments, usePolicyFaq, usePolicyQuestions, useUploadPolicy } from "@/features/policy/api"
import { formatDateTime } from "@/lib/format"

const STATUS = { processing: "Đang đọc", ready: "Sẵn sàng", failed: "Lỗi" } as const

function Documents() {
  const docs = usePolicyDocuments()
  const upload = useUploadPolicy()
  const del = useDeletePolicy()
  const fileRef = useRef<HTMLInputElement>(null)
  const list = docs.data ?? []
  return (
    <Panel title="Tài liệu nội quy" description="Tệp PDF hoặc DOCX, tối đa 20 trang. Nhân viên sẽ hỏi đáp dựa trên các tài liệu này."
      actions={<>
        <input ref={fileRef} type="file" hidden accept=".pdf,.docx" onChange={(e) => {
          const file = e.target.files?.[0]
          if (file) upload.mutate({ file, title: "" }, {
            onSuccess: () => toast.success("Đã tải lên, hệ thống đang đọc tài liệu"), onError: (err) => toast.error(err.message) })
          e.target.value = ""
        }} />
        <Button onClick={() => fileRef.current?.click()} disabled={upload.isPending}>
          {upload.isPending ? <Spinner data-icon="inline-start" /> : <UploadIcon data-icon="inline-start" />}Tải nội quy lên
        </Button></>}>
      {docs.isPending && <Skeleton className="h-24" />}
      {docs.data && list.length === 0 && (
        <Empty><EmptyHeader><EmptyMedia variant="icon"><FileTextIcon /></EmptyMedia>
          <EmptyTitle>Chưa có tài liệu</EmptyTitle>
          <EmptyDescription>Tải nội quy lao động hoặc quy chế lương thưởng để bắt đầu.</EmptyDescription></EmptyHeader></Empty>
      )}
      <ul className="flex flex-col divide-y">
        {list.map((d) => (
          <li key={d.id} className="flex items-center justify-between gap-3 py-3 text-sm">
            <div className="flex flex-col"><span className="font-medium">{d.title}</span>
              <span className="text-xs text-muted-foreground">
                {d.filename} · {formatDateTime(d.created_at)}{d.status === "ready" ? ` · ${d.pages} trang` : ""}
                {d.error ? ` · ${d.error}` : ""}</span></div>
            <div className="flex items-center gap-2">
              <Badge variant={d.status === "failed" ? "destructive" : d.status === "ready" ? "default" : "secondary"}>{STATUS[d.status]}</Badge>
              <Button size="icon-sm" variant="ghost" aria-label="Xóa tài liệu" disabled={del.isPending}
                onClick={() => { if (confirm("Xóa tài liệu này? Trợ lý sẽ không dùng nó để trả lời nữa.")) del.mutate(d.id, { onError: (err) => toast.error(err.message) }) }}>
                <Trash2Icon /></Button>
            </div>
          </li>
        ))}
      </ul>
    </Panel>
  )
}

function Faq() {
  const faq = usePolicyFaq()
  const qs = usePolicyQuestions()
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Panel title="Câu hỏi hay gặp" description="Các câu nhân viên hỏi nhiều nhất.">
        {faq.isPending && <Skeleton className="h-24" />}
        {faq.data?.length === 0 && <p className="text-sm text-muted-foreground">Chưa có câu hỏi nào.</p>}
        <ul className="flex flex-col divide-y">
          {(faq.data ?? []).map((f) => (
            <li key={f.question} className="flex items-center justify-between gap-3 py-2 text-sm">
              <span>{f.question}</span>
              <span className="flex gap-2">
                {!f.answered && <Badge variant="outline">Chưa có trong nội quy</Badge>}
                <Badge variant="secondary">{f.count} lần</Badge>
              </span>
            </li>
          ))}
        </ul>
      </Panel>
      <Panel title="Câu hỏi gần đây">
        {qs.isPending && <Skeleton className="h-24" />}
        <ul className="flex flex-col divide-y">
          {(qs.data ?? []).map((q) => (
            <li key={q.id} className="flex flex-col gap-0.5 py-2 text-sm">
              <span className="font-medium">{q.question}</span>
              <span className="text-xs text-muted-foreground">{formatDateTime(q.created_at)}{q.answered ? "" : " · chưa trả lời được"}</span>
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  )
}

export function PolicyManagePage() {
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Quản lý nội quy" description="Tải tài liệu cho trợ lý và xem nhân viên hay hỏi gì." />
      <Tabs defaultValue="docs">
        <TabsList><TabsTrigger value="docs">Tài liệu</TabsTrigger><TabsTrigger value="faq">Câu hỏi của nhân viên</TabsTrigger></TabsList>
        <TabsContent value="docs"><Documents /></TabsContent>
        <TabsContent value="faq"><Faq /></TabsContent>
      </Tabs>
    </div>
  )
}
