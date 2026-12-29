import { SparklesIcon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Textarea } from "@/components/ui/textarea"
import { type Review, useManagerAssess, useSelfAssess, useSummarize } from "@/features/performance/api"

const SCORES = ["1", "2", "3", "4", "5"]

/** mode "self": employee fills own bullets and scores. mode "manager": manager comments and scores. */
export function ReviewDialog({ review, mode, onClose }: { review: Review; mode: "self" | "manager"; onClose: () => void }) {
  const key = mode === "self" ? "self_score" : "manager_score"
  const [text, setText] = useState(mode === "self" ? review.self_bullets : review.manager_comment)
  const [scores, setScores] = useState<Record<number, number>>(
    Object.fromEntries(review.kpis.flatMap((k, i) => (k[key] != null ? [[i, k[key]]] : []))),
  )
  const self = useSelfAssess()
  const manager = useManagerAssess()
  const summarize = useSummarize()
  const pending = self.isPending || manager.isPending
  const done = { onSuccess: () => { toast.success("Đã lưu đánh giá"); onClose() }, onError: (e: Error) => toast.error(e.message) }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (mode === "self") self.mutate({ id: review.id, bullets: text, scores }, done)
    else manager.mutate({ id: review.id, comment: text, scores }, done)
  }
  const ai = review.ai_summary

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <form onSubmit={submit}>
          <DialogHeader>
            <DialogTitle>{review.cycle_name}{mode === "manager" ? `: ${review.employee_name}` : ""}</DialogTitle>
            <DialogDescription>
              {mode === "self" ? "Gõ vài gạch đầu dòng những việc bạn đã làm và tự chấm điểm từ 1 đến 5." : "Nhận xét ngắn gọn và chấm điểm từng chỉ tiêu từ 1 đến 5."}
            </DialogDescription>
          </DialogHeader>
          <div className="flex flex-col gap-4 py-4">
            <div className="overflow-hidden rounded-lg border">
              <Table>
                <TableHeader><TableRow className="bg-muted hover:bg-muted">
                  <TableHead>Chỉ tiêu</TableHead><TableHead>Trọng số</TableHead><TableHead>Mục tiêu</TableHead>
                  {mode === "manager" && <TableHead>NV tự chấm</TableHead>}<TableHead className="w-28">Điểm</TableHead>
                </TableRow></TableHeader>
                <TableBody>
                  {review.kpis.map((k, i) => (
                    <TableRow key={k.name + i}>
                      <TableCell><div className="font-medium">{k.name}</div><div className="text-xs text-muted-foreground">{k.measure}</div></TableCell>
                      <TableCell className="tabular-nums">{k.weight}%</TableCell>
                      <TableCell>{k.target || "—"}</TableCell>
                      {mode === "manager" && <TableCell className="tabular-nums">{k.self_score ?? "—"}</TableCell>}
                      <TableCell>
                        <Select value={scores[i] ? String(scores[i]) : ""} onValueChange={(v) => setScores({ ...scores, [i]: Number(v) })}>
                          <SelectTrigger aria-label={`Điểm ${k.name}`}><SelectValue placeholder="Chọn" /></SelectTrigger>
                          <SelectContent><SelectGroup>{SCORES.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectGroup></SelectContent>
                        </Select>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
            <FieldGroup>
              <Field>
                <FieldLabel htmlFor="rv-text">{mode === "self" ? "Việc đã làm trong kỳ" : "Nhận xét của quản lý"}</FieldLabel>
                <Textarea id="rv-text" rows={5} value={text} onChange={(e) => setText(e.target.value)}
                  placeholder={mode === "self" ? "- Đạt 120% doanh số tháng 3\n- Hướng dẫn 2 nhân viên mới" : "Điểm nổi bật và điều cần cải thiện"} />
              </Field>
            </FieldGroup>
            {mode === "manager" && (
              <div className="flex flex-col gap-3 rounded-lg border bg-muted/40 p-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="text-sm font-medium">Bản đánh giá tổng hợp bằng AI</div>
                  <Button type="button" variant="outline" size="sm" disabled={summarize.isPending}
                    onClick={() => summarize.mutate(review.id, { onSuccess: () => { toast.success("Đã tổng hợp. Mở lại để xem."); onClose() }, onError: (e) => toast.error(e.message) })}>
                    {summarize.isPending ? <Spinner data-icon="inline-start" /> : <SparklesIcon data-icon="inline-start" />}Tổng hợp
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground">Lưu đánh giá trước khi tổng hợp. Tên, email, SĐT được ẩn trước khi gửi cho AI.</p>
                {ai ? (
                  <div className="flex flex-col gap-2 text-sm">
                    <div><b>Điểm mạnh</b><ul className="list-disc pl-5">{ai.strengths.map((s) => <li key={s}>{s}</li>)}</ul></div>
                    <div><b>Cần cải thiện</b><ul className="list-disc pl-5">{ai.improvements.map((s) => <li key={s}>{s}</li>)}</ul></div>
                    <p>{ai.overall}</p>
                  </div>
                ) : <p className="text-sm text-muted-foreground">Chưa có bản tổng hợp.</p>}
              </div>
            )}
            {mode === "self" && ai && (
              <div className="rounded-lg border bg-muted/40 p-4 text-sm">
                <b>Nhận xét tổng hợp</b>
                <ul className="list-disc pl-5">{ai.strengths.map((s) => <li key={s}>{s}</li>)}</ul>
                <ul className="list-disc pl-5">{ai.improvements.map((s) => <li key={s}>{s}</li>)}</ul>
                <p className="mt-2">{ai.overall}</p>
              </div>
            )}
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>Đóng</Button>
            <Button type="submit" disabled={pending}>{pending && <Spinner data-icon="inline-start" />}Lưu đánh giá</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
