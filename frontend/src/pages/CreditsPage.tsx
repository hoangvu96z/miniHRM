import { useCredits } from "@/api/hooks"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatDateTime, formatNumber } from "@/lib/format"
import { t } from "@/lib/strings"

export function CreditsPage() {
  const credits = useCredits()
  if (credits.isPending) return <Skeleton className="h-60 w-full" />
  if (credits.isError) {
    return (
      <Alert variant="destructive">
        <AlertDescription>{credits.error.message}</AlertDescription>
      </Alert>
    )
  }
  const c = credits.data
  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-xl font-semibold">{t.creditsTitle}</h1>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardDescription>{t.balance}</CardDescription>
            <CardTitle className="text-3xl">{formatNumber(c.balance)}</CardTitle>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            {t.reserved}: {formatNumber(c.balance - c.available)}
          </CardContent>
        </Card>
        <Alert>
          <AlertTitle>{t.topupTitle}</AlertTitle>
          <AlertDescription>{t.topupHint}</AlertDescription>
        </Alert>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>{t.history}</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Thời gian</TableHead>
                <TableHead>Nội dung</TableHead>
                <TableHead className="text-right">Thay đổi</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {c.items.map((i) => (
                <TableRow key={i.id}>
                  <TableCell className="text-muted-foreground">{formatDateTime(i.created_at)}</TableCell>
                  <TableCell>{i.note || t.ledgerReason[i.reason] || i.reason}</TableCell>
                  <TableCell className="text-right font-medium">
                    {i.delta > 0 ? `+${formatNumber(i.delta)}` : formatNumber(i.delta)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  )
}
