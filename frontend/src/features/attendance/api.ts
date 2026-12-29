import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { http } from "@/api/http"

export type Shift = {
  id: string
  name: string
  start_time: string
  end_time: string
  grace_minutes: number
  work_days: number[]
  is_default: boolean
}
export type ShiftInput = Omit<Shift, "id">
export type Location = {
  id: string
  name: string
  allowed_ips: string[]
  lat: number | null
  lng: number | null
  radius_m: number | null
}
export type LocationInput = Omit<Location, "id">
export type Today = { work_date: string; check_in: string | null; check_out: string | null; method: string | null }
export type TimesheetSummary = {
  employee_id: string
  month: string
  workdays: number
  late_minutes: number
  late_count: number
  missing_checkouts: number
}
export type TimesheetRow = TimesheetSummary & { code: string; full_name: string }
export type Day = {
  work_date: string
  check_in: string | null
  check_out: string | null
  late_minutes: number
  missing_checkout: boolean
}
export type MyTimesheet = { summary: TimesheetSummary; days: Day[] }
export type ImportResult = { created: number; updated: number; errors: string[] }

const KEY = ["attendance"] as const

export function useToday() {
  return useQuery({ queryKey: [...KEY, "today"], queryFn: () => http.get<Today>("/api/attendance/today") })
}
export function useCheck(kind: "check-in" | "check-out") {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (pos: { lat: number | null; lng: number | null }) => http.post<Today>(`/api/attendance/${kind}`, pos),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
export function useMyTimesheet(month: string) {
  return useQuery({
    queryKey: [...KEY, "me", month],
    queryFn: () => http.get<MyTimesheet>(`/api/attendance/timesheet/me?month=${month}`),
  })
}
export function useTimesheet(month: string) {
  return useQuery({
    queryKey: [...KEY, "timesheet", month],
    queryFn: () => http.get<TimesheetRow[]>(`/api/attendance/timesheet?month=${month}`),
  })
}
export function useShifts() {
  return useQuery({ queryKey: [...KEY, "shifts"], queryFn: () => http.get<Shift[]>("/api/attendance/shifts") })
}
export function useSaveShift() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: ShiftInput & { id?: string }) =>
      id ? http.put<Shift>(`/api/attendance/shifts/${id}`, body) : http.post<Shift>("/api/attendance/shifts", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...KEY, "shifts"] }),
  })
}
export function useAssignShift() {
  return useMutation({
    mutationFn: ({ id, employee_ids }: { id: string; employee_ids: string[] }) =>
      http.post<{ assigned: number }>(`/api/attendance/shifts/${id}/assign`, { employee_ids }),
  })
}
export function useLocations() {
  return useQuery({ queryKey: [...KEY, "locations"], queryFn: () => http.get<Location[]>("/api/attendance/locations") })
}
export function useSaveLocation() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: LocationInput & { id?: string }) =>
      id ? http.put<Location>(`/api/attendance/locations/${id}`, body) : http.post<Location>("/api/attendance/locations", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...KEY, "locations"] }),
  })
}
export function useImportAttendance() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData()
      fd.append("file", file, file.name)
      return http.post<ImportResult>("/api/attendance/import", fd)
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
