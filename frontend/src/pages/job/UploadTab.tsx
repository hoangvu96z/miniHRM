import { FileUpIcon, RotateCcwIcon, XIcon } from "lucide-react"
import { useState } from "react"
import { useDropzone } from "react-dropzone"
import { toast } from "sonner"

import { useMe, useProgress, useRetryFailed, useUpload } from "@/api/hooks"
import type { Job } from "@/api/types"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { t } from "@/lib/strings"
import { cn } from "@/lib/utils"

const ACCEPT = {
  "application/pdf": [".pdf"],
  "application/msword": [".doc"],
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
  "image/jpeg": [".jpg", ".jpeg"],
  "image/png": [".png"],
  "image/webp": [".webp"],
  "application/zip": [".zip"],
  "application/x-zip-compressed": [".zip"],
}
const MAX_FILE = 15 * 1024 * 1024
const MAX_ZIP = 100 * 1024 * 1024

export function UploadTab({ job, onUploaded }: { job: Job; onUploaded: () => void }) {
  const me = useMe()
  const upload = useUpload(job.id)
  const progress = useProgress(job.id)
  const retry = useRetryFailed(job.id)
  const [files, setFiles] = useState<File[]>([])

  const dz = useDropzone({
    accept: ACCEPT,
    multiple: true,
    onDrop: (accepted) => {
      const ok = accepted.filter((f) => f.size <= (f.name.toLowerCase().endsWith(".zip") ? MAX_ZIP : MAX_FILE))
      if (ok.length < accepted.length) toast.error(`${accepted.length - ok.length} file quá lớn đã bị bỏ.`)
      setFiles((prev) => [...prev, ...ok].slice(0, 200))
    },
    onDropRejected: (r) => toast.error(`${r.length} file không đúng định dạng.`),
  })

  if (job.criteria.length === 0) {
    return (
      <Alert>
        <AlertDescription>{t.needCriteria}</AlertDescription>
      </Alert>
    )
  }

  const cvCount = files.filter((f) => !f.name.toLowerCase().endsWith(".zip")).length
  const hasZip = files.length > cvCount
  const available = me.data?.credits_available ?? 0
  const notEnough = cvCount > available

  const submit = () =>
    upload.mutate(files, {
      onSuccess: (r) => {
        const parts = [t.uploadDone(r.accepted)]
        if (r.zips) parts.push(t.unzipping)
        if (r.duplicates.length) parts.push(t.dupSkipped(r.duplicates.length))
        if (r.rejected.length) parts.push(t.rejectedFiles(r.rejected.length))
        toast.success(parts.join(" "))
        setFiles([])
        if (r.accepted || r.zips) onUploaded()
      },
      onError: (e) => toast.error(e.message),
    })

  const p = progress.data
  const running = p && (p.queued > 0 || p.processing > 0 || p.unzipping > 0)
  const finished = p ? p.done + p.failed + p.no_credit : 0

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>{t.tabUpload}</CardTitle>
          <CardDescription>{t.dropHint}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div
            {...dz.getRootProps()}
            className={cn(
              "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border border-dashed p-10 text-center",
              dz.isDragActive && "border-primary bg-muted",
            )}
          >
            <input {...dz.getInputProps()} />
            <FileUpIcon className="size-8 text-muted-foreground" />
            <div className="font-medium">{t.dropTitle}</div>
          </div>
          {files.length > 0 && (
            <ul className="flex max-h-60 flex-col gap-1 overflow-auto text-sm">
              {files.map((f, i) => (
                <li key={f.name + i} className="flex items-center justify-between gap-2">
                  <span className="truncate">{f.name}</span>
                  <Button variant="ghost" size="icon-xs" aria-label="Bỏ file"
                    onClick={() => setFiles(files.filter((_, j) => j !== i))}>
                    <XIcon />
                  </Button>
                </li>
              ))}
            </ul>
          )}
          {files.length > 0 && (
            <Alert variant={notEnough ? "destructive" : "default"}>
              <AlertTitle>{t.willCharge(cvCount)}</AlertTitle>
              <AlertDescription>
                {notEnough ? `Bạn chỉ còn ${available} credit.` : `Còn ${available} credit.`}
                {hasZip && ` ${t.zipNote}`}
              </AlertDescription>
            </Alert>
          )}
        </CardContent>
        <CardFooter>
          <Button onClick={submit} disabled={!files.length || notEnough || upload.isPending}>
            {upload.isPending && <Spinner data-icon="inline-start" />}
            {upload.isPending ? t.uploading : t.uploadBtn(files.length)}
          </Button>
        </CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t.processing}</CardTitle>
          {p && <CardDescription>{t.progressText(p.done, p.total)}</CardDescription>}
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {p && p.total > 0 && <Progress value={(finished / p.total) * 100} />}
          {running && (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Spinner />
              {p.unzipping > 0 ? t.unzipping : `${p.queued + p.processing} CV đang chờ`}
            </div>
          )}
          {p && p.failures.length > 0 && (
            <>
              <div className="flex items-center justify-between">
                <div className="font-medium">{t.failedFiles} ({p.failures.length})</div>
                <Button variant="outline" size="sm" disabled={retry.isPending}
                  onClick={() => retry.mutate(undefined, {
                    onSuccess: (r) => toast.success(`Đã xếp lại ${r.count} file.`),
                  })}>
                  <RotateCcwIcon data-icon="inline-start" />
                  {t.retryFailed}
                </Button>
              </div>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>File</TableHead>
                    <TableHead>Lý do</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {p.failures.map((f) => (
                    <TableRow key={f.cv_file_id}>
                      <TableCell className="max-w-48 truncate">{f.name}</TableCell>
                      <TableCell className="text-muted-foreground">{f.message}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
