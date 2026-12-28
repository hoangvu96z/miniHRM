import { BriefcaseIcon, FileTextIcon, PlusIcon, UserCheckIcon } from "lucide-react"
import { useState, type FormEvent } from "react"
import { useNavigate } from "react-router"

import { useCreateJob, useJobs } from "@/api/hooks"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { Textarea } from "@/components/ui/textarea"
import { formatDateTime } from "@/lib/format"
import { t } from "@/lib/strings"
import { PageHeader } from "@/components/PageHeader"

function NewJobDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const create = useCreateJob()
  const navigate = useNavigate()
  const [title, setTitle] = useState("")
  const [jd, setJd] = useState("")

  const submit = (e: FormEvent) => {
    e.preventDefault()
    create.mutate({ title, jd_text: jd }, { onSuccess: (job) => navigate(`/jobs/${job.id}`) })
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <form onSubmit={submit}>
          <DialogHeader>
            <DialogTitle>{t.newJob}</DialogTitle>
            <DialogDescription>{t.noJobsHint}</DialogDescription>
          </DialogHeader>
          <FieldGroup className="py-4">
            {create.isError && (
              <Alert variant="destructive">
                <AlertDescription>{create.error.message}</AlertDescription>
              </Alert>
            )}
            <Field>
              <FieldLabel htmlFor="title">{t.jobTitle}</FieldLabel>
              <Input id="title" required placeholder={t.jobTitlePlaceholder} value={title}
                onChange={(e) => setTitle(e.target.value)} />
            </Field>
            <Field>
              <FieldLabel htmlFor="jd">{t.jd}</FieldLabel>
              <Textarea id="jd" rows={12} placeholder={t.jdPlaceholder} value={jd}
                onChange={(e) => setJd(e.target.value)} />
            </Field>
          </FieldGroup>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>{t.cancel}</Button>
            <Button type="submit" disabled={create.isPending}>
              {create.isPending && <Spinner data-icon="inline-start" />}
              {t.create}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function JobsPage() {
  const jobs = useJobs()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const list = jobs.data ?? []
  const totals = list.reduce(
    (a, j) => ({ cv: a.cv + j.cv_total, done: a.done + j.cv_done, passed: a.passed + j.passed }),
    { cv: 0, done: 0, passed: 0 },
  )

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t.jobs}
        description="Mỗi vị trí có bộ tiêu chí riêng. AI chấm CV theo tiêu chí bạn đặt."
        actions={
          <Button onClick={() => setOpen(true)}>
            <PlusIcon data-icon="inline-start" />
            {t.newJob}
          </Button>
        }
      />

      {list.length > 0 && (
        <dl className="grid divide-y rounded-xl border bg-card sm:grid-cols-3 sm:divide-x sm:divide-y-0">
          {[
            { icon: BriefcaseIcon, label: "Vị trí đang tuyển", value: list.filter((j) => j.status === "open").length },
            { icon: FileTextIcon, label: "CV đã chấm", value: `${totals.done}/${totals.cv}` },
            { icon: UserCheckIcon, label: "Ứng viên đạt lọc cứng", value: totals.passed },
          ].map((s) => (
            <div key={s.label} className="flex items-center gap-4 px-5 py-4">
              <div className="flex size-10 items-center justify-center rounded-lg bg-accent text-accent-foreground"><s.icon /></div>
              <div className="flex flex-col">
                <dt className="text-sm text-muted-foreground">{s.label}</dt>
                <dd className="text-2xl font-semibold tabular-nums">{s.value}</dd>
              </div>
            </div>
          ))}
        </dl>
      )}

      {jobs.isPending && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-44" />)}
        </div>
      )}
      {jobs.isError && (
        <Alert variant="destructive">
          <AlertDescription>{jobs.error.message}</AlertDescription>
        </Alert>
      )}
      {jobs.data && list.length === 0 && (
        <Empty className="border bg-card">
          <EmptyHeader>
            <EmptyMedia variant="icon"><BriefcaseIcon /></EmptyMedia>
            <EmptyTitle>{t.noJobs}</EmptyTitle>
            <EmptyDescription>{t.noJobsHint}</EmptyDescription>
          </EmptyHeader>
          <EmptyContent>
            <Button onClick={() => setOpen(true)}>
              <PlusIcon data-icon="inline-start" />
              {t.newJob}
            </Button>
          </EmptyContent>
        </Empty>
      )}
      {list.length > 0 && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {list.map((j) => {
            const pct = j.cv_total ? Math.round((j.cv_done / j.cv_total) * 100) : 0
            return (
              <Card key={j.id} className="cursor-pointer transition-shadow hover:shadow-md" onClick={() => navigate(`/jobs/${j.id}`)}>
                <CardHeader>
                  <CardTitle className="truncate">{j.title}</CardTitle>
                  <CardDescription>Tạo lúc {formatDateTime(j.created_at)}</CardDescription>
                  <CardAction>
                    {j.cv_pending > 0 ? (
                      <Badge variant="secondary"><Spinner data-icon="inline-start" />{t.processing}</Badge>
                    ) : (
                      <Badge variant="outline">{j.status === "open" ? "Đang tuyển" : "Đã đóng"}</Badge>
                    )}
                  </CardAction>
                </CardHeader>
                <CardContent className="flex flex-col gap-3">
                  <div className="grid grid-cols-3 gap-2 text-center">
                    <div className="flex flex-col rounded-lg bg-muted p-2">
                      <span className="text-lg font-semibold tabular-nums">{j.cv_total}</span>
                      <span className="text-xs text-muted-foreground">CV</span>
                    </div>
                    <div className="flex flex-col rounded-lg bg-muted p-2">
                      <span className="text-lg font-semibold tabular-nums">{j.passed}</span>
                      <span className="text-xs text-muted-foreground">Đạt</span>
                    </div>
                    <div className="flex flex-col rounded-lg bg-muted p-2">
                      <span className="text-lg font-semibold tabular-nums">{j.cv_failed}</span>
                      <span className="text-xs text-muted-foreground">Lỗi</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <Progress value={pct} className="flex-1" />
                    <span className="tabular-nums">{pct}%</span>
                  </div>
                </CardContent>
              </Card>
            )
          })}
        </div>
      )}
      <NewJobDialog open={open} onOpenChange={setOpen} />
    </div>
  )
}
