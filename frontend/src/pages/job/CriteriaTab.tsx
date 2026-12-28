import { PlusIcon, SparklesIcon, Trash2Icon } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import { useSaveCriteria, useSuggestCriteria, useUpdateJob } from "@/api/hooks"
import type { Criterion, DegreeLevel, HardFilters, Job } from "@/api/types"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Spinner } from "@/components/ui/spinner"
import { Textarea } from "@/components/ui/textarea"
import { slugify } from "@/lib/format"
import { t } from "@/lib/strings"

const DEGREES: DegreeLevel[] = ["none", "high_school", "college", "bachelor", "master", "phd"]

function uniqueId(name: string, taken: Set<string>): string {
  const base = slugify(name)
  let id = base
  for (let i = 2; taken.has(id); i++) id = `${base}_${i}`
  return id
}

export function CriteriaTab({ job, onSaved }: { job: Job; onSaved: () => void }) {
  const suggest = useSuggestCriteria(job.id)
  const save = useSaveCriteria(job.id)
  const updateJob = useUpdateJob(job.id)
  const [jd, setJd] = useState(job.jd_text)
  const [criteria, setCriteria] = useState<Criterion[]>(job.criteria)
  const [filters, setFilters] = useState<HardFilters>(job.hard_filters)
  const [locations, setLocations] = useState(job.hard_filters.locations.join(", "))

  const suggesting = job.criteria_status === "suggesting" || suggest.isPending

  const runSuggest = async () => {
    if (jd !== job.jd_text) await updateJob.mutateAsync({ jd_text: jd })
    suggest.mutate()
  }

  const update = (i: number, patch: Partial<Criterion>) =>
    setCriteria(criteria.map((c, j) => (j === i ? { ...c, ...patch } : c)))

  const add = () => {
    const taken = new Set(criteria.map((c) => c.id))
    setCriteria([...criteria, { id: uniqueId("tieu_chi", taken), name: "", description: "", kind: "must", weight: 3 }])
  }

  const submit = () => {
    const taken = new Set<string>()
    const cleaned = criteria
      .filter((c) => c.name.trim())
      .map((c) => {
        const id = c.id && !taken.has(c.id) ? c.id : uniqueId(c.name, taken)
        taken.add(id)
        return { ...c, id, name: c.name.trim() }
      })
    const locs = locations.split(",").map((s) => s.trim()).filter(Boolean)
    save.mutate(
      { criteria: cleaned, hard_filters: { ...filters, locations: locs } },
      {
        onSuccess: () => {
          toast.success(t.saved)
          onSaved()
        },
        onError: (e) => toast.error(e.message),
      },
    )
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[2fr_3fr]">
      <Card>
        <CardHeader>
          <CardTitle>{t.jd}</CardTitle>
        </CardHeader>
        <CardContent>
          <Textarea rows={18} value={jd} placeholder={t.jdPlaceholder} onChange={(e) => setJd(e.target.value)} />
        </CardContent>
        <CardFooter className="flex-col items-stretch gap-3">
          <Button onClick={runSuggest} disabled={suggesting || !jd.trim()}>
            {suggesting ? <Spinner data-icon="inline-start" /> : <SparklesIcon data-icon="inline-start" />}
            {suggesting ? t.suggesting : t.suggest}
          </Button>
          {job.criteria_status === "failed" && (
            <Alert variant="destructive">
              <AlertDescription>{t.suggestFailed}</AlertDescription>
            </Alert>
          )}
        </CardFooter>
      </Card>

      <div className="flex flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>{t.criteria}</CardTitle>
            <CardDescription>{t.criteriaHint}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            {criteria.map((c, i) => (
              <div key={c.id + i} className="grid grid-cols-[1fr_auto_auto_auto] items-start gap-2 rounded-lg border p-3">
                <div className="flex flex-col gap-2">
                  <Input aria-label={t.criterionName} placeholder={t.criterionName} value={c.name}
                    onChange={(e) => update(i, { name: e.target.value })} />
                  <Input aria-label={t.criterionDesc} placeholder={t.criterionDesc} value={c.description}
                    onChange={(e) => update(i, { description: e.target.value })} />
                </div>
                <Select value={c.kind} onValueChange={(v) => update(i, { kind: v as Criterion["kind"] })}>
                  <SelectTrigger className="w-28" aria-label="Loại"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectGroup>
                      <SelectItem value="must">{t.must}</SelectItem>
                      <SelectItem value="nice">{t.nice}</SelectItem>
                    </SelectGroup>
                  </SelectContent>
                </Select>
                <Select value={String(c.weight)} onValueChange={(v) => update(i, { weight: Number(v) })}>
                  <SelectTrigger className="w-24" aria-label={t.weight}><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectGroup>
                      {[1, 2, 3, 4, 5].map((w) => (
                        <SelectItem key={w} value={String(w)}>{t.weight} {w}</SelectItem>
                      ))}
                    </SelectGroup>
                  </SelectContent>
                </Select>
                <Button variant="ghost" size="icon" aria-label="Xóa"
                  onClick={() => setCriteria(criteria.filter((_, j) => j !== i))}>
                  <Trash2Icon />
                </Button>
              </div>
            ))}
            <Button variant="outline" onClick={add} className="self-start">
              <PlusIcon data-icon="inline-start" />
              {t.addCriterion}
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t.hardFilters}</CardTitle>
            <CardDescription>{t.hardFiltersHint}</CardDescription>
          </CardHeader>
          <CardContent>
            <FieldGroup className="grid gap-4 md:grid-cols-3">
              <Field>
                <FieldLabel htmlFor="minYears">{t.minYears}</FieldLabel>
                <Input id="minYears" type="number" min={0} step={0.5}
                  value={filters.min_years_experience ?? ""}
                  onChange={(e) => setFilters({ ...filters,
                    min_years_experience: e.target.value === "" ? null : Number(e.target.value) })} />
              </Field>
              <Field>
                <FieldLabel htmlFor="locations">{t.locations}</FieldLabel>
                <Input id="locations" placeholder={t.locationsPlaceholder} value={locations}
                  onChange={(e) => setLocations(e.target.value)} />
              </Field>
              <Field>
                <FieldLabel>{t.minDegree}</FieldLabel>
                <Select value={filters.min_degree ?? "none"}
                  onValueChange={(v) => setFilters({ ...filters, min_degree: v === "none" ? null : (v as DegreeLevel) })}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectGroup>
                      {DEGREES.map((d) => <SelectItem key={d} value={d}>{t.degree[d]}</SelectItem>)}
                    </SelectGroup>
                  </SelectContent>
                </Select>
              </Field>
            </FieldGroup>
            <FieldDescription className="mt-3">{t.hardFiltersHint}</FieldDescription>
          </CardContent>
          <CardFooter>
            <Button onClick={submit} disabled={save.isPending || suggesting || !criteria.some((c) => c.name.trim())}>
              {save.isPending && <Spinner data-icon="inline-start" />}
              {t.saveCriteria}
            </Button>
          </CardFooter>
        </Card>
      </div>
    </div>
  )
}
