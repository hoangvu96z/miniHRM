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

export type CardData = {
  id_number: string | null
  full_name: string | null
  birth_date: string | null
  sex: "Nam" | "Nữ" | null
  nationality: string | null
  hometown: string | null
  address: string | null
  issue_date: string | null
}

export type IdCardRecord = {
  id: string
  status: "processing" | "review" | "saved" | "failed"
  error: string | null
  employee_id: string | null
  has_front: boolean
  has_back: boolean
  created_at: string
  data: CardData
}

const KEY = ["idcard"] as const

export function useScanIdCard() {
  return useMutation({
    mutationFn: ({ front, back }: { front: File; back: File | null }) => {
      const fd = new FormData()
      fd.append("front", front, front.name)
      if (back) fd.append("back", back, back.name)
      return http.post<IdCardRecord>("/api/idcard/scan", fd)
    },
  })
}

/** Polls every 2 seconds while the worker is still reading the images. */
export function useIdCard(id: string | null) {
  return useQuery({
    queryKey: [...KEY, id],
    enabled: !!id,
    queryFn: () => http.get<IdCardRecord>(`/api/idcard/${id}`),
    refetchInterval: (q) => (q.state.data?.status === "processing" ? 2000 : false),
  })
}

export function useSaveIdCard() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, data, employeeId }: { id: string; data: CardData; employeeId: string }) =>
      http.put<IdCardRecord>(`/api/idcard/${id}`, data).then(() =>
        http.post<IdCardRecord>(`/api/idcard/${id}/apply`, { employee_id: employeeId })),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useDeleteIdCardImages() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => del(`/api/idcard/${id}/images`),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useDeleteIdCard() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => del(`/api/idcard/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
