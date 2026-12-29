import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { http } from "@/api/http"

export type Line = { name: string; amount: number; taxable?: boolean }
export type Profile = {
  employee_id: string
  code: string
  full_name: string
  has_profile: boolean
  base_salary: number
  allowances: Line[]
  deductions: Line[]
  insurance_salary: number
  dependants: number
}
export type ProfileInput = Pick<Profile, "base_salary" | "allowances" | "deductions" | "insurance_salary" | "dependants">
export type Run = {
  id: string
  month: string
  standard_days: number
  status: "draft" | "locked"
  ai_summary: string
  locked_at: string | null
  total_net: number
  employees: number
}
export type Item = {
  id: string
  employee_id: string
  code: string
  full_name: string
  department: string
  workdays: number
  paid_leave_days: number
  actual_days: number
  late_minutes: number
  missing_checkouts: number
  base_pay: number
  allowances_total: number
  deductions_total: number
  insurance: number
  taxable_income: number
  pit: number
  net_pay: number
  breakdown: { allowances?: Line[]; deductions?: Line[] } & Record<string, unknown>
  explanation: string
}
export type RunDetail = Run & { items: Item[] }
export type Warning = { code: string; severity: string; employee_code: string | null; message: string }
export type Payslip = { month: string; standard_days: number; item: Item }

const KEY = ["payroll"] as const

export function useProfiles() {
  return useQuery({ queryKey: [...KEY, "profiles"], queryFn: () => http.get<Profile[]>("/api/payroll/profiles") })
}
export function useSaveProfile() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ employee_id, ...body }: ProfileInput & { employee_id: string }) =>
      http.put<Profile>(`/api/payroll/profiles/${employee_id}`, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...KEY, "profiles"] }),
  })
}
export function useRuns() {
  return useQuery({ queryKey: [...KEY, "runs"], queryFn: () => http.get<Run[]>("/api/payroll/runs") })
}
export function useRun(id: string) {
  return useQuery({ queryKey: [...KEY, "run", id], queryFn: () => http.get<RunDetail>(`/api/payroll/runs/${id}`) })
}
export function useCreateRun() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { month: string; standard_days?: number }) => http.post<RunDetail>("/api/payroll/runs", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
export function useRunAction(id: string, action: "recalculate" | "lock") {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => http.post<RunDetail>(`/api/payroll/runs/${id}/${action}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
export function useWarnings(id: string) {
  return useMutation({
    mutationFn: () => http.get<{ warnings: Warning[]; summary: string }>(`/api/payroll/runs/${id}/warnings`),
  })
}
export function useSummary(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => http.post<{ text: string }>(`/api/payroll/runs/${id}/summary`),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
export function useAsk(id: string) {
  return useMutation({ mutationFn: (question: string) => http.post<{ text: string }>(`/api/payroll/runs/${id}/ask`, { question }) })
}
export function useExplain(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ itemId, send }: { itemId: string; send: boolean }) =>
      http.post<{ text: string }>(`/api/payroll/runs/${id}/items/${itemId}/explain`, { send }),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
export function useMyPayslips() {
  return useQuery({ queryKey: [...KEY, "payslips"], queryFn: () => http.get<Payslip[]>("/api/payroll/payslips/me") })
}
