import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { http } from "@/api/http"

export type Kpi = { name: string; weight: number; measure: string; target: string }
export type Template = { id: string; industry: string; job_title: string; kpis: Kpi[] }
export type Cycle = {
  id: string
  name: string
  period_type: "monthly" | "quarterly"
  start_date: string
  end_date: string
  status: "open" | "closed"
}
export type ReviewKpi = Kpi & { self_score: number | null; manager_score: number | null }
export type AiSummary = { strengths: string[]; improvements: string[]; overall: string }
export type Review = {
  id: string
  cycle_id: string
  cycle_name: string
  employee_id: string
  employee_name: string
  kpis: ReviewKpi[]
  self_bullets: string
  manager_comment: string
  self_score: number | null
  manager_score: number | null
  ai_summary: AiSummary | null
  status: "assigned" | "self_done" | "manager_done"
}

const P = "/api/performance"
const KEY = ["performance"] as const

export const useTemplates = () =>
  useQuery({ queryKey: [...KEY, "templates"], queryFn: () => http.get<Template[]>(`${P}/templates`) })
export const useCycles = () =>
  useQuery({ queryKey: [...KEY, "cycles"], queryFn: () => http.get<Cycle[]>(`${P}/cycles`) })
export const useCycleReviews = (cycleId: string | null) =>
  useQuery({
    queryKey: [...KEY, "reviews", cycleId],
    queryFn: () => http.get<Review[]>(`${P}/cycles/${cycleId}/reviews`),
    enabled: !!cycleId,
  })
export const useMyReviews = () =>
  useQuery({ queryKey: [...KEY, "my"], queryFn: () => http.get<Review[]>(`${P}/my-reviews`) })

function useInvalidating<V, R>(fn: (v: V) => Promise<R>) {
  const qc = useQueryClient()
  return useMutation({ mutationFn: fn, onSuccess: () => qc.invalidateQueries({ queryKey: KEY }) })
}

export const useSuggestKpis = () =>
  useMutation({
    mutationFn: (b: { industry: string; job_title: string }) =>
      http.post<{ kpis: Kpi[] }>(`${P}/kpi-suggest`, b),
  })
export const useSaveTemplate = () =>
  useInvalidating((b: { industry: string; job_title: string; kpis: Kpi[] }) =>
    http.post<Template>(`${P}/templates`, b))
export const useCreateCycle = () =>
  useInvalidating((b: { name: string; period_type: string; start_date: string; end_date: string }) =>
    http.post<Cycle>(`${P}/cycles`, b))
export const useCloseCycle = () =>
  useInvalidating((id: string) => http.post<Cycle>(`${P}/cycles/${id}/close`))
export const useAssign = () =>
  useInvalidating(({ cycleId, ...b }: { cycleId: string; employee_ids: string[]; template_id: string }) =>
    http.post<{ assigned: number }>(`${P}/cycles/${cycleId}/assign`, b))
export const useSelfAssess = () =>
  useInvalidating(({ id, ...b }: { id: string; bullets: string; scores: Record<number, number> }) =>
    http.put<Review>(`${P}/reviews/${id}/self`, b))
export const useManagerAssess = () =>
  useInvalidating(({ id, ...b }: { id: string; comment: string; scores: Record<number, number> }) =>
    http.put<Review>(`${P}/reviews/${id}/manager`, b))
export const useSummarize = () =>
  useInvalidating((id: string) => http.post<Review>(`${P}/reviews/${id}/summarize`))

export const REVIEW_STATUS: Record<Review["status"], string> = {
  assigned: "Chưa tự đánh giá",
  self_done: "Chờ quản lý",
  manager_done: "Đã có nhận xét",
}

