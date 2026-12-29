import { LogInIcon, LogOutIcon, MapPinIcon } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"
import { useMe } from "@/api/hooks"
import { PageHeader } from "@/components/PageHeader"
import { Panel } from "@/components/Panel"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { useCheck, useMyTimesheet, useToday } from "@/features/attendance/api"
import { formatDate } from "@/lib/format"

const time = (iso: string | null) =>
  iso ? new Date(iso).toLocaleTimeString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh", hour: "2-digit", minute: "2-digit" }) : "—"

/** Ask the browser for a position, but never block check-in when it is refused (WiFi may be enough). */
function getPosition(): Promise<{ lat: number | null; lng: number | null }> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve({ lat: null, lng: null })
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => resolve({ lat: null, lng: null }),
      { timeout: 8000, maximumAge: 60000 },
    )
  })
}

export function CheckInPage() {
  const me = useMe()
  const today = useToday()
  const checkIn = useCheck("check-in")
  const checkOut = useCheck("check-out")
  const month = new Date().toISOString().slice(0, 7)
  const sheet = useMyTimesheet(month)
  const [locating, setLocating] = useState(false)

  if (me.data && !me.data.employee_id) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="Chấm công" />
        <Alert><AlertTitle>Tài khoản chưa gắn với hồ sơ nhân viên</AlertTitle>
          <AlertDescription>Hãy nhờ bộ phận nhân sự tạo hồ sơ nhân viên và đăng nhập bằng tài khoản đó để chấm công.</AlertDescription></Alert>
      </div>
    )
  }

  const run = async (kind: "in" | "out") => {
    setLocating(true)
    const pos = await getPosition()
    setLocating(false)
    const m = kind === "in" ? checkIn : checkOut
    m.mutate(pos, {
      onSuccess: () => toast.success(kind === "in" ? "Đã chấm công vào" : "Đã chấm công ra"),
      onError: (e) => toast.error(e.message),
    })
  }
  const t = today.data
  const busy = locating || checkIn.isPending || checkOut.isPending

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Chấm công" description="Bấm nút khi bạn đến và khi bạn về. Cần kết nối WiFi công ty hoặc bật định vị." />
      <Panel title={t ? formatDate(t.work_date) : "Hôm nay"}>
        {today.isPending ? <Skeleton className="h-24" /> : (
          <div className="flex flex-wrap items-center justify-between gap-6">
            <div className="flex gap-10">
              <div className="flex flex-col"><span className="text-sm text-muted-foreground">Giờ vào</span>
                <span className="text-3xl font-semibold tabular-nums">{time(t?.check_in ?? null)}</span></div>
              <div className="flex flex-col"><span className="text-sm text-muted-foreground">Giờ ra</span>
                <span className="text-3xl font-semibold tabular-nums">{time(t?.check_out ?? null)}</span></div>
            </div>
            <div className="flex gap-2">
              <Button size="lg" disabled={busy || !!t?.check_in} onClick={() => run("in")}>
                {busy ? <Spinner data-icon="inline-start" /> : <LogInIcon data-icon="inline-start" />}Chấm công vào
              </Button>
              <Button size="lg" variant="outline" disabled={busy || !t?.check_in || !!t?.check_out} onClick={() => run("out")}>
                <LogOutIcon data-icon="inline-start" />Chấm công ra
              </Button>
            </div>
          </div>
        )}
        {t?.method && <p className="mt-3 flex items-center gap-1 text-xs text-muted-foreground"><MapPinIcon className="size-3" />
          Xác nhận bằng {t.method === "ip" ? "WiFi công ty" : t.method === "gps" ? "định vị" : "không giới hạn vị trí"}</p>}
      </Panel>
      <Panel title="Tháng này" bodyClassName="p-0">
        {sheet.isPending && <Skeleton className="m-5 h-32" />}
        {sheet.data && (
          <>
            <div className="flex flex-wrap gap-2 border-b p-4 text-sm">
              <Badge variant="secondary">{sheet.data.summary.workdays} ngày công</Badge>
              <Badge variant="outline">Đi muộn {sheet.data.summary.late_minutes} phút</Badge>
              {sheet.data.summary.missing_checkouts > 0 && <Badge variant="destructive">Quên chấm công ra {sheet.data.summary.missing_checkouts} ngày</Badge>}
            </div>
            <Table>
              <TableHeader><TableRow><TableHead>Ngày</TableHead><TableHead>Vào</TableHead><TableHead>Ra</TableHead><TableHead>Ghi chú</TableHead></TableRow></TableHeader>
              <TableBody>
                {sheet.data.days.length === 0 && <TableRow><TableCell colSpan={4} className="text-center text-muted-foreground">Chưa có dữ liệu chấm công trong tháng này.</TableCell></TableRow>}
                {sheet.data.days.map((d) => (
                  <TableRow key={d.work_date}>
                    <TableCell>{formatDate(d.work_date)}</TableCell>
                    <TableCell className="tabular-nums">{time(d.check_in)}</TableCell>
                    <TableCell className="tabular-nums">{time(d.check_out)}</TableCell>
                    <TableCell className="text-muted-foreground">
                      {d.late_minutes > 0 ? `Muộn ${d.late_minutes} phút` : ""}{d.missing_checkout ? " Chưa chấm công ra" : ""}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </>
        )}
        {sheet.error && <p className="p-5 text-sm text-destructive">{sheet.error.message}</p>}
      </Panel>
    </div>
  )
}
