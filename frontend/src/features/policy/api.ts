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

export type PolicyDocument = {
  id: string
  title: string
  filename: string
  status: "processing" | "ready" | "failed"
  error: string | null
  pages: number
  chunk_count: number
  created_at: string
}

export type PolicySource = { document_id: string; document_title: string; chunk_id: string; quote: string }

export type PolicyAnswer = { id: string; question: string; answer: string; answered: boolean; sources: PolicySource[] }

export type PolicyQuestion = PolicyAnswer & { employee_id: string | null; created_at: string }

export type FaqItem = { question: string; count: number; answered: boolean }

const KEY = ["policy"] as const

export function usePolicyStatus() {
  return useQuery({ queryKey: [...KEY, "status"], queryFn: () => http.get<{ ready_documents: number }>("/api/policy/status") })
}

export function useAskPolicy() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (question: string) => http.post<PolicyAnswer>("/api/policy/ask", { question }),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...KEY, "questions"] }),
  })
}

/** Polls while any document is still being read. */
export function usePolicyDocuments() {
  return useQuery({
    queryKey: [...KEY, "documents"],
    queryFn: () => http.get<PolicyDocument[]>("/api/policy/documents"),
    refetchInterval: (q) => (q.state.data?.some((d) => d.status === "processing") ? 2000 : false),
  })
}

export function useUploadPolicy() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ file, title }: { file: File; title: string }) => {
      const fd = new FormData()
      fd.append("file", file, file.name)
      fd.append("title", title)
      return http.post<PolicyDocument>("/api/policy/documents", fd)
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useDeletePolicy() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => del(`/api/policy/documents/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function usePolicyFaq() {
  return useQuery({ queryKey: [...KEY, "faq"], queryFn: () => http.get<FaqItem[]>("/api/policy/faq") })
}

export function usePolicyQuestions() {
  return useQuery({ queryKey: [...KEY, "questions"], queryFn: () => http.get<PolicyQuestion[]>("/api/policy/questions?limit=50") })
}
