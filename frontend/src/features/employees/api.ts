import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { http } from "@/api/http"

export type Employee = {
  id: string
  code: string
  full_name: string
  work_email: string | null
  phone: string | null
  department: string
  job_title: string
  manager_id: string | null
  join_date: string | null
  birth_date: string | null
  status: "active" | "probation" | "inactive"
  extra: Record<string, unknown>
}
export type EmployeeInput = Omit<Employee, "id" | "code" | "extra"> & { code?: string | null; extra?: Record<string, unknown> }

const KEY = ["employees"] as const

/** Shared hook: other features use this to pick employees. */
export function useEmployees(q = "") {
  return useQuery({
    queryKey: [...KEY, q],
    queryFn: () => http.get<{ items: Employee[]; total: number }>(`/api/employees?q=${encodeURIComponent(q)}`),
  })
}

export function useSaveEmployee() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: EmployeeInput & { id?: string }) =>
      id ? http.put<Employee>(`/api/employees/${id}`, body) : http.post<Employee>("/api/employees", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useInvite() {
  return useMutation({
    mutationFn: ({ id, role }: { id: string; role: string }) =>
      http.post<{ email: string; temporary_password: string }>(`/api/employees/${id}/invite`, { role }),
  })
}

export function useImportEmployees() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData()
      fd.append("file", file, file.name)
      return http.post<{ created: number; updated: number; errors: string[] }>("/api/employees/import", fd)
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
