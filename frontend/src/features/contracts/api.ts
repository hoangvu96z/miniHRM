import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ApiError, http } from "@/api/http"

/** The shared http client has no DELETE helper, so features send it themselves. */
async function del(path: string): Promise<void> {
  const res = await fetch(path, { method: "DELETE", headers: { "X-Requested-With": "minihrm" }, credentials: "same-origin" })
  if (!res.ok) {
    const data = (await res.json().catch(() => null)) as { error?: { code?: string; message?: string } } | null
    throw new ApiError(res.status, data?.error?.code ?? "unknown", data?.error?.message ?? "Có lỗi xảy ra, vui lòng thử lại.")
  }
}


export type ContractType = "probation" | "fixed" | "indefinite"

export type Contract = {
  id: string
  employee_id: string
  employee_name: string
  type: ContractType
  start_date: string
  end_date: string | null
  salary: number | null
  note: string
  file_name: string | null
  days_left: number | null
}

export type ContractInput = {
  employee_id: string
  type: ContractType
  start_date: string
  end_date: string | null
  salary: number | null
  note: string
}

export type UpcomingItem = {
  kind: "contract" | "probation" | "birthday"
  employee_id: string
  employee_name: string
  date: string
  days_left: number
  contract_id: string | null
}

const KEY = ["contracts"] as const

export function useContracts() {
  return useQuery({
    queryKey: KEY,
    queryFn: () => http.get<{ items: Contract[]; total: number }>("/api/contracts?limit=200"),
  })
}

export function useUpcoming(days = 30) {
  return useQuery({
    queryKey: [...KEY, "upcoming", days],
    queryFn: () => http.get<UpcomingItem[]>(`/api/contracts/upcoming?days=${days}`),
  })
}

export function useSaveContract() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }: ContractInput & { id?: string }) =>
      id ? http.put<Contract>(`/api/contracts/${id}`, body) : http.post<Contract>("/api/contracts", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useDeleteContract() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => del(`/api/contracts/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useUploadContractFile() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, file }: { id: string; file: File }) => {
      const fd = new FormData()
      fd.append("file", file, file.name)
      return http.post<Contract>(`/api/contracts/${id}/file`, fd)
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
