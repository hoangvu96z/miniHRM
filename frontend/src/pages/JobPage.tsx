import { ListChecksIcon, TrophyIcon, UploadIcon } from "lucide-react"
import { useState } from "react"
import { Link, useParams } from "react-router"

import { useJob, useProgress } from "@/api/hooks"
import { PageHeader } from "@/components/PageHeader"
import { Alert, AlertDescription } from "@/components/ui/alert"
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { t } from "@/lib/strings"
import { CriteriaTab } from "@/pages/job/CriteriaTab"
import { ResultsTab } from "@/pages/job/ResultsTab"
import { UploadTab } from "@/pages/job/UploadTab"

export function JobPage() {
  const { jobId = "" } = useParams()
  const job = useJob(jobId)
  const progress = useProgress(jobId)
  const [tab, setTab] = useState<string | null>(null)

  if (job.isPending) return <Skeleton className="h-80 w-full" />
  if (job.isError) {
    return (
      <Alert variant="destructive">
        <AlertDescription>{job.error.message}</AlertDescription>
      </Alert>
    )
  }
  const hasCriteria = job.data.criteria.length > 0
  const hasCvs = (progress.data?.total ?? 0) > 0
  const current = tab ?? (hasCvs ? "results" : hasCriteria ? "upload" : "criteria")

  return (
    <div className="flex flex-col gap-4">
      <Breadcrumb>
        <BreadcrumbList>
          <BreadcrumbItem>
            <BreadcrumbLink asChild><Link to="/jobs">{t.jobs}</Link></BreadcrumbLink>
          </BreadcrumbItem>
          <BreadcrumbSeparator />
          <BreadcrumbItem>
            <BreadcrumbPage>{job.data.title}</BreadcrumbPage>
          </BreadcrumbItem>
        </BreadcrumbList>
      </Breadcrumb>
      <PageHeader
        title={job.data.title}
        description={`Chấm theo ${job.data.criteria.length} tiêu chí, đã nhận ${progress.data?.total ?? 0} CV`}
      />
      <Tabs value={current} onValueChange={setTab}>
        <TabsList variant="line">
          <TabsTrigger value="criteria"><ListChecksIcon />{t.tabCriteria}</TabsTrigger>
          <TabsTrigger value="upload" disabled={!hasCriteria}><UploadIcon />{t.tabUpload}</TabsTrigger>
          <TabsTrigger value="results" disabled={!hasCvs}><TrophyIcon />{t.tabResults}</TabsTrigger>
        </TabsList>
        <TabsContent value="criteria" className="pt-4">
          {/* Remount when criteria change on the server (e.g. AI suggestion finished) to reload the editor. */}
          <CriteriaTab
            key={`${job.data.criteria_version}-${job.data.criteria_status}`}
            job={job.data}
            onSaved={() => setTab("upload")}
          />
        </TabsContent>
        <TabsContent value="upload" className="pt-4">
          <UploadTab job={job.data} onUploaded={() => setTab("results")} />
        </TabsContent>
        <TabsContent value="results" className="pt-4">
          <ResultsTab job={job.data} />
        </TabsContent>
      </Tabs>
    </div>
  )
}
