import { ClipboardCheckIcon } from "lucide-react"
import { useState } from "react"
import { PageHeader } from "@/components/PageHeader"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { REVIEW_STATUS, type Review, useMyReviews } from "@/features/performance/api"
import { ReviewDialog } from "@/features/performance/ReviewDialog"

export function MyReviewsPage() {
  const list = useMyReviews()
  const [open, setOpen] = useState<Review | null>(null)
  const rows = list.data ?? []
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Đánh giá của tôi" description="Tự đánh giá theo từng kỳ và xem nhận xét của quản lý." />
      {list.isPending && <Skeleton className="h-48" />}
      {list.isError && <p className="text-sm text-destructive">Không tải được danh sách. Vui lòng thử lại.</p>}
      {list.data && rows.length === 0 && (
        <Empty className="border bg-card"><EmptyHeader>
          <EmptyMedia variant="icon"><ClipboardCheckIcon /></EmptyMedia>
          <EmptyTitle>Chưa có kỳ đánh giá nào</EmptyTitle>
          <EmptyDescription>Khi HR giao KPI cho bạn, kỳ đánh giá sẽ hiện ở đây.</EmptyDescription>
        </EmptyHeader></Empty>
      )}
      {rows.length > 0 && (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader><TableRow className="bg-muted hover:bg-muted">
              <TableHead>Kỳ</TableHead><TableHead>Trạng thái</TableHead><TableHead>Tự chấm</TableHead><TableHead>Quản lý chấm</TableHead><TableHead />
            </TableRow></TableHeader>
            <TableBody>
              {rows.map((r) => (
                <TableRow key={r.id}>
                  <TableCell className="font-medium">{r.cycle_name}</TableCell>
                  <TableCell><Badge variant="secondary">{REVIEW_STATUS[r.status]}</Badge></TableCell>
                  <TableCell className="tabular-nums">{r.self_score ?? "—"}</TableCell>
                  <TableCell className="tabular-nums">{r.manager_score ?? "—"}</TableCell>
                  <TableCell className="text-right"><Button size="sm" variant="outline" onClick={() => setOpen(r)}>Mở</Button></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {open && <ReviewDialog review={open} mode="self" onClose={() => setOpen(null)} />}
    </div>
  )
}
