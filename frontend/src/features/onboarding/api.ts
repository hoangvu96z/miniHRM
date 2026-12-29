import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { http } from "@/api/http"

export type TemplateItem = { day: number; title: string; description: string; owner: "employee" | "manager" }
export type OnboardingTemplate = { id: string; name: string; job_title: string; items: TemplateItem[] }
export type PlanItem = {
  id: string
  day: number
  title: string
  description: string
  owner: "employee" | "manager"
  done_at: string | null
  signed_off_at: string | null
}
export type Plan = {
  id: string
  employee_id: string
  employee_name: string
  template_name: string
  start_date: string
  total: number
  done: number
  signed_off: number
  items: PlanItem[]
}

const K = ["onboarding"] as const

export function useTemplates() {
  return useQuery({ queryKey: [...K, "templates"], queryFn: () => http.get<OnboardingTemplate[]>("/api/onboarding/templates") })
}
export function useSaveTemplate() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: { id?: string; name: string; job_title: string; items: TemplateItem[] }) =>
      id ? http.put<OnboardingTemplate>(`/api/onboarding/templates/${id}`, body) : http.post<OnboardingTemplate>("/api/onboarding/templates", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: K }),
  })
}
export function useSuggestTemplate() {
  return useMutation({
    mutationFn: (job_title: string) => http.post<TemplateItem[]>("/api/onboarding/templates/suggest", { job_title }),
  })
}
export function usePlans() {
  return useQuery({ queryKey: [...K, "plans"], queryFn: () => http.get<Plan[]>("/api/onboarding/plans") })
}
export function usePlan(id: string | null) {
  return useQuery({
    queryKey: [...K, "plan", id],
    enabled: !!id,
    queryFn: () => http.get<Plan>(`/api/onboarding/plans/${id}`),
  })
}
export function useMyPlans() {
  return useQuery({ queryKey: [...K, "mine"], queryFn: () => http.get<Plan[]>("/api/onboarding/plans/mine") })
}
export function useCreatePlan() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { employee_id: string; template_id: string; start_date: string }) =>
      http.post<Plan>("/api/onboarding/plans", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: K }),
  })
}
export function useSetDone() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, done }: { id: string; done: boolean }) => http.post<PlanItem>(`/api/onboarding/items/${id}/done`, { done }),
    onSuccess: () => qc.invalidateQueries({ queryKey: K }),
  })
}
export function useSignOff() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, signed }: { id: string; signed: boolean }) => http.post<PlanItem>(`/api/onboarding/items/${id}/signoff`, { signed }),
    onSuccess: () => qc.invalidateQueries({ queryKey: K }),
  })
}
