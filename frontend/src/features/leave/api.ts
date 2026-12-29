import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { http } from "@/api/http"

export type LeaveKind = "annual" | "sick" | "unpaid" | "late_early" | "other"
export type LeaveType = { id: string; name: string; kind: LeaveKind; paid: boolean; uses_balance: boolean; default_days: number }
export type Balance = {
  leave_type_id: string
  leave_type: string
  year: number
  total_days: number
  used_days: number
  remaining_days: number
}
export type LeaveStatus = "pending" | "approved" | "rejected" | "cancelled"
export type LeaveRequest = {
  id: string
  employee_id: string
  employee_code: string
  employee_name: string
  leave_type_id: string
  leave_type: string
  start_date: string
  end_date: string
  days: number
  reason: string
  status: LeaveStatus
  decision_note: string
  created_at: string
  can_decide: boolean
}
export type RequestInput = { leave_type_id: string; start_date: string; end_date: string; half_day: boolean; reason: string }

const KEY = ["leave"] as const

export function useLeaveTypes() {
  return useQuery({ queryKey: [...KEY, "types"], queryFn: () => http.get<LeaveType[]>("/api/leave/types") })
}
export function useMyBalances() {
  return useQuery({ queryKey: [...KEY, "balances", "me"], queryFn: () => http.get<Balance[]>("/api/leave/balances/me") })
}
export function useBalances(employeeId: string | null) {
  return useQuery({
    queryKey: [...KEY, "balances", employeeId],
    queryFn: () => http.get<Balance[]>(`/api/leave/balances?employee_id=${employeeId}`),
    enabled: !!employeeId,
  })
}
export function useSetBalance() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { employee_id: string; leave_type_id: string; year: number; total_days: number }) =>
      http.put<Balance>("/api/leave/balances", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...KEY, "balances"] }),
  })
}
export function useMyRequests() {
  return useQuery({ queryKey: [...KEY, "mine"], queryFn: () => http.get<LeaveRequest[]>("/api/leave/requests/me") })
}
export function useRequests(enabled: boolean, month?: string, status?: LeaveStatus) {
  const qs = new URLSearchParams()
  if (month) qs.set("month", month)
  if (status) qs.set("status", status)
  return useQuery({
    queryKey: [...KEY, "all", month ?? "", status ?? ""],
    queryFn: () => http.get<LeaveRequest[]>(`/api/leave/requests?${qs.toString()}`),
    enabled,
  })
}
export function useCreateRequest() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: RequestInput) => http.post<LeaveRequest>("/api/leave/requests", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
export function useDecide() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, approve, note }: { id: string; approve: boolean; note: string }) =>
      http.post<LeaveRequest>(`/api/leave/requests/${id}/${approve ? "approve" : "reject"}`, { note }),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
export function useCancelRequest() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => http.post<LeaveRequest>(`/api/leave/requests/${id}/cancel`),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
