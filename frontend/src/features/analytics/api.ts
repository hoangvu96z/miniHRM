import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { http } from "@/api/http"

export type Dashboard = {
  headcount: number
  by_status: Record<string, number>
  by_department: { department: string; count: number }[]
  joins_leaves: { month: string; joins: number; leaves: number }[]
  late_trend: { month: string; late_count: number; late_employees: number }[] | null
  leave_usage: { month: string; days: number; requests: number }[] | null
  available: { attendance: boolean; leave: boolean }
}
export type Risk = { employee_id: string; employee_name: string; department: string; level: "low" | "medium" | "high"; reasons: string[] }
export type SurveyQuestion = { id: string; text: string; kind: "scale" | "text" }
export type Survey = {
  id: string
  title: string
  status: "open" | "closed"
  questions: SurveyQuestion[]
  response_count: number | null
  answered: boolean | null
  created_on: string
}
export type SurveyResults = {
  response_count: number
  min_responses: number
  hidden: boolean
  scales: { question_id: string; text: string; average: number | null; distribution: Record<string, number> }[]
  text_answers: number
  summary: { themes: { theme: string; count: number; percent: number }[]; text_answers: number } | null
}

const P = "/api/analytics"
const KEY = ["analytics"] as const

export const useDashboard = () => useQuery({ queryKey: [...KEY, "dashboard"], queryFn: () => http.get<Dashboard>(`${P}/dashboard`) })
export const useRisks = () => useQuery({ queryKey: [...KEY, "risks"], queryFn: () => http.get<Risk[]>(`${P}/risks`) })
export const useSurveys = () => useQuery({ queryKey: [...KEY, "surveys"], queryFn: () => http.get<Survey[]>(`${P}/surveys`) })
export const useMySurveys = () => useQuery({ queryKey: [...KEY, "my-surveys"], queryFn: () => http.get<Survey[]>(`${P}/my-surveys`) })
export const useSurveyResults = (id: string | null) =>
  useQuery({ queryKey: [...KEY, "results", id], queryFn: () => http.get<SurveyResults>(`${P}/surveys/${id}/results`), enabled: !!id })

function useInvalidating<V, R>(fn: (v: V) => Promise<R>) {
  const qc = useQueryClient()
  return useMutation({ mutationFn: fn, onSuccess: () => qc.invalidateQueries({ queryKey: KEY }) })
}
export const useCreateSurvey = () =>
  useInvalidating((b: { title: string; questions: { text: string; kind: string }[] }) => http.post<Survey>(`${P}/surveys`, b))
export const useCloseSurvey = () => useInvalidating((id: string) => http.post<Survey>(`${P}/surveys/${id}/close`))
export const useSummarizeSurvey = () => useInvalidating((id: string) => http.post(`${P}/surveys/${id}/summarize`))
export const useRespond = () =>
  useInvalidating(({ id, answers }: { id: string; answers: { question_id: string; value?: number; text?: string }[] }) =>
    http.post(`${P}/surveys/${id}/respond`, { answers }))
