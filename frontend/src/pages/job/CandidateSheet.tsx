import {
  BriefcaseIcon,
  CheckIcon,
  ExternalLinkIcon,
  FileTextIcon,
  GraduationCapIcon,
  LanguagesIcon,
  MailIcon,
  MapPinIcon,
  PhoneIcon,
  ShieldAlertIcon,
  ShieldCheckIcon,
  SparklesIcon,
  XIcon,
} from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import { useCandidate, useUpdateCandidate } from "@/api/hooks"
import type { BreakdownItem, CandidateDetail } from "@/api/types"
import { ScoreBar, ScoreRing } from "@/components/ScoreRing"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Separator } from "@/components/ui/separator"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { formatYears, initials } from "@/lib/format"
import { TIER_LABEL, criterionTier, tierOf } from "@/lib/score"
import { t } from "@/lib/strings"

const TIER_BADGE = { high: "default", mid: "secondary", low: "destructive", none: "outline" } as const

function CriterionRow({ b }: { b: BreakdownItem }) {
  const tier = criterionTier(b.score)
  return (
    <li className="flex flex-col gap-2 py-4 first:pt-0 last:pb-0">
      <div className="flex items-start justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-1">
          <span className="font-medium leading-snug">{b.name}</span>
          <span className="text-xs text-muted-foreground">
            {b.kind === "must" ? t.must : t.nice}, trọng số {b.weight}/5
          </span>
        </div>
        <div className="flex shrink-0 items-baseline gap-0.5">
          <span className="text-xl font-semibold tabular-nums">{b.score}</span>
          <span className="text-sm text-muted-foreground">/10</span>
        </div>
      </div>
      <ScoreBar value={b.score} />
      {b.reason && <p className="text-sm text-muted-foreground">{b.reason}</p>}
      {b.evidence && (
        <blockquote className="text-[15px] leading-relaxed">
          <span className="evidence-mark">“{b.evidence}”</span>
        </blockquote>
      )}
      {b.evidence && !b.evidence_verified && (
        <p className="text-xs text-destructive">{t.evidenceUnverified}</p>
      )}
      {tier === "low" && b.kind === "must" && !b.evidence && (
        <Badge variant="destructive" className="self-start">Thiếu yêu cầu bắt buộc</Badge>
      )}
    </li>
  )
}

function Fact({ icon: Icon, children }: { icon: React.ComponentType; children: React.ReactNode }) {
  return (
    <li className="flex items-start gap-3 text-sm [&_svg]:mt-0.5 [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:text-muted-foreground">
      <Icon />
      <span className="min-w-0 break-words">{children}</span>
    </li>
  )
}

function Body({ c, jobId }: { c: CandidateDetail; jobId: string }) {
  const update = useUpdateCandidate(jobId)
  const [note, setNote] = useState(c.note)
  const fileUrl = `/api/candidates/${c.id}/file`
  const isPdf = c.file_mime === "application/pdf"
  const isImage = c.file_mime.startsWith("image/")
  const tier = tierOf(c.total)
  const sorted = [...c.breakdown].sort((a, b) => b.weight - a.weight || b.score - a.score)
  const exps = c.profile.experiences ?? []
  const edu = c.profile.education ?? []

  const setStatus = (status: CandidateDetail["status"]) =>
    update.mutate({ id: c.id, status }, { onSuccess: () => toast.success(`Đã chuyển sang "${t.statusLabel[status]}"`) })

  return (
    <>
      <SheetHeader className="gap-4 border-b bg-card px-6 py-5">
        <div className="flex flex-wrap items-center gap-4">
          <Avatar className="size-12">
            <AvatarFallback className="text-base">{c.name ? initials(c.name) : "?"}</AvatarFallback>
          </Avatar>
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <SheetTitle className="truncate text-xl">{c.name || "Chưa rõ tên ứng viên"}</SheetTitle>
            <SheetDescription className="truncate">{c.headline || c.file_name}</SheetDescription>
          </div>
          <div className="flex items-center gap-3">
            <ScoreRing value={c.total} size={64} />
            <div className="flex flex-col gap-1">
              <Badge variant={TIER_BADGE[tier]}>{TIER_LABEL[tier]}</Badge>
              {c.passed_hard_filter === false ? (
                <Badge variant="outline"><ShieldAlertIcon data-icon="inline-start" />Không đạt lọc cứng</Badge>
              ) : c.passed_hard_filter ? (
                <Badge variant="outline"><ShieldCheckIcon data-icon="inline-start" />Đạt lọc cứng</Badge>
              ) : null}
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant={c.status === "shortlisted" ? "default" : "outline"} onClick={() => setStatus("shortlisted")}>
            <CheckIcon data-icon="inline-start" />{c.status === "shortlisted" ? "Đã chọn" : "Chọn ứng viên này"}
          </Button>
          <Button size="sm" variant={c.status === "rejected" ? "destructive" : "outline"} onClick={() => setStatus("rejected")}>
            <XIcon data-icon="inline-start" />{c.status === "rejected" ? "Đã loại" : t.reject}
          </Button>
          <Button size="sm" variant="ghost" asChild className="ml-auto">
            <a href={fileUrl} target="_blank" rel="noreferrer"><ExternalLinkIcon data-icon="inline-start" />Mở CV gốc ở tab mới</a>
          </Button>
        </div>
      </SheetHeader>

      <Tabs defaultValue="review" className="min-h-0 flex-1 gap-0">
        <div className="border-b bg-card px-6">
          <TabsList variant="line">
            <TabsTrigger value="review"><SparklesIcon />Đánh giá của AI</TabsTrigger>
            <TabsTrigger value="cv"><FileTextIcon />CV gốc</TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="review" className="min-h-0 overflow-y-auto bg-background">
          <div className="grid gap-5 p-6 lg:grid-cols-[minmax(0,1fr)_320px]">
            <div className="flex min-w-0 flex-col gap-5">
              {c.summary && (
                <Alert>
                  <SparklesIcon />
                  <AlertTitle>{t.summary}</AlertTitle>
                  <AlertDescription className="text-[15px] leading-relaxed text-foreground">{c.summary}</AlertDescription>
                </Alert>
              )}
              {c.passed_hard_filter === false && c.hard_filter_reasons.length > 0 && (
                <Alert variant="destructive">
                  <ShieldAlertIcon />
                  <AlertTitle>Không đạt điều kiện lọc cứng</AlertTitle>
                  <AlertDescription>
                    <ul className="list-disc pl-4">{c.hard_filter_reasons.map((r) => <li key={r}>{r}</li>)}</ul>
                  </AlertDescription>
                </Alert>
              )}
              <section className="rounded-xl border bg-card">
                <header className="flex items-baseline justify-between gap-2 border-b px-5 py-4">
                  <h3 className="font-semibold">{t.breakdown}</h3>
                  <span className="text-xs text-muted-foreground">Phần tô vàng là câu trích nguyên văn từ CV</span>
                </header>
                <ul className="divide-y px-5 py-4">
                  {sorted.map((b) => <CriterionRow key={b.criterion_id} b={b} />)}
                </ul>
              </section>
              <p className="text-xs text-muted-foreground">{t.aiDisclaimer}</p>
            </div>

            <aside className="flex flex-col gap-5">
              <section className="rounded-xl border bg-card p-5">
                <h3 className="mb-3 font-semibold">{t.contact}</h3>
                <ul className="flex flex-col gap-2.5">
                  <Fact icon={MailIcon}>{c.email || "Không có trong CV"}</Fact>
                  <Fact icon={PhoneIcon}>{c.phone || "Không có trong CV"}</Fact>
                  <Fact icon={MapPinIcon}>{c.location || "Chưa rõ nơi ở"}</Fact>
                </ul>
                <Separator className="my-4" />
                <ul className="flex flex-col gap-2.5">
                  <Fact icon={BriefcaseIcon}>{formatYears(c.years_experience)} kinh nghiệm</Fact>
                  <Fact icon={GraduationCapIcon}>{t.degree[c.profile.highest_degree ?? "none"]}</Fact>
                  {(c.profile.languages?.length ?? 0) > 0 && <Fact icon={LanguagesIcon}>{c.profile.languages?.join(", ")}</Fact>}
                </ul>
              </section>

              {(c.profile.skills?.length ?? 0) > 0 && (
                <section className="rounded-xl border bg-card p-5">
                  <h3 className="mb-3 font-semibold">{t.skills}</h3>
                  <div className="flex flex-wrap gap-1.5">
                    {c.profile.skills?.map((s) => <Badge key={s} variant="secondary">{s}</Badge>)}
                  </div>
                </section>
              )}

              {exps.length > 0 && (
                <section className="rounded-xl border bg-card p-5">
                  <h3 className="mb-3 font-semibold">Quá trình làm việc</h3>
                  <ol className="relative flex flex-col gap-4 border-l pl-4">
                    {exps.slice(0, 6).map((e, i) => (
                      <li key={i} className="relative text-sm">
                        <span className="absolute top-1.5 -left-[21px] size-2.5 rounded-full border-2 border-card bg-primary" />
                        <div className="font-medium leading-snug">{e.title || "—"}</div>
                        <div className="text-muted-foreground">{e.company}</div>
                        <div className="text-xs text-muted-foreground tabular-nums">
                          {e.start ?? "?"} – {e.end === "present" ? "nay" : (e.end ?? "?")}
                        </div>
                      </li>
                    ))}
                  </ol>
                  {edu.length > 0 && (
                    <>
                      <Separator className="my-4" />
                      <h4 className="mb-2 text-sm font-semibold">Học vấn</h4>
                      <ul className="flex flex-col gap-2 text-sm">
                        {edu.slice(0, 3).map((e, i) => (
                          <li key={i}>
                            <div className="font-medium">{e.degree || e.major}</div>
                            <div className="text-muted-foreground">{e.school}{e.year ? `, ${e.year}` : ""}</div>
                          </li>
                        ))}
                      </ul>
                    </>
                  )}
                </section>
              )}

              <section className="rounded-xl border bg-card p-5">
                <label htmlFor="note" className="mb-2 block font-semibold">{t.note}</label>
                <Textarea id="note" rows={3} placeholder={t.notePlaceholder} value={note} onChange={(e) => setNote(e.target.value)} />
                <Button size="sm" variant="outline" className="mt-2" disabled={note === c.note || update.isPending}
                  onClick={() => update.mutate({ id: c.id, note }, { onSuccess: () => toast.success("Đã lưu ghi chú") })}>
                  Lưu ghi chú
                </Button>
              </section>
            </aside>
          </div>
        </TabsContent>

        <TabsContent value="cv" className="min-h-0 bg-muted p-4">
          {isPdf && <iframe title={t.openFile} src={fileUrl} className="size-full rounded-lg border bg-card" />}
          {isImage && (
            <div className="size-full overflow-auto rounded-lg border bg-card">
              <img src={fileUrl} alt={`CV của ${c.name || c.file_name}`} className="mx-auto max-w-3xl" />
            </div>
          )}
          {!isPdf && !isImage && (
            <Alert>
              <FileTextIcon />
              <AlertTitle>File Word không xem trực tiếp được</AlertTitle>
              <AlertDescription>Bấm "Mở CV gốc ở tab mới" để tải file về.</AlertDescription>
            </Alert>
          )}
        </TabsContent>
      </Tabs>
    </>
  )
}

export function CandidateSheet({ jobId, candidateId, onClose }: {
  jobId: string
  candidateId: string | null
  onClose: () => void
}) {
  const q = useCandidate(candidateId)
  return (
    <Sheet open={!!candidateId} onOpenChange={(o) => !o && onClose()}>
      <SheetContent side="right" className="w-full gap-0 p-0 data-[side=right]:w-full data-[side=right]:sm:max-w-[min(1180px,94vw)]">
        {q.isPending && (
          <>
            <SheetTitle className="sr-only">{t.candidateDetail}</SheetTitle>
            <div className="flex flex-col gap-4 p-6"><Skeleton className="h-16" /><Skeleton className="h-96" /></div>
          </>
        )}
        {q.isError && (
          <div className="p-6">
            <SheetTitle className="sr-only">{t.candidateDetail}</SheetTitle>
            <Alert variant="destructive"><AlertDescription>{q.error.message}</AlertDescription></Alert>
          </div>
        )}
        {q.data && <Body key={q.data.id} c={q.data} jobId={jobId} />}
      </SheetContent>
    </Sheet>
  )
}
