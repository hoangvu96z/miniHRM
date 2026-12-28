import {
  CheckIcon,
  CopyIcon,
  DownloadIcon,
  GaugeIcon,
  RefreshCwIcon,
  ShieldCheckIcon,
  StarIcon,
  UsersIcon,
  XIcon,
} from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import { type CandidateFilters, useBulkStatus, useCandidates, useProgress, useRescore } from "@/api/hooks"
import type { CandidateListItem, CandidateStatus, Job } from "@/api/types"
import { Panel } from "@/components/Panel"
import { ScoreDistribution } from "@/components/ScoreDistribution"
import { ScoreRing } from "@/components/ScoreRing"
import { TIER_LABEL, tierOf } from "@/lib/score"
import { Alert, AlertAction, AlertDescription } from "@/components/ui/alert"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { formatYears, initials } from "@/lib/format"
import { t } from "@/lib/strings"
import { cn } from "@/lib/utils"
import { CandidateSheet } from "@/pages/job/CandidateSheet"

const STATUS_VARIANT: Record<CandidateStatus, "outline" | "default" | "destructive"> = {
  new: "outline",
  shortlisted: "default",
  rejected: "destructive",
}

function ScoreCell({ c }: { c: CandidateListItem }) {
  const tier = tierOf(c.total)
  return (
    <div className="flex items-center gap-3">
      <ScoreRing value={c.total} size={42} />
      <div className="flex flex-col">
        <span className="text-sm font-medium">{TIER_LABEL[tier]}</span>
        {c.stale_score && <span className="text-xs text-muted-foreground">{t.stale}, cần chấm lại</span>}
      </div>
    </div>
  )
}

export function ResultsTab({ job }: { job: Job }) {
  const progress = useProgress(job.id)
  const running = !!progress.data && (progress.data.queued > 0 || progress.data.processing > 0)
  const [filters, setFilters] = useState<CandidateFilters>({ sort: "score", status: "", hide_duplicates: true })
  const list = useCandidates(job.id, filters, running ? 4000 : false)
  const all = useCandidates(job.id, { sort: "score", hide_duplicates: true }, running ? 4000 : false)
  const bulk = useBulkStatus(job.id)
  const rescore = useRescore(job.id)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [openId, setOpenId] = useState<string | null>(null)

  const items = list.data?.items ?? []
  const everyone = all.data?.items ?? []
  const scored = everyone.filter((c) => c.total !== null)
  const avg = scored.length ? Math.round(scored.reduce((a, c) => a + (c.total ?? 0), 0) / scored.length) : 0
  const passed = everyone.filter((c) => c.passed_hard_filter).length
  const shortlisted = everyone.filter((c) => c.status === "shortlisted").length
  const anyStale = everyone.some((c) => c.stale_score)
  const allSelected = items.length > 0 && items.every((c) => selected.has(c.id))

  const toggle = (id: string) => {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelected(next)
  }

  const setStatus = (status: CandidateStatus) =>
    bulk.mutate(
      { ids: [...selected], status },
      { onSuccess: (r) => { toast.success(`Đã cập nhật ${r.count} ứng viên.`); setSelected(new Set()) } },
    )

  return (
    <div className="flex flex-col gap-4">
      <Panel bodyClassName="grid gap-6 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center">
        <div className="flex flex-col gap-3">
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-semibold tabular-nums">{everyone.length}</span>
            <span className="text-muted-foreground">ứng viên{running ? ", đang chấm thêm" : ""}</span>
          </div>
          <ScoreDistribution scores={everyone.map((c) => c.total)} />
        </div>
        <dl className="grid grid-cols-3 divide-x rounded-lg border">
          {[
            { icon: ShieldCheckIcon, label: "Đạt lọc cứng", value: passed },
            { icon: GaugeIcon, label: "Điểm trung bình", value: avg },
            { icon: StarIcon, label: "Đã chọn", value: shortlisted },
          ].map((s) => (
            <div key={s.label} className="flex flex-col gap-1 px-5 py-3 [&_svg]:size-4 [&_svg]:text-muted-foreground">
              <dt className="flex items-center gap-1.5 text-xs text-muted-foreground"><s.icon />{s.label}</dt>
              <dd className="text-xl font-semibold tabular-nums">{s.value}</dd>
            </div>
          ))}
        </dl>
      </Panel>

      {anyStale && (
        <Alert>
          <AlertDescription>{t.criteriaChanged}</AlertDescription>
          <AlertAction>
            <Button size="sm" disabled={rescore.isPending}
              onClick={() => rescore.mutate(undefined, { onSuccess: (r) => toast.success(`Đang chấm lại ${r.count} CV.`) })}>
              <RefreshCwIcon data-icon="inline-start" />
              {t.rescore}
            </Button>
          </AlertAction>
        </Alert>
      )}

      <div className="flex flex-col gap-3 rounded-xl border bg-card px-4 py-3">
        <div className="flex flex-wrap items-center gap-3">
          <ToggleGroup type="single" variant="outline" size="sm" value={filters.status || "all"}
            onValueChange={(v) => v && setFilters({ ...filters, status: v === "all" ? "" : (v as CandidateStatus) })}>
            <ToggleGroupItem value="all">{t.all}</ToggleGroupItem>
            <ToggleGroupItem value="new">{t.statusLabel.new}</ToggleGroupItem>
            <ToggleGroupItem value="shortlisted">{t.statusLabel.shortlisted}</ToggleGroupItem>
            <ToggleGroupItem value="rejected">{t.statusLabel.rejected}</ToggleGroupItem>
          </ToggleGroup>
          <Field orientation="horizontal" className="w-auto">
            <Checkbox id="passed" checked={!!filters.passed_only}
              onCheckedChange={(v) => setFilters({ ...filters, passed_only: v === true })} />
            <FieldLabel htmlFor="passed">Chỉ ứng viên đạt</FieldLabel>
          </Field>
          <Field orientation="horizontal" className="w-auto">
            <Checkbox id="dups" checked={filters.hide_duplicates === false}
              onCheckedChange={(v) => setFilters({ ...filters, hide_duplicates: v !== true })} />
            <FieldLabel htmlFor="dups">Hiện CV trùng</FieldLabel>
          </Field>
          <div className="ml-auto flex items-center gap-2">
            <Input aria-label={t.minScore} placeholder="Điểm từ" type="number" min={0} max={100} className="w-24"
              value={filters.min_score ?? ""}
              onChange={(e) => setFilters({ ...filters, min_score: e.target.value === "" ? "" : Number(e.target.value) })} />
            <Select value={filters.sort} onValueChange={(v) => setFilters({ ...filters, sort: v as CandidateFilters["sort"] })}>
              <SelectTrigger className="w-44" aria-label={t.sortBy}><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  <SelectItem value="score">{t.sortScore}</SelectItem>
                  <SelectItem value="years">{t.sortYears}</SelectItem>
                  <SelectItem value="created">{t.sortCreated}</SelectItem>
                </SelectGroup>
              </SelectContent>
            </Select>
            <Button variant="outline" asChild>
              <a href={`/api/jobs/${job.id}/export.xlsx`} download>
                <DownloadIcon data-icon="inline-start" />
                {t.exportExcel}
              </a>
            </Button>
          </div>
        </div>
        {selected.size > 0 && (
          <div className="flex items-center gap-2 rounded-lg bg-accent px-3 py-2 text-sm text-accent-foreground">
            <span className="font-medium">{t.selected(selected.size)}</span>
            <Button size="sm" className="ml-auto" onClick={() => setStatus("shortlisted")} disabled={bulk.isPending}>
              <CheckIcon data-icon="inline-start" />{t.shortlist}
            </Button>
            <Button size="sm" variant="outline" onClick={() => setStatus("rejected")} disabled={bulk.isPending}>
              <XIcon data-icon="inline-start" />{t.reject}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>{t.cancel}</Button>
          </div>
        )}
      </div>

      {list.isPending && <Skeleton className="h-72 w-full" />}
      {list.isError && <Alert variant="destructive"><AlertDescription>{list.error.message}</AlertDescription></Alert>}
      {list.data && items.length === 0 && (
        <Empty className="border bg-card">
          <EmptyHeader>
            <EmptyMedia variant="icon"><UsersIcon /></EmptyMedia>
            <EmptyTitle>{t.noResults}</EmptyTitle>
            <EmptyDescription>{t.noResultsHint}</EmptyDescription>
          </EmptyHeader>
        </Empty>
      )}
      {items.length > 0 && (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow className="bg-muted hover:bg-muted">
                <TableHead className="w-10">
                  <Checkbox aria-label="Chọn tất cả" checked={allSelected}
                    onCheckedChange={(v) => setSelected(v === true ? new Set(items.map((c) => c.id)) : new Set())} />
                </TableHead>
                <TableHead className="w-12">Hạng</TableHead>
                <TableHead>{t.name}</TableHead>
                <TableHead>{t.score}</TableHead>
                <TableHead>{t.years}</TableHead>
                <TableHead>{t.skills}</TableHead>
                <TableHead>{t.hardFilter}</TableHead>
                <TableHead>{t.status}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((c, i) => (
                <TableRow key={c.id} className="cursor-pointer" data-state={selected.has(c.id) ? "selected" : undefined}
                  onClick={() => setOpenId(c.id)}>
                  <TableCell onClick={(e) => e.stopPropagation()}>
                    <Checkbox aria-label="Chọn" checked={selected.has(c.id)} onCheckedChange={() => toggle(c.id)} />
                  </TableCell>
                  <TableCell className="text-muted-foreground tabular-nums">{i + 1}</TableCell>
                  <TableCell>
                    <div className="flex items-center gap-3">
                      <Avatar>
                        <AvatarFallback>{c.name ? initials(c.name) : "?"}</AvatarFallback>
                      </Avatar>
                      <div className="flex min-w-0 flex-col">
                        <span className="flex items-center gap-2 font-medium">
                          <span className={cn("max-w-56 truncate", !c.name && "text-muted-foreground")}>{c.name || "Chưa rõ tên"}</span>
                          {c.is_duplicate && <Badge variant="outline"><CopyIcon data-icon="inline-start" />{t.duplicate}</Badge>}
                        </span>
                        <span className="max-w-64 truncate text-xs text-muted-foreground">{c.headline || c.file_name}</span>
                      </div>
                    </div>
                  </TableCell>
                  <TableCell><ScoreCell c={c} /></TableCell>
                  <TableCell className="tabular-nums">{formatYears(c.years_experience)}</TableCell>
                  <TableCell>
                    <div className="flex max-w-72 flex-wrap gap-1">
                      {c.top_skills.slice(0, 3).map((s) => <Badge key={s} variant="secondary">{s}</Badge>)}
                      {c.top_skills.length > 3 && <Badge variant="outline">+{c.top_skills.length - 3}</Badge>}
                    </div>
                  </TableCell>
                  <TableCell>
                    {c.passed_hard_filter === null ? "—" : c.passed_hard_filter ? (
                      <Badge variant="secondary"><CheckIcon data-icon="inline-start" />{t.pass}</Badge>
                    ) : (
                      <Tooltip>
                        <TooltipTrigger asChild>
                          <Badge variant="destructive"><XIcon data-icon="inline-start" />{t.fail}</Badge>
                        </TooltipTrigger>
                        <TooltipContent>{c.hard_filter_reasons.join("; ")}</TooltipContent>
                      </Tooltip>
                    )}
                  </TableCell>
                  <TableCell>
                    <Badge variant={STATUS_VARIANT[c.status]}>{t.statusLabel[c.status]}</Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {running && (
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <Spinner /> Đang chấm thêm CV, danh sách tự cập nhật.
        </div>
      )}
      {list.data && list.data.total > items.length && (
        <p className="text-sm text-muted-foreground">Đang hiện {items.length}/{list.data.total}. Xuất Excel để xem toàn bộ.</p>
      )}
      <CandidateSheet jobId={job.id} candidateId={openId} onClose={() => setOpenId(null)} />
    </div>
  )
}
