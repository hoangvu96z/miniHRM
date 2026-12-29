import { PageHeader } from "@/components/PageHeader"
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty"
import { Skeleton } from "@/components/ui/skeleton"
import { Panel } from "@/components/Panel"
import { useMyPlans } from "@/features/onboarding/api"
import { ChecklistView } from "@/features/onboarding/ChecklistView"

export function MyOnboardingPage() {
  const plans = useMyPlans()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Việc của tôi" description="Tick vào từng việc khi bạn đã làm xong. Quản lý sẽ nghiệm thu sau." />
      {plans.isLoading ? <Skeleton className="h-48 w-full" /> : plans.isError ? (
        <p className="text-sm text-destructive">{plans.error.message}</p>
      ) : (plans.data ?? []).length === 0 ? (
        <Empty><EmptyHeader><EmptyTitle>Chưa có checklist</EmptyTitle>
          <EmptyDescription>Khi HR giao checklist onboarding, các việc sẽ hiện ở đây.</EmptyDescription></EmptyHeader></Empty>
      ) : (
        (plans.data ?? []).map((p) => (
          <Panel key={p.id} title={p.template_name || "Checklist onboarding"}>
            <ChecklistView plan={p} mode="self" />
          </Panel>
        ))
      )}
    </div>
  )
}
